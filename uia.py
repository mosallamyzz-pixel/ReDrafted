"""Just enough of Windows UI Automation to read the text around the cursor and select it again, without any keys."""
import ctypes, time
from ctypes import wintypes as w

ole, oleaut = ctypes.OleDLL('ole32'), ctypes.WinDLL('oleaut32')
oleaut.SysStringLen.argtypes = oleaut.SysFreeString.argtypes = oleaut.VariantClear.argtypes = [ctypes.c_void_p]
PARAGRAPH, START, END = 4, 0, 1
I, P = ctypes.c_int, ctypes.c_void_p


class Gone(OSError):
    """The app closed the window, or did not answer."""


class GUID(ctypes.Structure):
    _fields_ = [('b', ctypes.c_byte * 16)]

    def __init__(self, s):
        super().__init__()
        ole.CLSIDFromString(ctypes.c_wchar_p(s), ctypes.byref(self))


class Com:
    """A COM pointer; methods are called by their position in the interface."""
    def __init__(self, ptr):
        self.ptr = ptr

    def __del__(self):
        if self.ptr:
            self.call(2, check=False)
            self.ptr = None

    def call(self, index, *args, types=(), check=True):
        table = ctypes.cast(self.ptr, ctypes.POINTER(ctypes.POINTER(P))).contents
        hr = ctypes.WINFUNCTYPE(ctypes.c_long, P, *types)(table[index])(self.ptr, *args)
        if check and hr < 0:
            raise Gone(f'UI Automation call {index} failed: {hr & 0xFFFFFFFF:#x}')
        return hr

    def get(self, index, *args, types=(), out=P):
        """Call a method whose last parameter receives the result."""
        res = out()
        self.call(index, *args, ctypes.byref(res), types=(*types, ctypes.POINTER(out)))
        return (Com(res.value) if res.value else None) if out is P else res.value

    def string(self, index, *args, types=()):
        s = P()
        self.call(index, *args, ctypes.byref(s), types=(*types, ctypes.POINTER(P)))
        try:
            return ctypes.wstring_at(s, oleaut.SysStringLen(s)) if s.value else ''
        finally:
            oleaut.SysFreeString(s)


class Range(Com):
    """A stretch of text."""
    def copy(self):
        return Range.of(self.get(3))

    @staticmethod
    def of(com):
        r = Range(com.ptr)
        com.ptr = None
        return r

    def text(self, limit=20000):
        return self.string(12, limit, types=(I,))

    def empty(self):
        return self.compare(START, self, END) == 0

    def back(self, paragraphs):
        """Move the start back by whole paragraphs."""
        return self.get(14, START, PARAGRAPH, -paragraphs, types=(I, I, I), out=I)

    def compare(self, mine, other, theirs):
        """Below 0 if my end comes before the other range's end, 0 if equal, above 0 if after."""
        return self.get(5, mine, other.ptr, theirs, types=(I, P, I), out=I)

    def move(self, mine, other, theirs):
        self.call(15, mine, other.ptr, theirs, types=(I, P, I))

    def select(self):
        self.call(16)

    def readonly(self):
        """True when the app says this text cannot be edited, such as text on a web page."""
        v = (ctypes.c_byte * 24)()
        try:
            self.call(9, 40015, ctypes.byref(v), types=(I, P))
        except Gone:
            return False
        kind = ctypes.cast(v, ctypes.POINTER(ctypes.c_ushort))[0]
        value = ctypes.cast(ctypes.byref(v, 8), ctypes.POINTER(ctypes.c_short))[0]
        oleaut.VariantClear(ctypes.byref(v))
        return kind == 11 and value != 0                 # 11: a yes/no value

    def mixed(self):
        """True when a part of it is bold, italic or underlined and the rest is not. Pasted text cannot keep that."""
        core, varies = ctypes.WinDLL('UIAutomationCore'), P()
        core.UiaGetReservedMixedAttributeValue(ctypes.byref(varies))
        for attribute in (40007, 40014, 40030):          # weight, italic, underline
            v = (ctypes.c_byte * 24)()
            try:
                self.call(9, attribute, ctypes.byref(v), types=(I, P))
            except Gone:
                return False
            kind = ctypes.cast(v, ctypes.POINTER(ctypes.c_ushort))[0]
            found = ctypes.cast(ctypes.byref(v, 8), ctypes.POINTER(P))[0]
            oleaut.VariantClear(ctypes.byref(v))
            if kind == 13 and found == varies.value:     # 13: an object, here the one that stands for "it varies"
                return True
        return False

    def widen(self, characters):
        """Move the start back, to take in the text before it."""
        return self.get(14, START, 0, -characters, types=(I, I, I), out=I)


class UIA:
    def __init__(self):
        ole.CoInitializeEx(None, 0)
        p = P()
        ole.CoCreateInstance(ctypes.byref(GUID('{e22ad333-b25f-460c-83d0-0581107395c9}')), None, 1,
                             ctypes.byref(GUID('{34723aff-0c9d-49d0-9896-7ab52df8cd8a}')), ctypes.byref(p))
        self.auto = Com(p.value)
        for limit in (61, 63):                           # a program that does not answer is given 2 seconds, not 20
            self.auto.call(limit, 2000, types=(w.DWORD,))
        self.walker = self.auto.get(14)
        self.iid = GUID('{32eba289-3583-42c9-9c59-3b6d9a1e9b6a}')

    def element(self):
        """The field with the cursor."""
        return self.auto.get(8)

    def focused(self, el):
        """(text pattern, is password, class name) of a field."""
        if not el:
            return None, False, ''
        password, label = bool(el.get(35, out=I)), el.string(30)
        for _ in range(6):
            pat = el.get(16, 10014, types=(I,))
            if pat:
                q = P()
                pat.call(0, ctypes.byref(self.iid), ctypes.byref(q), types=(P, P))
                return Com(q.value), password, label
            el = self.walker.get(3, el.ptr, types=(P,))
            if not el:
                break
        return None, password, label

    def around(self, el, limit=2500):
        """The text of the page or document around a field, up to and including the selection."""
        ole.CoInitializeEx(None, 0)                      # may run on a thread of its own
        text, end = '', time.time() + 1.5
        for _ in range(40):
            if not el or time.time() > end:
                break
            pat = el.get(16, 10014, types=(I,))
            if pat:
                q = P()
                pat.call(0, ctypes.byref(self.iid), ctypes.byref(q), types=(P, P))
                sel = self.selection(Com(q.value))
                if sel:
                    sel.widen(limit)
                    found = sel.text(limit * 2)
                    if len(found) > len(text):
                        text = found
                    if len(text) >= limit:
                        break
            el = self.walker.get(3, el.ptr, types=(P,))
        return text

    @staticmethod
    def name(el):
        """What the field is called, such as Subject."""
        return el.string(23)

    @classmethod
    def sides(cls, pattern, sel, limit=600):
        """What stands in the field before and after the selection."""
        before, after = cls.box(pattern), cls.box(pattern)
        before.move(END, sel, START)
        after.move(START, sel, END)
        return before.text(limit), after.text(limit)

    @staticmethod
    def selection(pattern):
        """The selected range; empty when there is only a cursor."""
        arr = pattern.get(5)
        return Range.of(arr.get(4, 0, types=(I,))) if arr and arr.get(3, out=I) else None

    @staticmethod
    def box(pattern):
        """All the text of the field itself, and nothing around it."""
        return Range.of(pattern.get(7))
