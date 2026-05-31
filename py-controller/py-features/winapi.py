from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path
from typing import Callable, Optional, Tuple

IS_WINDOWS = sys.platform.startswith("win")

if IS_WINDOWS:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    LRESULT = ctypes.c_ssize_t
else:  # pragma: no cover - lets py_compile run outside Windows
    user32 = None
    kernel32 = None
    LRESULT = ctypes.c_ssize_t

VK = {
    "BACK": 0x08,
    "TAB": 0x09,
    "ENTER": 0x0D,
    "SHIFT": 0x10,
    "CTRL": 0x11,
    "ALT": 0x12,
    "ESC": 0x1B,
    "SPACE": 0x20,
    "LEFT": 0x25,
    "UP": 0x26,
    "RIGHT": 0x27,
    "DOWN": 0x28,
    "0": 0x30,
    "1": 0x31,
    "2": 0x32,
    "3": 0x33,
    "4": 0x34,
    "5": 0x35,
    "6": 0x36,
    "7": 0x37,
    "8": 0x38,
    "9": 0x39,
    "V": 0x56,
    "C": 0x43,
    "OEM_2": 0xBF,  # / ? on US/DE layouts via VK, same as AHK Send("/") intent.
}

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_MOUSEMOVE = 0x0200
WM_MOUSEWHEEL = 0x020A
WM_XBUTTONDOWN = 0x020B
WM_XBUTTONUP = 0x020C

WH_KEYBOARD_LL = 13
WH_MOUSE_LL = 14
HC_ACTION = 0
LLKHF_INJECTED = 0x10
LLMHF_INJECTED = 0x00000001

INPUT_KEYBOARD = 1
INPUT_MOUSE = 0
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
SW_RESTORE = 9
IDC_HAND = 32649


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class CURSORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hCursor", wintypes.HANDLE),
        ("ptScreenPos", POINT),
    ]


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class MSLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("pt", POINT),
        ("mouseData", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_void_p),
    ]


class INPUT_UNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", INPUT_UNION)]


LowLevelKeyboardProc = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM) if IS_WINDOWS else None
LowLevelMouseProc = ctypes.WINFUNCTYPE(LRESULT, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM) if IS_WINDOWS else None

