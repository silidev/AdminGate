"""In-memory Win32 HICON generator for AdminGate tray states."""

from __future__ import annotations

import ctypes
from ctypes import wintypes

_SIZE = 16
_BI_RGB = 0
_DIB_RGB_COLORS = 0

_GLYPH_A = (
    " ### ",
    "#   #",
    "#   #",
    "#####",
    "#   #",
    "#   #",
    "#   #",
)

_GLYPH_BANG = (
    "  #  ",
    "  #  ",
    "  #  ",
    "  #  ",
    "  #  ",
    "     ",
    "  #  ",
)


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _ICONINFO(ctypes.Structure):
    _fields_ = [
        ("fIcon", wintypes.BOOL),
        ("xHotspot", wintypes.DWORD),
        ("yHotspot", wintypes.DWORD),
        ("hbmMask", wintypes.HBITMAP),
        ("hbmColor", wintypes.HBITMAP),
    ]


_gdi32 = ctypes.windll.gdi32
_user32 = ctypes.windll.user32

_gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC, ctypes.POINTER(_BITMAPINFOHEADER), wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
]
_gdi32.CreateDIBSection.restype = wintypes.HBITMAP
_gdi32.CreateBitmap.argtypes = [
    ctypes.c_int, ctypes.c_int, wintypes.UINT, wintypes.UINT, ctypes.c_void_p,
]
_gdi32.CreateBitmap.restype = wintypes.HBITMAP
_gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
_user32.CreateIconIndirect.argtypes = [ctypes.POINTER(_ICONINFO)]
_user32.CreateIconIndirect.restype = wintypes.HICON
_user32.DestroyIcon.argtypes = [wintypes.HICON]


def _render_pixels(kind: str) -> bytes:
    """Return 16x16 BGRA premultiplied-alpha pixels for the tray icon state."""
    bg_colors = {
        "active": (31, 136, 229),    # blue
        "unread": (217, 119, 6),     # amber
        "confirm": (220, 38, 38),    # red
        "paused": (110, 118, 129),   # gray
    }
    r, g, b = bg_colors[kind]
    glyph = _GLYPH_BANG if kind == "confirm" else _GLYPH_A
    buf = bytearray(_SIZE * _SIZE * 4)

    for y in range(_SIZE):
        for x in range(_SIZE):
            dx = x - 7.5
            dy = y - 7.5
            dist2 = dx * dx + dy * dy
            if dist2 > 58.0:
                continue
            pr, pg, pb, pa = r, g, b, 255
            if kind == "paused" and abs((x + y) - 15) <= 1 and dist2 <= 44.0:
                pr, pg, pb = 235, 64, 52
            else:
                gx, gy = x - 5, y - 4
                if 0 <= gy < len(glyph) and 0 <= gx < len(glyph[0]):
                    if glyph[gy][gx] == "#":
                        pr, pg, pb = 255, 255, 255
            idx = ((_SIZE - 1 - y) * _SIZE + x) * 4
            buf[idx : idx + 4] = bytes((pb, pg, pr, pa))
    return bytes(buf)


def create_state_icon(kind: str) -> int:
    """Create a 16x16 Win32 HICON for 'active', 'unread', 'confirm', or 'paused'."""
    bmi = _BITMAPINFOHEADER(
        biSize=ctypes.sizeof(_BITMAPINFOHEADER),
        biWidth=_SIZE,
        biHeight=_SIZE,
        biPlanes=1,
        biBitCount=32,
        biCompression=_BI_RGB,
    )
    bits_ptr = ctypes.c_void_p()
    color_bmp = _gdi32.CreateDIBSection(
        None, ctypes.byref(bmi), _DIB_RGB_COLORS, ctypes.byref(bits_ptr), None, 0
    )
    if not color_bmp or not bits_ptr.value:
        raise OSError("CreateDIBSection failed")

    pixels = _render_pixels(kind)
    ctypes.memmove(bits_ptr.value, pixels, len(pixels))
    mask_bmp = _gdi32.CreateBitmap(_SIZE, _SIZE, 1, 1, None)
    icon_info = _ICONINFO(fIcon=True, hbmMask=mask_bmp, hbmColor=color_bmp)
    hicon = _user32.CreateIconIndirect(ctypes.byref(icon_info))
    _gdi32.DeleteObject(color_bmp)
    _gdi32.DeleteObject(mask_bmp)
    if not hicon:
        raise OSError("CreateIconIndirect failed")
    return int(hicon)


def destroy_icon(hicon: int | None) -> None:
    """Destroy an HICON created by create_state_icon."""
    if hicon:
        _user32.DestroyIcon(hicon)
