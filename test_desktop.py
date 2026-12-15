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

    def test_hotspot_pair_and_busy_clipboard(self):
        events = []
        def busy(text):
            raise OSError()
        client = receiver("abc", busy, lambda *e: events.append(e)).test_client()
        args = dict(environ_base={"REMOTE_ADDR": "192.168.43.1"})
        self.assertEqual(client.post("/pair", **args).status_code, 403)
        self.assertFalse(events)
        args["headers"] = {"Authorization": "Bearer abc"}
        self.assertEqual(client.post("/pair", **args).status_code, 204)
        self.assertEqual(events[0][:2], ("pair", "192.168.43.1"))
        self.assertEqual(client.post("/input", json={"text":"hello"}, **args).status_code, 503)
        self.assertEqual(events[-1][0], "error")

    @unittest.skipUnless(__import__("os").name == "nt", "Windows UI")
    def test_window_states(self):
        import tkinter as tk
        import threading
        from PIL import Image
        from desktop_ui import Window, compose
        root = tk.Tk()
        root.withdraw()
        try:
            paste = threading.Event()
            ips = ['192.168.43.21']
            window = Window(root, ips, lambda order, size: Image.new("RGB",(size,size)),
                            lambda: ips, paste, lambda: None, lambda: None)
            window.notify("已复制 8 个字符", phone="192.168.43.1")
            self.assertEqual(window.phone,"192.168.43.1")
            window.toggle()
            self.assertTrue(paste.is_set())
            window.refresh()
            self.assertIsNone(window.phone)
            self.assertTrue(paste.is_set())
            for scale in [1, 1.25, 1.5, 2]:
                for paired in [True,False]:
                    image = compose(scale, paired, True, "auto", "help")
                    self.assertEqual(image.width,round(704*scale))
        finally:
            root.destroy()
