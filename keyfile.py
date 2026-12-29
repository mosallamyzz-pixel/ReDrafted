"""Keeps the Gemini key on this PC. Windows encrypts it for the person who is signed in (DPAPI): copied elsewhere, the file is useless."""
import ctypes, os, re
from ctypes import wintypes as w


class Blob(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('data', ctypes.POINTER(ctypes.c_char))]


def _windows(call, data):
    src, out = Blob(len(data), ctypes.cast(ctypes.create_string_buffer(data, len(data)), ctypes.POINTER(ctypes.c_char))), Blob()
    if not getattr(ctypes.windll.crypt32, call)(ctypes.byref(src), None, None, None, None, 1, ctypes.byref(out)):
        raise OSError(call + ' failed')
    try:
        return ctypes.string_at(out.data, out.size)
    finally:
        ctypes.windll.kernel32.LocalFree(out.data)


def save(path, key):
    with open(path + '.tmp', 'wb') as f:
        f.write(_windows('CryptProtectData', key.encode()))
    os.replace(path + '.tmp', path)


def load(path):
    """The key, or '' when there is none that this user can read."""
    try:
        with open(path, 'rb') as f:
            return _windows('CryptUnprotectData', f.read()).decode()
    except (OSError, ValueError):
        return ''


def clean(text):
    """The key in what was pasted, or '' when it cannot be one. Anything else on the clipboard stays unread and unsent."""
    text = (text or '').strip().strip('"\'')
    return text if re.fullmatch(r'[A-Za-z0-9_.\-]{30,200}', text) else ''
