import azure.functions as func

from processing import mark_failed, process_message

app = func.FunctionApp()


@app.queue_trigger(arg_name="msg", queue_name="photo-uploaded", connection="AzureWebJobsStorage")
def create_thumbnail(msg: func.QueueMessage) -> None:
    # O excepție lasă mesajul în coadă; după maxDequeueCount ajunge în photo-uploaded-poison.
    process_message(msg.get_body().decode())


@app.queue_trigger(arg_name="msg", queue_name="photo-uploaded-poison", connection="AzureWebJobsStorage")
def handle_poison(msg: func.QueueMessage) -> None:
    mark_failed(msg.get_body().decode())
