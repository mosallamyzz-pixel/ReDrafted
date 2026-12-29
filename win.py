"""The Windows parts: keys, clipboard, the program in front, and the tray icon."""
import ctypes, os, time
from ctypes import wintypes as w

from words import say

u, k32 = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
shell, dwm = ctypes.WinDLL('shell32', use_last_error=True), ctypes.WinDLL('dwmapi')
LRESULT, PTR = ctypes.c_ssize_t, ctypes.c_size_t
MAGIC = 0x4D525754                                      # marks our own key presses
CTRL, SHIFT, ALT, LWIN, RWIN, SPACE = 0x11, 0x10, 0x12, 0x5B, 0x5C, 0x20


KEYS = {'Space': SPACE, **{chr(c): c for c in (*range(0x30, 0x3A), *range(0x41, 0x5B))}, **{f'F{n}': 0x6F + n for n in range(1, 25)}}


def shortcut(name):
    """(modifiers, key) of a shortcut such as Ctrl+Shift+E, the way Windows wants them. ValueError says why one is no good."""
    *held, key = name.split('+')
    flags = [dict(Alt=1, Ctrl=2, Shift=4).get(h) for h in held]
    if key not in KEYS or None in flags or len(set(flags)) < len(flags):
        raise ValueError(say('Use Ctrl, Alt or Shift with a letter, a number or Space. F1 to F12 also work.'))
    if name == 'Alt+F4':
        raise ValueError(say('Alt+F4 closes programs. Choose another one.'))
    if key == 'Space' and not {1, 2} & set(flags):
        raise ValueError(say('Hold Ctrl or Alt with Space.'))
    if len(key) == 1 and (len(flags) < 2 or not {1, 2} & set(flags)):
        raise ValueError(say('With a letter or a number, hold two of Ctrl, Alt and Shift. One alone belongs to other programs.'))
    return sum(flags), KEYS[key]


def sig(fn, res, *args):
    fn.restype, fn.argtypes = res, args


WNDPROC = ctypes.WINFUNCTYPE(LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)


class WNDCLASS(ctypes.Structure):
    _fields_ = [('style', w.UINT), ('proc', WNDPROC), ('a', ctypes.c_int), ('b', ctypes.c_int), ('inst', w.HINSTANCE),
                ('icon', w.HICON), ('cursor', w.HANDLE), ('brush', w.HBRUSH), ('menu', w.LPCWSTR), ('name', w.LPCWSTR)]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('vk', w.WORD), ('scan', w.WORD), ('flags', w.DWORD), ('time', w.DWORD), ('extra', PTR)]


class INPUT(ctypes.Structure):
    class U(ctypes.Union):
        _fields_ = [('ki', KEYBDINPUT), ('pad', ctypes.c_byte * 32)]
    _fields_ = [('type', w.DWORD), ('u', U)]


class NOTIFYICON(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('hwnd', w.HWND), ('id', w.UINT), ('flags', w.UINT), ('cb', w.UINT), ('icon', w.HICON),
                ('tip', w.WCHAR * 128), ('state', w.DWORD), ('mask', w.DWORD), ('info', w.WCHAR * 256), ('ver', w.UINT),
                ('title', w.WCHAR * 64), ('iflags', w.DWORD), ('guid', ctypes.c_byte * 16), ('balloon', w.HICON)]


class MONITOR(ctypes.Structure):
    _fields_ = [('size', w.DWORD), ('all', w.RECT), ('work', w.RECT), ('flags', w.DWORD)]


