"""Check that tapping scan with permission granted opens a live camera."""
import re
import subprocess
import time
import xml.etree.ElementTree as ET


def adb(*args):
    return subprocess.check_output(['adb', *args], text=True)


def wait_for(label):
    for _ in range(10):
        time.sleep(1)
        try:
            adb('shell', 'uiautomator', 'dump', '/sdcard/ui.xml')
            tree = ET.fromstring(adb('exec-out', 'cat', '/sdcard/ui.xml'))
            for node in tree.iter('node'):
                if node.get('text') == label or node.get('class') == label:
                    return node
        except (ET.ParseError, subprocess.CalledProcessError):
            continue
    print(adb('exec-out', 'cat', '/sdcard/ui.xml')[:4500])
    print(adb('logcat', '-d', '-b', 'crash')[-4000:])
    raise AssertionError('Missing UI element: ' + label)


adb('install', '-g', 'VoiceInput.apk')
adb('shell', 'am', 'start', '-W', '-n', 'io.xz.voice/.MainActivity')
bounds = wait_for('扫码配对').get('bounds')
x, y, right, bottom = map(int, re.findall(r'\d+', bounds))
adb('shell', 'input', 'tap', str((x+right)//2), str((y+bottom)//2))
wait_for('请对准电脑上的二维码')
time.sleep(3)
wait_for('返回')
adb('shell', 'input', 'keyevent', '4')
wait_for('扫码配对')
print('Camera opened and returned to the pairing page')

# Use a disposable, rooted AOSP CI emulator to seed a saved QR, exactly as
# stored after scanning. Production phones do not require root or USB access.
import sys
import tempfile
import threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import desktop
from werkzeug.serving import make_server

def tap(node):
    x,y,r,b = map(int, re.findall(r'\d+', node.get('bounds')))
    adb('shell', 'input', 'tap', str((x+r)//2), str((y+b)//2))


with tempfile.TemporaryDirectory() as folder:
    ctx, fingerprint = desktop.identity(Path(folder))
    token = 'ab' * 24
    seen = []
    desktop.NETWORKS.append('127.0.0.0/8')  # emulator's 10.0.2.2 maps to host loopback
    server = make_server('127.0.0.1', 18763, desktop.receiver(token, seen.append), ssl_context=ctx)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    adb('shell', 'am', 'force-stop', 'io.xz.voice')
    adb('root')
    time.sleep(3)
    adb('wait-for-device')
    base = '/data/user/0/io.xz.voice'
    uid = adb('shell', 'stat', '-c', '%u', base).strip()
    prefs = base + '/shared_prefs'
    path = prefs + '/computer.xml'
    xml = Path(folder) / 'computer.xml'
    xml.write_text(f'<map><string name="qr">VI2|10.0.2.2|{fingerprint}|{token}</string></map>')
    adb('shell', 'mkdir', '-p', prefs)
    adb('push', str(xml), path)
    adb('shell', 'chown', uid+':'+uid, prefs, path)
    adb('shell', 'restorecon', '-R', prefs)
    adb('shell', 'am', 'start', '-W', '-n', 'io.xz.voice/.MainActivity')
    wait_for('已配对成功  ·  10.0.2.2')
    tap(wait_for('android.widget.EditText'))
    adb('shell', 'input', 'text', 'VoiceInputTest')
    tap(wait_for('发送到电脑'))
    wait_for('已复制到电脑  ·  10.0.2.2')
    assert seen == ['VoiceInputTest'], seen
    print('TLS pairing and text transfer passed')
    switch = wait_for('android.widget.Switch')
    assert switch.get('checked') == 'false'
    tap(switch)
    assert wait_for('android.widget.Switch').get('checked') == 'true'
    tap(wait_for('android.widget.EditText'))
    adb('shell', 'input', 'text', 'First')
    time.sleep(0.25)
    adb('shell', 'input', 'text', 'Second')
    time.sleep(0.45)
    assert seen == ['VoiceInputTest'], seen
    for _ in range(40):
        if len(seen) > 1: break
        time.sleep(0.1)
    if seen != ['VoiceInputTest', 'FirstSecond']:
        print(adb('logcat', '-d', '-b', 'crash')[-3000:])
        print(wait_for('android.widget.EditText').attrib, wait_for('android.widget.Switch').attrib)
    assert seen == ['VoiceInputTest', 'FirstSecond'], seen
    print('Debounced automatic send passed')
    send_node = wait_for('发送到电脑')
    adb('shell', 'input', 'text', 'Manual')
    tap(send_node)
    time.sleep(1.6)
    assert seen == ['VoiceInputTest', 'FirstSecond', 'Manual'], seen
    print('Manual send cancelled the automatic send')
    adb('shell', 'am', 'force-stop', 'io.xz.voice')
    adb('shell', 'am', 'start', '-W', '-n', 'io.xz.voice/.MainActivity')
    wait_for('已配对成功  ·  10.0.2.2')
    assert wait_for('android.widget.Switch').get('checked') == 'true'
    tap(wait_for('android.widget.EditText'))
    switch = wait_for('android.widget.Switch')
    adb('shell', 'input', 'text', 'Draft')
    tap(switch)
    time.sleep(1.5)
    assert len(seen) == 3, seen
    assert wait_for('android.widget.EditText').get('text') == 'Draft'
    print('Preference persisted and switching off cancelled pending send')
    server.shutdown()
