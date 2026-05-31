from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / "assets"
ICON_PATH = ASSET_DIR / "py-controller.ico"
PNG_PATH = ASSET_DIR / "py-controller.png"


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)


def write_png(path: Path, size: int, pixels: list[tuple[int, int, int, int]]) -> bytes:
    raw = bytearray()
    for y in range(size):
        raw.append(0)
        for x in range(size):
            raw.extend(pixels[y * size + x])
    data = b"\x89PNG\r\n\x1a\n"
    data += _chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
    data += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    data += _chunk(b"IEND", b"")
    path.write_bytes(data)
    return data


def mix(a: int, b: int, t: float) -> int:
    return max(0, min(255, round(a + (b - a) * t)))


def gradient(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return tuple(mix(a, b, t) for a, b in zip(c1, c2))


def rounded_rect_alpha(x: float, y: float, left: float, top: float, right: float, bottom: float, radius: float) -> float:
    if x < left or x > right or y < top or y > bottom:
        return 0.0
    cx = min(max(x, left + radius), right - radius)
    cy = min(max(y, top + radius), bottom - radius)
    dist = math.hypot(x - cx, y - cy)
    return max(0.0, min(1.0, radius + 0.75 - dist))


def blend(dst: tuple[int, int, int, int], src: tuple[int, int, int, int], alpha_scale: float = 1.0) -> tuple[int, int, int, int]:
    sr, sg, sb, sa = src
    dr, dg, db, da = dst
    sa = max(0, min(255, round(sa * alpha_scale)))
    a = sa / 255
    out_a = a + (da / 255) * (1 - a)
    if out_a <= 0:
        return (0, 0, 0, 0)
    r = round((sr * a + dr * (da / 255) * (1 - a)) / out_a)
    g = round((sg * a + dg * (da / 255) * (1 - a)) / out_a)
    b = round((sb * a + db * (da / 255) * (1 - a)) / out_a)
    return (r, g, b, round(out_a * 255))


def draw_thick_line(pixels: list[tuple[int, int, int, int]], size: int, p1: tuple[float, float], p2: tuple[float, float], width: float, color: tuple[int, int, int, int]) -> None:
    x1, y1 = p1
    x2, y2 = p2
    dx = x2 - x1
    dy = y2 - y1
    length2 = dx * dx + dy * dy
    radius = width / 2
    minx = max(0, int(min(x1, x2) - radius - 2))
    maxx = min(size - 1, int(max(x1, x2) + radius + 2))
    miny = max(0, int(min(y1, y2) - radius - 2))
    maxy = min(size - 1, int(max(y1, y2) + radius + 2))
    for y in range(miny, maxy + 1):
        for x in range(minx, maxx + 1):
            if length2 == 0:
                dist = math.hypot(x - x1, y - y1)
            else:
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
                px = x1 + t * dx
                py = y1 + t * dy
                dist = math.hypot(x - px, y - py)
            a = max(0.0, min(1.0, radius + 0.8 - dist))
            if a > 0:
                idx = y * size + x
                pixels[idx] = blend(pixels[idx], color, a)


def draw_circle(pixels: list[tuple[int, int, int, int]], size: int, cx: float, cy: float, radius: float, color: tuple[int, int, int, int]) -> None:
    for y in range(max(0, int(cy - radius - 2)), min(size - 1, int(cy + radius + 2)) + 1):
        for x in range(max(0, int(cx - radius - 2)), min(size - 1, int(cx + radius + 2)) + 1):
            dist = math.hypot(x - cx, y - cy)
            a = max(0.0, min(1.0, radius + 0.75 - dist))
            if a > 0:
                idx = y * size + x
                pixels[idx] = blend(pixels[idx], color, a)


def render(size: int) -> list[tuple[int, int, int, int]]:
    pixels: list[tuple[int, int, int, int]] = [(0, 0, 0, 0)] * (size * size)
    s = size / 256

    # Rounded gradient background.
    for y in range(size):
        for x in range(size):
            a = rounded_rect_alpha(x, y, 0, 0, size - 1, size - 1, 56 * s)
            if a <= 0:
                continue
            t = (x + y) / (2 * (size - 1))
            if t < 0.55:
                r, g, b = gradient((255, 138, 61), (224, 79, 67), t / 0.55)
            else:
                r, g, b = gradient((224, 79, 67), (155, 44, 88), (t - 0.55) / 0.45)
            pixels[y * size + x] = (r, g, b, round(255 * a))

    # Dark controller/terminal panel.
    left, top, right, bottom, rad = [v * s for v in (52, 40, 204, 216, 32)]
    for y in range(size):
        for x in range(size):
            a = rounded_rect_alpha(x, y, left, top, right, bottom, rad)
            if a <= 0:
                continue
            t = (y - top) / max(1, bottom - top)
            color = (*gradient((43, 48, 56), (23, 26, 32), t), 255)
            pixels[y * size + x] = blend(pixels[y * size + x], color, a)

    white = (247, 241, 232, 255)
    gold = (255, 210, 155, 255)
    draw_thick_line(pixels, size, (91 * s, 102 * s), (65 * s, 128 * s), 18 * s, white)
    draw_thick_line(pixels, size, (65 * s, 128 * s), (91 * s, 154 * s), 18 * s, white)
    draw_thick_line(pixels, size, (121 * s, 164 * s), (172 * s, 164 * s), 18 * s, white)
    draw_thick_line(pixels, size, (151 * s, 76 * s), (180 * s, 76 * s), 12 * s, gold)
    draw_thick_line(pixels, size, (180 * s, 76 * s), (199 * s, 95 * s), 12 * s, gold)
    draw_thick_line(pixels, size, (199 * s, 95 * s), (199 * s, 124 * s), 12 * s, gold)
    for cy in (96, 120, 144, 168):
        draw_circle(pixels, size, 170 * s, cy * s, 6 * s, gold)
    return pixels


def write_ico(path: Path, images: Iterable[tuple[int, bytes]]) -> None:
    images = list(images)
    header = struct.pack("<HHH", 0, 1, len(images))
    directory = bytearray()
    offset = 6 + 16 * len(images)
    blobs = bytearray()
    for size, data in images:
        width = 0 if size >= 256 else size
        height = 0 if size >= 256 else size
        directory.extend(struct.pack("<BBBBHHII", width, height, 0, 0, 1, 32, len(data), offset))
        blobs.extend(data)
        offset += len(data)
    path.write_bytes(header + bytes(directory) + bytes(blobs))


def main() -> int:
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    images: list[tuple[int, bytes]] = []
    for size in (256, 128, 64, 48, 32, 16):
        tmp = ASSET_DIR / f".py-controller-{size}.png"
        png = write_png(tmp, size, render(size))
        images.append((size, png))
        if size == 256:
            PNG_PATH.write_bytes(png)
        tmp.unlink(missing_ok=True)
    write_ico(ICON_PATH, images)
    print(f"Wrote {ICON_PATH}")
    print(f"Wrote {PNG_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
