"""Înlocuiește local runtime-ul Azure Functions: citește coada din Azurite și apelează aceeași procesare.

Nu se publică în Azure. Respectă aceeași regulă: 3 încercări, apoi mesajul e considerat eșuat.
"""
import logging
import os
import time

from azure.core.exceptions import AzureError
from azure.storage.queue import QueueClient, TextBase64DecodePolicy

from processing import mark_failed, process_message

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logging.getLogger("azure").setLevel(logging.WARNING)
MAX_DEQUEUE = 3


def main():
    queue = QueueClient.from_connection_string(
        os.environ["AZURE_STORAGE_CONNECTION_STRING"], "photo-uploaded", message_decode_policy=TextBase64DecodePolicy()
    )
    logging.info("Worker local pornit")
    while True:
        try:
            messages = list(queue.receive_messages(visibility_timeout=10, max_messages=4))
        except AzureError as error:  # coada nu există încă
            logging.info("Aștept coada: %s", type(error).__name__)
            time.sleep(3)
            continue
        for message in messages:
            try:
                process_message(message.content)
            except Exception:
                logging.exception("Încercarea %s a eșuat", message.dequeue_count)
                if message.dequeue_count < MAX_DEQUEUE:
                    continue
                try:
                    mark_failed(message.content)
                except Exception:
                    logging.exception("Nu am putut marca eșecul")
            queue.delete_message(message)
        if not messages:
            time.sleep(1)


if __name__ == "__main__":
    main()
