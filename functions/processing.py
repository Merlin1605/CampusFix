"""Procesarea unei poze. Nu depinde de Azure Functions, deci se poate testa și rula local."""
import io
import json
import logging
import os
from functools import lru_cache

import psycopg2
from azure.storage.blob import BlobServiceClient, ContentSettings
from PIL import Image, ImageOps

logger = logging.getLogger("campusfix.thumbnails")
MAX_SIZE = (800, 600)


@lru_cache
def blob_service():
    connection_string = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
    if connection_string:
        return BlobServiceClient.from_connection_string(connection_string)
    from azure.identity import DefaultAzureCredential

    account = os.environ["AZURE_STORAGE_ACCOUNT"]
    return BlobServiceClient(f"https://{account}.blob.core.windows.net", credential=DefaultAzureCredential())


def make_thumbnail(data: bytes) -> bytes:
    with Image.open(io.BytesIO(data)) as image:
        # Aplică rotația din EXIF; la resalvare metadatele (inclusiv GPS) se pierd.
        image = ImageOps.exif_transpose(image).convert("RGB")
        image.thumbnail(MAX_SIZE)
        output = io.BytesIO()
        image.save(output, "JPEG", quality=82, optimize=True)
        return output.getvalue()


def update_ticket(ticket_id: int, state: str, thumbnail: str = "") -> int:
    connection = psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        sslmode=os.environ.get("DB_SSLMODE", "require"),
        connect_timeout=5,
    )
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(
                "UPDATE tickets_ticket SET photo_state = %s, thumbnail_blob = %s, updated_at = now() WHERE id = %s",
                (state, thumbnail, ticket_id),
            )
            return cursor.rowcount
    finally:
        connection.close()


def process_message(body: str) -> None:
    """Idempotentă: același mesaj livrat de două ori produce același rezultat."""
    message = json.loads(body)
    ticket_id, blob_name = int(message["ticket_id"]), message["blob_name"]
    photos = os.environ.get("PHOTOS_CONTAINER", "photos")
    thumbnails = os.environ.get("THUMBNAILS_CONTAINER", "thumbnails")

    original = blob_service().get_blob_client(photos, blob_name).download_blob().readall()
    thumbnail = make_thumbnail(original)
    name = blob_name.rsplit(".", 1)[0] + ".jpg"
    blob_service().get_blob_client(thumbnails, name).upload_blob(
        thumbnail, overwrite=True, content_settings=ContentSettings(content_type="image/jpeg")
    )
    if update_ticket(ticket_id, "ready", name) == 0:
        logger.warning("ticket_missing ticket_id=%s", ticket_id)
        return
    logger.info("thumbnail_created ticket_id=%s bytes_in=%s bytes_out=%s", ticket_id, len(original), len(thumbnail))


def mark_failed(body: str) -> None:
    """Apelată pentru mesajele ajunse în coada -poison, după 3 încercări eșuate."""
    logger.error("thumbnail_failed message=%s", body)
    update_ticket(int(json.loads(body)["ticket_id"]), "failed")