sig(u.DefWindowProcW, LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
sig(u.CreateWindowExW, w.HWND, w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD, *[ctypes.c_int] * 4, w.HWND, w.HMENU, w.HINSTANCE, w.LPVOID)
sig(u.RegisterClassW, w.ATOM, ctypes.POINTER(WNDCLASS))
sig(u.FindWindowW, w.HWND, w.LPCWSTR, w.LPCWSTR)
sig(u.PostMessageW, w.BOOL, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
sig(u.SendMessageW, LRESULT, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
sig(u.UnregisterHotKey, w.BOOL, w.HWND, ctypes.c_int)
sig(u.RegisterHotKey, w.BOOL, w.HWND, ctypes.c_int, w.UINT, w.UINT)
sig(u.SetTimer, PTR, w.HWND, PTR, w.UINT, w.LPVOID)
sig(u.SendInput, w.UINT, w.UINT, ctypes.c_void_p, ctypes.c_int)
sig(u.GetAsyncKeyState, ctypes.c_short, ctypes.c_int)
sig(u.GetForegroundWindow, w.HWND)
sig(u.SetForegroundWindow, w.BOOL, w.HWND)
sig(u.GetWindowThreadProcessId, w.DWORD, w.HWND, ctypes.POINTER(w.DWORD))
sig(u.GetWindowTextW, ctypes.c_int, w.HWND, w.LPWSTR, ctypes.c_int)
sig(u.IsWindow, w.BOOL, w.HWND)
sig(u.IsWindowVisible, w.BOOL, w.HWND)
sig(u.GetWindowLongPtrW, LRESULT, w.HWND, ctypes.c_int)
sig(u.SetWindowLongPtrW, LRESULT, w.HWND, ctypes.c_int, LRESULT)
sig(u.SetWindowPos, w.BOOL, w.HWND, w.HWND, *[ctypes.c_int] * 4, w.UINT)
sig(u.MonitorFromPoint, w.HANDLE, w.POINT, w.DWORD)
sig(u.GetMonitorInfoW, w.BOOL, w.HANDLE, ctypes.POINTER(MONITOR))
sig(u.OpenClipboard, w.BOOL, w.HWND)
sig(u.GetClipboardData, w.HANDLE, w.UINT)
sig(u.SetClipboardData, w.HANDLE, w.UINT, w.HANDLE)
sig(u.EnumClipboardFormats, w.UINT, w.UINT)
sig(u.RegisterClipboardFormatW, w.UINT, w.LPCWSTR)
sig(u.LoadImageW, w.HANDLE, w.HINSTANCE, w.LPCWSTR, w.UINT, ctypes.c_int, ctypes.c_int, w.UINT)
sig(u.CreatePopupMenu, w.HMENU)
sig(u.AppendMenuW, w.BOOL, w.HMENU, w.UINT, PTR, w.LPCWSTR)
sig(u.TrackPopupMenu, ctypes.c_int, w.HMENU, w.UINT, ctypes.c_int, ctypes.c_int, ctypes.c_int, w.HWND, w.LPVOID)
sig(u.DestroyMenu, w.BOOL, w.HMENU)
sig(u.MapVirtualKeyW, w.UINT, w.UINT, w.UINT)
sig(shell.Shell_NotifyIconW, w.BOOL, w.DWORD, ctypes.POINTER(NOTIFYICON))
sig(dwm.DwmSetWindowAttribute, ctypes.c_long, w.HWND, w.DWORD, ctypes.c_void_p, w.DWORD)
sig(k32.GlobalAlloc, w.HANDLE, w.UINT, PTR)
sig(k32.GlobalLock, ctypes.c_void_p, w.HANDLE)
sig(k32.GlobalUnlock, w.BOOL, w.HANDLE)
sig(k32.GlobalSize, PTR, w.HANDLE)
sig(k32.OpenProcess, w.HANDLE, w.DWORD, w.BOOL, w.DWORD)
sig(k32.CloseHandle, w.BOOL, w.HANDLE)
sig(k32.GetModuleHandleW, w.HMODULE, w.LPCWSTR)
sig(k32.CreateMutexW, w.HANDLE, w.LPVOID, w.BOOL, w.LPCWSTR)
sig(u.GetDpiForWindow, w.UINT, w.HWND)
sig(u.IsHungAppWindow, w.BOOL, w.HWND)
sig(u.GetWindowRect, w.BOOL, w.HWND, ctypes.POINTER(w.RECT))
sig(k32.QueryFullProcessImageNameW, w.BOOL, w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD))


class ClipboardBusy(Exception):
    """Another program is holding the clipboard."""


def press(*chords):
    """Press chords by key position, so it works whichever keyboard language is on. They go out as one batch."""
    seq = [e for keys in chords for e in [(k, 0) for k in keys] + [(k, 2) for k in reversed(keys)]]
    arr = (INPUT * len(seq))()
    for i, (vk, up) in enumerate(seq):
        arr[i].type = 1
        arr[i].u.ki = KEYBDINPUT(vk, u.MapVirtualKeyW(vk, 0), up, 0, MAGIC)
    u.SendInput(len(seq), arr, ctypes.sizeof(INPUT))


def released(key=SPACE, wait=1.0):
    """Wait until the shortcut's own keys are up, so they do not mix with ours."""
    end = time.time() + wait
    while any(u.GetAsyncKeyState(k) & 0x8000 for k in (CTRL, SHIFT, ALT, LWIN, RWIN, key)):
        if time.time() > end:
            return False
        time.sleep(0.01)
    return True


class Clipboard:
    TEXT = 13

    def __init__(self, hwnd):
        self.hwnd = hwnd                                 # must belong to the thread that handles window messages
        self.html = u.RegisterClipboardFormatW('HTML Format')
        self.private = [u.RegisterClipboardFormatW(n) for n in
                        ('ExcludeClipboardContentFromMonitorProcessing', 'CanIncludeInClipboardHistory', 'CanUploadToCloudClipboard')]

    def _open(self):
        for _ in range(60):
            if u.OpenClipboard(self.hwnd):
                return True
            time.sleep(0.01)
        return False

    def _read(self, fmt):
        h = u.GetClipboardData(fmt)
        p = k32.GlobalLock(h) if h else None
        if not p:
            return None
        try:
            return ctypes.string_at(p, k32.GlobalSize(h))
        finally:
            k32.GlobalUnlock(h)

    def save(self):
        """Copy out everything on the clipboard (text, pictures, files), so it can be put back."""
        items, total = [], 0
        if not self._open():
            raise ClipboardBusy
        try:
            f = u.EnumClipboardFormats(0)
            while f:
                if f not in (2, 3, 9, 14) and not 0x80 <= f <= 0x8F and not 0x200 <= f <= 0x3FF:
                    data = self._read(f)
                    if data is not None and total + len(data) < 64 << 20:
                        items.append((f, data))
                        total += len(data)
                f = u.EnumClipboardFormats(f)
        finally:
            u.CloseClipboard()
        return items

    def put(self, items):
        if not self._open():
            return False
        try:
            u.EmptyClipboard()
            for f, data in items:
                h = k32.GlobalAlloc(2, max(len(data), 1))
                ctypes.memmove(k32.GlobalLock(h), data, len(data))
                k32.GlobalUnlock(h)
                u.SetClipboardData(f, h)
            return True
        finally:
            u.CloseClipboard()

    def put_text(self, text, private=True):
        """private: for a moment only, kept out of the clipboard history."""
        flags = [(f, b'\0\0\0\0') for f in self.private] if private else []
        return self.put([(self.TEXT, (text.replace('\r\n', '\n').replace('\n', '\r\n') + '\0').encode('utf-16-le'))] + flags)

    def text(self):
        """The text on the clipboard now."""
        if not self._open():
            return ''
        try:
            data = self._read(self.TEXT)
        finally:
            u.CloseClipboard()
        return data.decode('utf-16-le', 'ignore').split('\0')[0] if data else ''

    def copy(self, wait):
        """Send Ctrl+C and return the copied text, or None if nothing was copied."""
        seq = u.GetClipboardSequenceNumber()
        press((CTRL, ord('C')))
        end = time.time() + wait
        while u.GetClipboardSequenceNumber() == seq:
            if time.time() > end:
                return None
            time.sleep(0.01)
        time.sleep(0.03)
        if not self._open():
            return None
        try:
            data = self._read(self.TEXT)
        finally:
            u.CloseClipboard()
        return data.decode('utf-16-le', 'ignore').split('\0')[0] if data else None


def front():
    """(window, program name) of the window in front."""
    h = u.GetForegroundWindow()
    pid, buf, n = w.DWORD(), ctypes.create_unicode_buffer(600), w.DWORD(600)
    u.GetWindowThreadProcessId(h, ctypes.byref(pid))
    p, exe = k32.OpenProcess(0x1000, False, pid.value), ''
    if p:
        if k32.QueryFullProcessImageNameW(p, 0, buf, ctypes.byref(n)):
            exe = os.path.basename(buf.value).lower()
        k32.CloseHandle(p)
    return h, exe


def title(hwnd):
    buf = ctypes.create_unicode_buffer(300)
    u.GetWindowTextW(hwnd, buf, 300)
    return buf.value


def bring(hwnd, wait=1.0):
    """Put a window in front, and wait until it is."""
    end = time.time() + wait
    while u.GetForegroundWindow() != hwnd:
        if time.time() > end or not u.IsWindow(hwnd):
            return False
        if not u.SetForegroundWindow(hwnd):
            press((ALT, 0xE8))                                # Windows only allows this right after a key press; E8 is no key, so no menu opens
        time.sleep(0.02)
    return True


def free():
    """Nothing full screen, no presentation, and somebody is there: a page may show itself."""
    state = ctypes.c_int()
    return shell.SHQueryUserNotificationState(ctypes.byref(state)) != 0 or state.value not in (1, 2, 3, 4)


def by_the_clock(width, height):
    a = screen(w.POINT(0, 0))
    return on_screen(a.right - 1, a.bottom - 1, width, height)


def screen(pt):
    """The part of the screen at this point that the taskbar leaves free."""
    m = MONITOR(size=ctypes.sizeof(MONITOR))
    u.GetMonitorInfoW(u.MonitorFromPoint(pt, 2), ctypes.byref(m))
    return m.work


def on_screen(x, y, width, height):
    """The nearest spot where a window of this size is completely visible."""
    a = screen(w.POINT(x, y))
    return max(a.left + 8, min(x, a.right - 8 - width)), max(a.top + 8, min(y, a.bottom - 8 - height))


def beside_pointer(width, height):
    """Where a window of this size fits next to the mouse pointer."""
    pt = w.POINT()
    u.GetCursorPos(ctypes.byref(pt))
    a = screen(pt)
    x = pt.x + 12 if pt.x + 12 + width <= a.right - 8 else pt.x - 12 - width
    return on_screen(x, pt.y + 12, width, height)
