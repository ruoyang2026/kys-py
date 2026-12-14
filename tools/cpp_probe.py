import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cap_win import EXE, GAME, capture_printwindow, find_windows

user32 = ctypes.windll.user32
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
MK_LBUTTON = 0x0001


def click(hwnd, x, y):
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.2)
    user32.SetCursorPos(pt.x + int(x), pt.y + int(y))
    time.sleep(0.05)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.08)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.2)


def shot(hwnd, w, h, path):
    img = capture_printwindow(hwnd, w, h)
    if img is not None:
        img.save(path)
        print("saved", path)
    return img


def main():
    proc = subprocess.Popen([EXE, GAME], cwd=os.path.dirname(EXE))
    try:
        hwnd = None
        end = time.time() + 30
        while time.time() < end:
            wins = find_windows(proc.pid)
            if wins:
                _, hwnd, title, cls, w, h = wins[0]
                break
            time.sleep(0.3)
        if not hwnd:
            print("no window")
            return 1
        time.sleep(7)
        shot(hwnd, w, h, "out/probe0.png")
        click(hwnd, 648, 566)
        time.sleep(1.0)
        shot(hwnd, w, h, "out/probe1.png")
        click(hwnd, 600, 342)
        time.sleep(2.0)
        shot(hwnd, w, h, "out/probe2.png")
        return 0
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    raise SystemExit(main())
