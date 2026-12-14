"""Drive the original C++ game with focus + synthetic input, capture key frames."""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cap_win import EXE, GAME, capture_printwindow, find_windows

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

VK_LEFT = 0x25
VK_RIGHT = 0x27
VK_UP = 0x26
VK_DOWN = 0x28


def focus(hwnd):
    fg = user32.GetForegroundWindow()
    if fg != hwnd:
        tid_fg = user32.GetWindowThreadProcessId(fg, None)
        tid_me = kernel32.GetCurrentThreadId()
        user32.AttachThreadInput(tid_me, tid_fg, True)
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
        user32.BringWindowToTop(hwnd)
        user32.SetActiveWindow(hwnd)
        user32.AttachThreadInput(tid_me, tid_fg, False)
        time.sleep(0.3)
    print("foreground ok:", user32.GetForegroundWindow() == hwnd)


def client_origin(hwnd):
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return pt.x, pt.y


def click(hwnd, x, y):
    focus(hwnd)
    ox, oy = client_origin(hwnd)
    user32.SetCursorPos(ox + x, oy + y)
    time.sleep(0.08)
    user32.mouse_event(0x0002, 0, 0, 0, 0)
    time.sleep(0.1)
    user32.mouse_event(0x0004, 0, 0, 0, 0)
    time.sleep(0.25)


def key(hwnd, vk, hold=0.6):
    focus(hwnd)
    user32.keybd_event(vk, 0, 0, 0)
    time.sleep(hold)
    user32.keybd_event(vk, 0, 2, 0)
    time.sleep(0.2)


def shot(hwnd, w, h, path):
    img = capture_printwindow(hwnd, w, h)
    if img is not None:
        img.save(path)
        print("saved", path)


def start():
    proc = subprocess.Popen([EXE, GAME], cwd=os.path.dirname(EXE))
    hwnd = None
    end = time.time() + 30
    while time.time() < end:
        wins = find_windows(proc.pid)
        if wins:
            _, hwnd, title, cls, w, h = wins[0]
            break
        time.sleep(0.3)
    return proc, hwnd, w, h


def scenario(slot, prefix):
    proc, hwnd, w, h = start()
    try:
        if not hwnd:
            print("no window")
            return
        time.sleep(7)
        focus(hwnd)
        shot(hwnd, w, h, f"out/{prefix}_0_title.png")
        click(hwnd, 648, 566)          # 载入进度
        time.sleep(1.0)
        shot(hwnd, w, h, f"out/{prefix}_1_load.png")
        if slot == 2:
            key(hwnd, VK_DOWN, 0.12)
        key(hwnd, 0x0D, 0.12)
        time.sleep(2.0)
        shot(hwnd, w, h, f"out/{prefix}_2_scene.png")
        if slot == 0:
            key(hwnd, VK_LEFT, 0.8)
            time.sleep(0.6)
            shot(hwnd, w, h, f"out/{prefix}_3_walk.png")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


if __name__ == "__main__":
    slot = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    prefix = sys.argv[2] if len(sys.argv) > 2 else f"cpp_s{slot}"
    scenario(slot, prefix)
