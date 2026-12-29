"""Singurul loc din aplicația web care vorbește cu Azure Storage."""
import json
from functools import lru_cache

from azure.storage.blob import BlobServiceClient, ContentSettings
from azure.storage.queue import QueueClient, TextBase64EncodePolicy
from django.conf import settings


@lru_cache
def _credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential()


@lru_cache
def _blobs():
    if settings.AZURE_STORAGE_CONNECTION_STRING:
        return BlobServiceClient.from_connection_string(settings.AZURE_STORAGE_CONNECTION_STRING)
    return BlobServiceClient(
        f"https://{settings.AZURE_STORAGE_ACCOUNT}.blob.core.windows.net", credential=_credential()
    )


@lru_cache
def _queue():
    # Azure Functions așteaptă implicit mesaje codate base64.
    policy = TextBase64EncodePolicy()
    if settings.AZURE_STORAGE_CONNECTION_STRING:
        return QueueClient.from_connection_string(
            settings.AZURE_STORAGE_CONNECTION_STRING, settings.PHOTO_QUEUE, message_encode_policy=policy
        )
    return QueueClient(
        f"https://{settings.AZURE_STORAGE_ACCOUNT}.queue.core.windows.net",
        settings.PHOTO_QUEUE,
        credential=_credential(),
        message_encode_policy=policy,
    )


def upload_photo(name, stream, content_type):
    _blobs().get_blob_client(settings.PHOTOS_CONTAINER, name).upload_blob(
        stream, content_settings=ContentSettings(content_type=content_type)
    )


def delete_photo(name):
    _blobs().get_blob_client(settings.PHOTOS_CONTAINER, name).delete_blob()


def open_blob(container, name):
    """Întoarce (iterator de bucăți, content type)."""
    download = _blobs().get_blob_client(container, name).download_blob()
    return download.chunks(), download.properties.content_settings.content_type


def enqueue_photo(ticket_id, blob_name):
    _queue().send_message(json.dumps({"ticket_id": ticket_id, "blob_name": blob_name}))
