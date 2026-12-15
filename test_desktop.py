import unittest
import tempfile
from pathlib import Path
from desktop import identity, receiver


class ReceiverTests(unittest.TestCase):
    def test_pair(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(identity(Path(tmp))[1], identity(Path(tmp))[1])

    def test_text(self):
        seen = []
        client = receiver("secret", seen.append).test_client()
        options = dict(json={"text": "中文🔊", "press_enter": True},
                       environ_base={"REMOTE_ADDR": "192.168.1.4"})
        self.assertEqual(client.post("/input", **options).status_code, 403)
        options["headers"] = {"Authorization": "Bearer secret"}
        self.assertEqual(client.post("/shell", **options).status_code, 404)
        self.assertEqual(client.post("/input", **options).status_code, 204)
        options["json"] = {"text": " "}
        self.assertEqual(client.post("/input", **options).status_code, 400)
        self.assertEqual(seen, ["中文🔊"])
