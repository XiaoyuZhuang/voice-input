"""Smoke-test the actual windowed exe on a fresh Windows runner."""
import os
import ssl
import time
import json
import subprocess
import urllib.request
from pathlib import Path
import pyperclip

app = subprocess.Popen(['dist/VoiceInput.exe'])
try:
    folder = Path(os.environ["LOCALAPPDATA"]) / 'VoiceInput'
    for _ in range(45):
        time.sleep(1)
        if (folder/'pairing.txt').exists():
            break
    token = (folder/'pairing.txt').read_text().strip()
    ctx = ssl.create_default_context(cafile=str(folder/'identity.pem'))
    ctx.check_hostname = False  # use the exact local certificate on loopback
    time.sleep(4)
    import socket
    from voice_input.utils import get_local_ip
    ip = get_local_ip()
    for endpoint in ('pair', 'input'):
        req = urllib.request.Request(f'https://{ip}:18763/{endpoint}',
            json.dumps({'text':'语音输入测试'}).encode(),
            {'Content-Type':'application/json', 'Authorization':'Bearer '+token})
        with urllib.request.urlopen(req, context=ctx, timeout=8) as response:
            assert response.status == 204
    assert pyperclip.paste() == '语音输入测试'
    print('Packaged receiver accepted pairing and copied Unicode text')
finally:
    subprocess.run(['taskkill','/PID',str(app.pid),'/T','/F'])
