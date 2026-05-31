from __future__ import annotations

import threading
import time
from pathlib import Path

import context
import winapi


class GlobalBindings:
    def __init__(self, app):
        self.app = app
        self._mbutton_clicks = 0
        self._mbutton_timer: threading.Timer | None = None
        self._pressed_hotkeys: set[int] = set()
        self._hooks: winapi.WindowsHooks | None = None
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._hooks = winapi.WindowsHooks(self._keyboard_callback, self._mouse_callback)
        self._thread = threading.Thread(target=self._hooks.run_message_loop, name="windows-hooks", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._mbutton_timer:
            self._mbutton_timer.cancel()
        if self._hooks:
            self._hooks.stop()

    def _keyboard_callback(self, _n_code: int, w_param: int, info) -> bool:
        vk = int(info.vkCode)
        targets = {winapi.VK["3"], winapi.VK["4"], winapi.VK["5"], winapi.VK["7"], winapi.VK["9"]}
        if vk not in targets:
            return False

        if w_param in (winapi.WM_KEYDOWN, winapi.WM_SYSKEYDOWN):
            if vk in self._pressed_hotkeys:
                return True
            self._pressed_hotkeys.add(vk)
            if vk == winapi.VK["3"]:
                self.app.post(self.app.features.paste.paste_at_cursor)
            elif vk == winapi.VK["4"]:
                self.app.post(self._run_terminal_profile)
            elif vk == winapi.VK["5"]:
                self.app.post(winapi.send_alt_1)
            elif vk == winapi.VK["7"]:
                self.app.post(winapi.send_alt_2)
            elif vk == winapi.VK["9"]:
                self.app.post(winapi.send_slash)
            return True

        if w_param in (winapi.WM_KEYUP, winapi.WM_SYSKEYUP):
            self._pressed_hotkeys.discard(vk)
            return True

        return False

    def _mouse_callback(self, _n_code: int, w_param: int, _info) -> bool:
        if w_param in (winapi.WM_MBUTTONDOWN, winapi.WM_MBUTTONUP):
            if w_param == winapi.WM_MBUTTONDOWN:
                self._middle_button_down()
            return True
        return False

    def _middle_button_down(self) -> None:
        self._mbutton_clicks += 1
        if self._mbutton_clicks == 1:
            self._mbutton_timer = threading.Timer(0.25, self._middle_single_fire)
            self._mbutton_timer.daemon = True
            self._mbutton_timer.start()
        elif self._mbutton_clicks == 2:
            if self._mbutton_timer:
                self._mbutton_timer.cancel()
            self._mbutton_clicks = 0
            self.app.post(winapi.send_alt_1)

    def _middle_single_fire(self) -> None:
        self._mbutton_clicks = 0
        self.app.post(self._handle_single_middle)

    def _handle_single_middle(self) -> None:
        try:
            active_proc = winapi.get_process_name()
            is_browser = context.is_browser_process(active_proc)
            if is_browser and winapi.is_hand_cursor():
                winapi.click_middle()
            else:
                self.app.menu.show()
        except Exception as exc:
            self.app.log(f"Middle click error: {exc}")
            self.app.menu.show()

    def _run_terminal_profile(self) -> None:
        wt = Path(r"C:\Users\paul\AppData\Local\Microsoft\WindowsApps\Microsoft.WindowsTerminalPreview_8wekyb3d8bbwe\wt.exe")
        try:
            winapi.run_detached([str(wt), "-p", "Gemini YOLO"])
        except Exception as exc:
            self.app.log(f"Terminal profile start failed: {exc}")
