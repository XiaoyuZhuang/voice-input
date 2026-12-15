import unittest
import tempfile
from pathlib import Path
import threading
from unittest.mock import patch, call
from desktop import deliver_text, identity, receiver


class ReceiverTests(unittest.TestCase):
    @patch("desktop.time.sleep")
    @patch("desktop.pyperclip.copy")
    @patch("desktop.foreground", return_value=123)
    @patch("keyboard.press_and_release")
    def test_auto_send(self, key, foreground, copy, sleep):
        paste, send = threading.Event(), threading.Event()
        deliver_text("测试", paste, send)
        copy.assert_called_once_with("测试")
        key.assert_not_called()
        paste.set()
        deliver_text("测试", paste, send)
        key.assert_called_once_with("ctrl+v")
        send.set()
        key.reset_mock()
        deliver_text("测试", paste, send)
        self.assertEqual(key.call_args_list, [call("ctrl+v"), call("enter")])
        key.reset_mock()
        foreground.side_effect = [123,123,456]
        deliver_text("测试", paste, send)
        key.assert_called_once_with("ctrl+v")
        foreground.side_effect = None
        key.reset_mock()
        key.side_effect = OSError()
        deliver_text("测试", paste, send)
        key.assert_called_once_with("ctrl+v")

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
        from PIL import Image
        from desktop_ui import Window, compose
        root = tk.Tk()
        root.withdraw()
        try:
            paste = threading.Event()
            send = threading.Event()
            ips = ['192.168.43.21']
            window = Window(root, ips, lambda order, size: Image.new("RGB",(size,size)),
                            lambda: ips, paste, lambda: None, lambda: None, send)
            window.actions["send"]()
            self.assertTrue(send.is_set() and paste.is_set())
            window.toggle_send()
            self.assertTrue(paste.is_set() and not send.is_set())
            window.toggle_send()
            window.toggle()
            self.assertFalse(send.is_set() or paste.is_set())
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
