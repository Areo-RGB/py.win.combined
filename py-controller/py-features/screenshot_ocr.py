from __future__ import annotations

import winapi


def screenshot() -> None:
    winapi.send_alt_1()


def ocr() -> None:
    winapi.send_alt_2()
