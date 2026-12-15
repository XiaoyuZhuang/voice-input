"""Standalone Windows receiver. Only text can reach the clipboard."""
import datetime as dt
import hmac
import os
from pathlib import Path
import queue
import secrets
import socket
import ssl
import threading
import tkinter as tk
from tkinter import messagebox, ttk

import pyperclip
import qrcode
from PIL import ImageTk
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from flask import Flask, request
from werkzeug.serving import make_server

from voice_input.server import _do_keyboard_action
from voice_input.utils import get_local_ip, is_ip_allowed

NETWORKS = ["192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12"]


def receiver(token, deliver):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 65536

    @app.post("/input")
    def receive():
        if not is_ip_allowed(request.remote_addr, NETWORKS) or not hmac.compare_digest(
            request.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()
        ):
            return "", 403
        body = request.get_json()
        text = body.get("text") if isinstance(body, dict) else None
        if not isinstance(text, str) or not text.strip() or "\x00" in text:
            return "", 400
        deliver(text)
        return "", 204

    return app


def identity(folder):
    folder.mkdir(exist_ok=True, parents=True)
    pem = folder / "identity.pem"
    if not pem.exists():
        key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "VoiceInput")])
        now = dt.datetime.now(dt.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - dt.timedelta(days=1))
                .not_valid_after(now + dt.timedelta(days=3650)).sign(key, hashes.SHA256()))
        with pem.open("xb") as out:
            out.write(cert.public_bytes(serialization.Encoding.PEM))
            out.write(key.private_bytes(serialization.Encoding.PEM,
                      serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(str(pem))
    fingerprint = x509.load_pem_x509_certificate(pem.read_bytes()).fingerprint(hashes.SHA256()).hex()
    return ctx, fingerprint


def main(root):
    root.title("语音输入  ·  电脑端")
    folder = Path(os.environ["LOCALAPPDATA"]) / "VoiceInput"
    ctx, fingerprint = identity(folder)
    secret = folder / "pairing.txt"
    if not secret.exists():
        secret.write_text(secrets.token_hex(24))
    token = secret.read_text().strip()
    if len(token) != 48:
        raise ValueError("配对信息损坏，请删除 %LOCALAPPDATA%\\VoiceInput\\pairing.txt 后重试")
    ips = list(dict.fromkeys(ip for ip in [get_local_ip(), *socket.gethostbyname_ex(socket.gethostname())[2]]
                             if is_ip_allowed(ip, NETWORKS)))
    if not ips:
        raise RuntimeError("未找到局域网地址，请连接家庭或办公网络后重新打开。")
    address = tk.StringVar(value=ips[0])
    paste = threading.Event()
    status = queue.SimpleQueue()

    def deliver(text):
        pyperclip.copy(text)
        if paste.is_set():
            _do_keyboard_action("paste", text)
        status.put(f"已接收 {len(text)} 个字符  ·  {dt.datetime.now():%H:%M:%S}")

    server = make_server("0.0.0.0", 18763, receiver(token, deliver), ssl_context=ctx)
    server.timeout = 1
    threading.Thread(target=server.serve_forever, daemon=True).start()
    frame = ttk.Frame(root, padding=20)
    frame.pack()
    ttk.Label(frame, text="手机扫码连接", font=("Microsoft YaHei UI", 16, "bold")).pack()
    ttk.Label(frame, text="连接同一局域网，打开语音输入 App 扫码").pack(pady=6)
    picture = ttk.Label(frame)
    picture.pack()

    def redraw(*args):
        qr = qrcode.QRCode(box_size=5)
        qr.add_data(f"VI1|{address.get()}|{fingerprint}|{token}")
        picture.image = ImageTk.PhotoImage(qr.make_image().convert("RGB"))
        picture.configure(image=picture.image)

    redraw()
    if len(ips) > 1:
        ttk.Combobox(frame, values=ips, textvariable=address, state="readonly").pack()
        address.trace_add("write", redraw)
    else:
        ttk.Label(frame, text=ips[0]).pack()
    auto = tk.BooleanVar()
    ttk.Checkbutton(frame, text="自动粘贴到当前光标位置", variable=auto,
                    command=lambda: paste.set() if auto.get() else paste.clear()).pack(pady=10)
    label = ttk.Label(frame, text="等待文字  ·  可最小化窗口")
    label.pack()

    def refresh():
        while not status.empty():
            label.configure(text=status.get())
        root.after(300, refresh)

    refresh()

    def revoke():
        if messagebox.askyesno("取消配对", "断开所有手机并退出？重新打开后需再次扫码。"):
            secret.unlink()
            root.destroy()

    ttk.Button(frame, text="取消所有配对并退出", command=revoke).pack(pady=(12, 0))
    root.mainloop()


if __name__ == "__main__":
    root = tk.Tk()
    try:
        main(root)
    except (Exception, SystemExit) as exc:
        messagebox.showerror("启动失败", f"请检查网络和端口 18763，确认程序未重复打开。\n{exc}")