if IS_WINDOWS:
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, ctypes.c_void_p, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK if hasattr(wintypes, "HHOOK") else wintypes.HANDLE
    user32.CallNextHookEx.argtypes = [wintypes.HHOOK if hasattr(wintypes, "HHOOK") else wintypes.HANDLE, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = LRESULT
    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK if hasattr(wintypes, "HHOOK") else wintypes.HANDLE]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL
    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL
    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.SendInput.argtypes = [wintypes.UINT, ctypes.c_void_p, ctypes.c_int]
    user32.SendInput.restype = wintypes.UINT
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetCursorPos.argtypes = [ctypes.POINTER(POINT)]
    user32.GetCursorPos.restype = wintypes.BOOL
    user32.WindowFromPoint.argtypes = [POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    user32.GetCursorInfo.argtypes = [ctypes.POINTER(CURSORINFO)]
    user32.GetCursorInfo.restype = wintypes.BOOL
    user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetClassNameW.restype = ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.ShowWindow.restype = wintypes.BOOL
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    user32.SetForegroundWindow.restype = wintypes.BOOL
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE


def _check_windows() -> None:
    if not IS_WINDOWS:
        raise RuntimeError("Windows API is only available on Windows")


def get_cursor_pos() -> Tuple[int, int]:
    _check_windows()
    pt = POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def window_from_point(x: int, y: int) -> int:
    _check_windows()
    user32.WindowFromPoint.argtypes = [POINT]
    user32.WindowFromPoint.restype = wintypes.HWND
    return int(user32.WindowFromPoint(POINT(x, y)) or 0)


def get_foreground_window() -> int:
    _check_windows()
    user32.GetForegroundWindow.restype = wintypes.HWND
    return int(user32.GetForegroundWindow() or 0)


def get_window_class(hwnd: Optional[int] = None) -> str:
    _check_windows()
    hwnd = hwnd or get_foreground_window()
    if not hwnd:
        return ""
    buf = ctypes.create_unicode_buffer(512)
    user32.GetClassNameW(wintypes.HWND(hwnd), buf, len(buf))
    return buf.value


def get_window_process_id(hwnd: Optional[int] = None) -> int:
    _check_windows()
    hwnd = hwnd or get_foreground_window()
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    return int(pid.value)


def get_process_name(hwnd: Optional[int] = None) -> str:
    _check_windows()
    pid = get_window_process_id(hwnd)
    if not pid:
        return ""
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not handle:
        return ""
    try:
        buf = ctypes.create_unicode_buffer(32768)
        size = wintypes.DWORD(len(buf))
        kernel32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
        if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
            return Path(buf.value).name.lower()
    finally:
        kernel32.CloseHandle(handle)
    return ""


def is_window_minimized(hwnd: int) -> bool:
    _check_windows()
    user32.IsIconic.argtypes = [wintypes.HWND]
    user32.IsIconic.restype = wintypes.BOOL
    return bool(user32.IsIconic(wintypes.HWND(hwnd)))


def restore_window(hwnd: int) -> None:
    _check_windows()
    user32.ShowWindow(wintypes.HWND(hwnd), SW_RESTORE)


def activate_window(hwnd: int) -> None:
    _check_windows()
    if not hwnd:
        return
    if is_window_minimized(hwnd):
        restore_window(hwnd)
    user32.SetForegroundWindow(wintypes.HWND(hwnd))


def get_current_cursor_handle() -> int:
    _check_windows()
    info = CURSORINFO()
    info.cbSize = ctypes.sizeof(CURSORINFO)
    if user32.GetCursorInfo(ctypes.byref(info)):
        return int(info.hCursor or 0)
    return 0


def get_hand_cursor_handle() -> int:
    _check_windows()
    user32.LoadCursorW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR]
    user32.LoadCursorW.restype = wintypes.HCURSOR
    # MAKEINTRESOURCE(IDC_HAND) => low integer resource pointer.
    resource = ctypes.cast(ctypes.c_void_p(IDC_HAND), wintypes.LPCWSTR)
    return int(user32.LoadCursorW(None, resource) or 0)


def is_hand_cursor() -> bool:
    try:
        return get_current_cursor_handle() == get_hand_cursor_handle()
    except Exception:
        return False


def _send_inputs(inputs: list[INPUT]) -> None:
    _check_windows()
    if not inputs:
        return
    arr = (INPUT * len(inputs))(*inputs)
    user32.SendInput(len(inputs), ctypes.byref(arr), ctypes.sizeof(INPUT))


def _keyboard_input(vk: int, flags: int = 0, scan: int = 0) -> INPUT:
    item = INPUT()
    item.type = INPUT_KEYBOARD
    item.u.ki = KEYBDINPUT(vk, scan, flags, 0, None)
    return item


def _mouse_input(flags: int) -> INPUT:
    item = INPUT()
    item.type = INPUT_MOUSE
    item.u.mi = MOUSEINPUT(0, 0, 0, flags, 0, None)
    return item


def key_down(vk: int) -> None:
    _send_inputs([_keyboard_input(vk)])


def key_up(vk: int) -> None:
    _send_inputs([_keyboard_input(vk, KEYEVENTF_KEYUP)])


def tap_key(vk: int) -> None:
    _send_inputs([_keyboard_input(vk), _keyboard_input(vk, KEYEVENTF_KEYUP)])


def hotkey(*vks: int) -> None:
    inputs: list[INPUT] = []
    for vk in vks:
        inputs.append(_keyboard_input(vk))
    for vk in reversed(vks):
        inputs.append(_keyboard_input(vk, KEYEVENTF_KEYUP))
    _send_inputs(inputs)


def send_ctrl_c() -> None:
    hotkey(VK["CTRL"], VK["C"])


def send_ctrl_v() -> None:
    hotkey(VK["CTRL"], VK["V"])


def send_ctrl_shift_v() -> None:
    hotkey(VK["CTRL"], VK["SHIFT"], VK["V"])


def send_alt_1() -> None:
    hotkey(VK["ALT"], VK["1"])


