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
            deliver(text)
        except Exception:
            report("error", request.remote_addr, "剪贴板写入失败，请关闭占用程序后重试")
            return "", 503
        report("text", request.remote_addr, f"已复制 {len(text)} 个字符")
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
    events = queue.SimpleQueue()
    lock = threading.Lock()

    def report(event, addr, note):
        events.put((event, addr, note))

    def deliver(text):
        with lock:
            pyperclip.copy(text)
            if paste.is_set():
                _do_keyboard_action("paste", text)

    server = make_server("0.0.0.0", 18763, receiver(token, deliver, report),
                         ssl_context=ctx, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    black, mint, gray = "#000000", "#65f2c4", "#abb7b5"
    root.configure(bg=black)
    root.resizable(False, False)
    root.option_add("*Font", "{Microsoft YaHei UI} 10")
    frame = tk.Frame(root, bg=black, padx=24, pady=18)
    frame.pack()

    def label(text, color="white", size=10, weight="normal"):
        item = tk.Label(frame, text=text, bg=black, fg=color,
                        font=("Microsoft YaHei UI", size, weight))
        item.pack(pady=3)
        return item

    def button(parent, text, callback):
        return tk.Button(parent, text=text, command=callback, bg="#142923", fg=mint,
                         relief="flat", activebackground="#245444", activeforeground="white",
                         cursor="hand2", padx=12, pady=5, bd=0)

    label("语音输入   /   WINDOWS", mint, 10, "bold")
    title = label("扫码连接电脑", "white", 18, "bold")
    hint = label("支持手机热点和同一路由器下的设备", gray)
    view = tk.Canvas(frame, width=320, height=320, bg=black, highlightthickness=0)
    view.pack(pady=3)
    address = tk.StringVar(value=ips[0])
    picker = ttk.Combobox(frame, textvariable=address, values=ips, state="readonly",
                          width=20, justify="center")
    picker.pack(pady=4)
    detail = label("请用手机端扫描上方二维码", gray)
    auto = tk.BooleanVar()
    tk.Checkbutton(frame, text="自动粘贴到当前光标位置", variable=auto, bg=black,
                   selectcolor="#133a31", fg="white", activeforeground=mint,
                   activebackground=black, command=lambda: paste.set() if auto.get()
                   else paste.clear()).pack(pady=8)
    actions = tk.Frame(frame, bg=black)
    actions.pack(pady=6)
    paired = False

    def redraw(*args):
        nonlocal paired
        paired = False
        title.config(text="扫码连接电脑")
        hint.config(text="支持手机热点和同一路由器下的设备")
        detail.config(text="请用手机端扫描上方二维码", fg=gray)
        order = [address.get(), *(a for a in ips if a != address.get())]
        qr = qrcode.QRCode(box_size=1)
        qr.add_data(f"VI2|{','.join(order)}|{fingerprint}|{token}")
        qr.make(fit=True)
        qr.box_size = 316 // (qr.modules_count + 2 * qr.border)
        view.image = ImageTk.PhotoImage(qr.make_image().convert("RGB"))
        view.delete("all")
        view.create_image(160, 160, image=view.image)

    def reload_qr():
        new = addresses()
        if not new:
            messagebox.showinfo("网络未连接", "请先连接手机热点或 Wi-Fi。")
            return
        ips[:] = new
        picker.config(values=ips)
        address.set(ips[0])
        redraw()

    picker.bind("<<ComboboxSelected>>", redraw)
    redraw()

    def success(addr):
        nonlocal paired
        if not paired:
            view.delete("all")
            view.create_oval(66, 66, 254, 254, fill="#0b241d", outline=mint, width=2)
            view.create_line(116, 159, 147, 190, 207, 129, fill=mint, width=10,
                             capstyle="round", joinstyle="round")
            title.config(text="已配对成功")
            root.bell()
            paired = True
        hint.config(text="手机  " + addr + "    ·    可最小化接收文字")

    def refresh():
        while not events.empty():
            event, addr, note = events.get()
            if event in ("pair", "text"):
                success(addr)
            when = dt.datetime.now().strftime("%H:%M:%S")
            detail.config(text=f"{when}   {note}", fg="#ffaa85" if event == "error" else mint)
        root.after(150, refresh)

    refresh()

    def hotspot():
        ip = address.get()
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
            detail.config(text="授权完成后，请在手机上点「重试连接」", fg=mint)
        else:
            detail.config(text="未能启动授权，请检查防火墙设置", fg="#ffaa85")

    def revoke():
        if messagebox.askyesno("取消配对", "断开所有手机并退出？重新打开后需再次扫码。"):
            secret.unlink()
            root.destroy()

    button(actions, "刷新二维码", reload_qr).pack(side="left", padx=4)
    button(actions, "热点连接助手", hotspot).pack(side="left", padx=4)
    tk.Button(frame, text="取消所有配对并退出", command=revoke, bg=black, fg=gray,
              activebackground=black, activeforeground="white", relief="flat", bd=0).pack(pady=4)
    root.mainloop()


if __name__ == "__main__":
    root = tk.Tk()
    try:
        main(root)
    except (Exception, SystemExit) as exc:
        messagebox.showerror("启动失败", f"请检查网络和端口 18763，确认程序未重复打开。\n{exc}")
