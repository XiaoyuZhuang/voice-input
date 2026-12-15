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
                if node.get('text') == label:
                    return node
        except (ET.ParseError, subprocess.CalledProcessError):
            continue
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
