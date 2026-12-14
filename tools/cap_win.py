import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

from PIL import Image, ImageGrab

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
EXE = r"E:\ai-ad\gamer\kys-cpp-4in1\bin\kys.exe"
GAME = r"E:\ai-ad\gamer\kys-cpp-4in1\game"
PW_RENDERFULLCONTENT = 0x00000003

WNDENUMPROC = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wt.DWORD),
        ("biWidth", wt.LONG),
        ("biHeight", wt.LONG),
        ("biPlanes", wt.WORD),
        ("biBitCount", wt.WORD),
        ("biCompression", wt.DWORD),
        ("biSizeImage", wt.DWORD),
        ("biXPelsPerMeter", wt.LONG),
        ("biYPelsPerMeter", wt.LONG),
        ("biClrUsed", wt.DWORD),
        ("biClrImportant", wt.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


def get_client_size(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    return r.right, r.bottom


def get_class(hwnd):
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def get_title(hwnd):
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def find_windows(pid):
    found = []

    def cb(hwnd, _):
        p = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(p))
        if p.value == pid and user32.IsWindowVisible(hwnd):
            w, h = get_client_size(hwnd)
            found.append((w * h, hwnd, get_title(hwnd), get_class(hwnd), w, h))
        return True

    user32.EnumWindows(WNDENUMPROC(cb), 0)
    found.sort(reverse=True)
    return found


def capture_printwindow(hwnd, w, h):
    hdc = user32.GetDC(hwnd)
    if not hdc:
        return None
    memdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    old = gdi32.SelectObject(memdc, bmp)
    ok = user32.PrintWindow(hwnd, memdc, PW_RENDERFULLCONTENT)
    bi = BITMAPINFO()
    bi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bi.bmiHeader.biWidth = w
    bi.bmiHeader.biHeight = -h
    bi.bmiHeader.biPlanes = 1
    bi.bmiHeader.biBitCount = 32
    bi.bmiHeader.biCompression = 0
    buf = ctypes.create_string_buffer(w * h * 4)
    lines = gdi32.GetDIBits(memdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    gdi32.SelectObject(memdc, old)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(hwnd, hdc)
    if not ok or lines == 0:
        return None
    img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1).convert("RGB")
    return img


def client_rect_screen(hwnd):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y, r.right, r.bottom


def variance_ok(img):
    if img is None:
        return False
    ex = img.convert("L").getextrema()
    return ex[1] - ex[0] > 8


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "out/title_cpp.png"
    wait = float(sys.argv[2]) if len(sys.argv) > 2 else 8.0
    proc = subprocess.Popen([EXE, GAME], cwd=os.path.dirname(EXE))
    try:
        wins = []
        end = time.time() + 30
        while time.time() < end:
            wins = find_windows(proc.pid)
            if any(w >= 640 * 360 for _, _, _, _, w, h in wins):
                break
            time.sleep(0.3)
        for area, hwnd, title, cls, w, h in wins:
            print(f"window: {title!r} class={cls} {w}x{h} area={area}")
        if not wins:
            print("window not found")
            return 1
        _, hwnd, title, cls, w, h = wins[0]
        time.sleep(wait)
        img = capture_printwindow(hwnd, w, h)
        if not variance_ok(img):
            user32.ShowWindow(hwnd, 9)
            user32.SetForegroundWindow(hwnd)
            user32.BringWindowToTop(hwnd)
            time.sleep(1.0)
            x, y, cw, ch = client_rect_screen(hwnd)
            print("fallback screen grab", x, y, cw, ch)
            img = ImageGrab.grab(bbox=(x, y, x + cw, y + ch), all_screens=True)
        img.save(out)
        print("saved", out, img.size)
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())

