import io
import json
import unittest
from unittest import mock

import azure.functions as func
from PIL import Image

import function_app
import processing

BODY = json.dumps({"ticket_id": 7, "blob_name": "abc.png"})


def picture(size, fmt="PNG", mode="RGBA", **save):
    buffer = io.BytesIO()
    Image.new(mode, size).save(buffer, fmt, **save)
    return buffer.getvalue()


class ThumbnailTests(unittest.TestCase):
    def test_resizes_and_keeps_ratio(self):
        result = Image.open(io.BytesIO(processing.make_thumbnail(picture((2000, 1000)))))
        self.assertEqual((result.format, result.size), ("JPEG", (800, 400)))

    def test_applies_rotation_and_drops_metadata(self):
        exif = Image.Exif()
        exif[0x0112] = 6  # rotit 90 de grade
        data = picture((400, 200), "JPEG", "RGB", exif=exif)
        result = Image.open(io.BytesIO(processing.make_thumbnail(data)))
        self.assertEqual(result.size, (200, 400))
        self.assertEqual(len(result.getexif()), 0)


class TriggerTests(unittest.TestCase):
    def setUp(self):
        self.message = func.QueueMessage(id="1", body=BODY)
        for name in ("blob_service", "update_ticket"):
            patcher = mock.patch.object(processing, name)
            setattr(self, name, patcher.start())
            self.addCleanup(patcher.stop)
        self.blob = self.blob_service.return_value.get_blob_client.return_value
        self.blob.download_blob.return_value.readall.return_value = picture((900, 900))

    @staticmethod
    def call(builder, message):
        return builder.build(function_app.app.auth_level).get_user_function()(message)

    def test_success(self):
        self.call(function_app.create_thumbnail, self.message)
        self.assertTrue(self.blob.upload_blob.call_args.kwargs["overwrite"])
        self.update_ticket.assert_called_once_with(7, "ready", "abc.jpg")

    def test_error_propagates_so_the_queue_retries(self):
        self.blob.download_blob.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            self.call(function_app.create_thumbnail, self.message)
        self.update_ticket.assert_not_called()

    def test_poison_marks_ticket_failed(self):
        self.call(function_app.handle_poison, self.message)
        self.update_ticket.assert_called_once_with(7, "failed")
