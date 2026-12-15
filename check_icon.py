"""Inspect the on-disk executable before launching the app."""
import ctypes as ct
import struct
import sys
from pathlib import Path
import pefile


def check(path, strict):
    with pefile.PE(str(path)) as exe:
        types = {r.id:r.directory for r in exe.DIRECTORY_ENTRY_RESOURCE.entries}
        group = types[14].entries[0].directory.entries[0].data.struct
        data = exe.get_data(group.OffsetToData, group.Size)
        count = struct.unpack_from("<H",data,4)[0]
        sizes = {data[6+14*i] or 256 for i in range(count)}
        print(path, "embedded icon sizes", sorted(sizes),flush=True)
        if strict:
            assert sizes == {16,20,24,32,40,48,64,96,128,256}
            # Match every embedded image against the generated app icon.
            src = Path("voice.ico").read_bytes()
            entries = {r.id:r.directory.entries[0].data.struct for r in types[3].entries}
            for i in range(count):
                size, pos = struct.unpack_from("<II",src,6+16*i+8)
                icon_id = struct.unpack_from("<H",data,6+14*i+12)[0]
                item = entries[icon_id]
                assert exe.get_data(item.OffsetToData,item.Size) == src[pos:pos+size]
    for n in sorted(sizes):
        handle = ct.c_void_p()
        result = ct.windll.user32.PrivateExtractIconsW(
            str(path.resolve()),0,n,n,ct.byref(handle),None,1,0)
        assert result == 1 and handle.value, n
        ct.windll.user32.DestroyIcon(handle)
    print(path, "Windows shell icon extraction passed")


if Path("previous/VoiceInput.exe").exists():
    try:
        check(Path("previous/VoiceInput.exe"),False)
    except Exception as e:
        print("Old icon check:",repr(e))
check(Path(sys.argv[1]),True)