def send_alt_2() -> None:
    hotkey(VK["ALT"], VK["2"])


def send_text(text: str) -> None:
    inputs: list[INPUT] = []
    for ch in text:
        code = ord(ch)
        inputs.append(_keyboard_input(0, KEYEVENTF_UNICODE, code))
        inputs.append(_keyboard_input(0, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, code))
    _send_inputs(inputs)


def send_slash() -> None:
    send_text("/")


def click_left() -> None:
    _send_inputs([_mouse_input(MOUSEEVENTF_LEFTDOWN), _mouse_input(MOUSEEVENTF_LEFTUP)])


def click_middle() -> None:
    _send_inputs([_mouse_input(MOUSEEVENTF_MIDDLEDOWN), _mouse_input(MOUSEEVENTF_MIDDLEUP)])


def run_detached(command: str | list[str], *, cwd: str | os.PathLike[str] | None = None) -> None:
    creationflags = 0
    if IS_WINDOWS:
        creationflags = subprocess.CREATE_NEW_CONSOLE
    subprocess.Popen(command, cwd=cwd, shell=isinstance(command, str), creationflags=creationflags)


def open_powershell_noexit(ps1_path: str | os.PathLike[str], *args: str) -> None:
    quoted_args = [str(ps1_path), *map(str, args)]
    run_detached(["powershell.exe", "-NoExit", "-ExecutionPolicy", "Bypass", "-File", *quoted_args])


def strip_ansi(text: str) -> str:
    import re

    return re.sub(r"\x1B\[[0-?]*[ -/]*[@-~]", "", text)


class WindowsHooks:
    def __init__(self, keyboard_callback: Callable[[int, int, KBDLLHOOKSTRUCT], bool], mouse_callback: Callable[[int, int, MSLLHOOKSTRUCT], bool]):
        _check_windows()
        self.keyboard_callback = keyboard_callback
        self.mouse_callback = mouse_callback
        self._keyboard_proc = LowLevelKeyboardProc(self._keyboard_hook)
        self._mouse_proc = LowLevelMouseProc(self._mouse_hook)
        self.keyboard_hook = None
        self.mouse_hook = None
        self._running = False

    def _keyboard_hook(self, n_code: int, w_param: int, l_param: int) -> int:
        if n_code == HC_ACTION:
            info = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if not (info.flags & LLKHF_INJECTED):
                try:
                    if self.keyboard_callback(n_code, int(w_param), info):
                        return 1
                except Exception:
                    return 0
        return user32.CallNextHookEx(self.keyboard_hook, n_code, w_param, l_param)

    def _mouse_hook(self, n_code: int, w_param: int, l_param: int) -> int:
        if n_code == HC_ACTION:
            info = ctypes.cast(l_param, ctypes.POINTER(MSLLHOOKSTRUCT)).contents
            if not (info.flags & LLMHF_INJECTED):
                try:
                    if self.mouse_callback(n_code, int(w_param), info):
                        return 1
                except Exception:
                    return 0
        return user32.CallNextHookEx(self.mouse_hook, n_code, w_param, l_param)

    def run_message_loop(self) -> None:
        _check_windows()
        self._running = True
        self.keyboard_hook = user32.SetWindowsHookExW(WH_KEYBOARD_LL, self._keyboard_proc, kernel32.GetModuleHandleW(None), 0)
        self.mouse_hook = user32.SetWindowsHookExW(WH_MOUSE_LL, self._mouse_proc, kernel32.GetModuleHandleW(None), 0)
        if not self.keyboard_hook or not self.mouse_hook:
            raise ctypes.WinError(ctypes.get_last_error())

        msg = wintypes.MSG()
        while self._running and user32.GetMessageW(ctypes.byref(msg), None, 0, 0) != 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        self.stop()

    def stop(self) -> None:
        self._running = False
        if self.keyboard_hook:
            user32.UnhookWindowsHookEx(self.keyboard_hook)
            self.keyboard_hook = None
        if self.mouse_hook:
            user32.UnhookWindowsHookEx(self.mouse_hook)
            self.mouse_hook = None
