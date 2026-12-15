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
import time
import tkinter as tk
from tkinter import messagebox

import pyperclip
import qrcode
from desktop_ui import Window
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from flask import Flask, request
from werkzeug.serving import make_server

from voice_input.utils import get_local_ip, is_ip_allowed

NETWORKS = ["192.168.0.0/16", "10.0.0.0/8", "172.16.0.0/12"]


def foreground():
    import ctypes
    user = ctypes.windll.user32
    user.GetForegroundWindow.restype = ctypes.c_void_p
    hwnd = user.GetForegroundWindow()
    pid = ctypes.c_ulong()
    if hwnd and user.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid)):
        if pid.value != os.getpid():
            return hwnd
    return None


def deliver_text(text, paste, send):
    pyperclip.copy(text)
    if not paste.is_set():
        return
    # Only the local switches can arm Enter. Never retry after a partial delivery.
    auto_send = send.is_set()
    try:
        target = foreground()
        import keyboard
        time.sleep(0.08)
        if not target or not paste.is_set() or foreground() != target:
            return "已复制，未自动粘贴"
        keyboard.press_and_release("ctrl+v")
        if auto_send:
            time.sleep(0.25)
            if not (paste.is_set() and send.is_set()) or foreground() != target:
                return "已尝试粘贴，已取消回车"
            keyboard.press_and_release("enter")
            return "已模拟粘贴和回车"
    except Exception:
        return "已复制，请检查粘贴和发送结果"


def receiver(token, deliver, report=lambda *args: None):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 65536

    @app.post("/pair")
    @app.post("/input")
    def receive():
        if not is_ip_allowed(request.remote_addr, NETWORKS) or not hmac.compare_digest(
            request.headers.get("Authorization", "").encode(), ("Bearer " + token).encode()
        ):
            return "", 403
        if request.path == "/pair":
            report("pair", request.remote_addr, "配对已确认，等待手机发送文字")
            return "", 204
        body = request.get_json()
        text = body.get("text") if isinstance(body, dict) else None
        if not isinstance(text, str) or not text.strip() or "\x00" in text:
            return "", 400
        try:
            note = deliver(text)
        except Exception:
            report("error", request.remote_addr, "剪贴板写入失败，请关闭占用程序后重试")
            return "", 503
        report("text", request.remote_addr, note or f"已复制 {len(text)} 个字符")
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
    import psutil
    import sys
    import subprocess
    import ctypes

    def addresses():
        active = psutil.net_if_stats()
        found = [get_local_ip()]
        for name, records in psutil.net_if_addrs().items():
            if name in active and active[name].isup:
                found.extend(a.address for a in records if a.family == socket.AF_INET)
        return list(dict.fromkeys(ip for ip in found if is_ip_allowed(ip, NETWORKS)))[:6]

    ips = addresses()
    if not ips:
        raise RuntimeError("请先连接手机热点或局域网，再打开程序。")
    paste = threading.Event()
    send = threading.Event()
    events = queue.SimpleQueue()
    lock = threading.Lock()

    def report(event, addr, note):
        events.put((event, addr, note))

    def deliver(text):
        with lock:
            return deliver_text(text, paste, send)

    server = make_server("0.0.0.0", 18763, receiver(token, deliver, report),
                         ssl_context=ctx, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    def make_qr(order, size):
        qr = qrcode.QRCode(box_size=1)
        qr.add_data(f"VI2|{','.join(order)}|{fingerprint}|{token}")
        qr.make(fit=True)
        qr.box_size = max(1, size // (qr.modules_count + 2 * qr.border))
        return qr.make_image().convert("RGB")

    def refresh():
        while not events.empty():
            event, addr, note = events.get()
            when = dt.datetime.now().strftime("%H:%M:%S")
            ui.notify(f"{when}    {note}", event == "error",
                      addr if event in ("pair", "text") else None)
        root.after(150, refresh)

    def hotspot():
        ip = ui.address.get()
        if not getattr(sys, "frozen", False):
            return
        # Only allow this executable from the selected Wi-Fi gateway on one port.
        ps = os.path.join(os.environ["SystemRoot"], "System32", "WindowsPowerShell",
                          "v1.0", "powershell.exe")
        try:
            command = ("Get-NetIPConfiguration | Where-Object { $_.IPv4Address.IPAddress "
                       "-contains '" + ip + "' } | ForEach-Object { $_.IPv4DefaultGateway.NextHop }")
            gw = subprocess.check_output([ps, "-NoProfile", "-NonInteractive", "-Command", command],
                    creationflags=subprocess.CREATE_NO_WINDOW, timeout=12).decode("ascii").strip()
            if not is_ip_allowed(gw, NETWORKS):
                raise ValueError()
        except Exception:
            messagebox.showinfo("热点连接", "没有找到该网卡的热点网关。请检查 Wi-Fi，并选择电脑的无线网卡地址。")
            return
        if not messagebox.askyesno("仅允许热点手机访问",
                f"请确认电脑已连接你自己的手机热点。\n\n手机网关   {gw}\n电脑地址   {ip}\n\n"
                "是否为本程序添加 Windows 防火墙入站规则？仅限上述无线连接地址及 TCP 18763。"
                "规则会保留，可在高级防火墙中删除 VoiceInput Hotspot。"):
            return
        netsh = os.path.join(os.environ["SystemRoot"], "System32", "netsh.exe")
        args = subprocess.list2cmdline(["advfirewall", "firewall", "add", "rule",
                "name=VoiceInput Hotspot", "dir=in", "action=allow", "protocol=TCP",
                "localport=18763", "interfacetype=wireless", "remoteip="+gw, "localip="+ip,
                "program="+sys.executable])
        result = ctypes.windll.shell32.ShellExecuteW(None, "runas", netsh, args, None, 1)
        if result > 32:
            ui.notify("授权完成后，请在手机上点「重试连接」")
        else:
            ui.notify("未能启动授权，请检查防火墙设置", True)

    def revoke():
        if messagebox.askyesno("取消配对", "断开所有手机并退出？重新打开后需再次扫码。"):
            secret.unlink()
            root.destroy()

    ui = Window(root, ips, make_qr, addresses, paste, hotspot, revoke, send)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    import sys
    import traceback
    check = "--check-startup" in sys.argv
    if os.name == "nt":
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    root = tk.Tk()
    if check:
        root.withdraw()
        root.after(1500, root.destroy)
    try:
        main(root)
    except (Exception, SystemExit) as exc:
        log = Path(os.environ["LOCALAPPDATA"]) / "VoiceInput" / "startup.log"
        detail = str(exc)
        try:
            log.write_text(traceback.format_exc(), encoding="utf-8")
            detail += f"\n诊断日志：{log}"
        except OSError:
            pass
        if not check:
            messagebox.showerror("启动失败", detail)
        sys.exit(1)
