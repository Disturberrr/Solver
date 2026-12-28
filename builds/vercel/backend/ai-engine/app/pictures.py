"""Поиск рисунка (карикатура, схема, график) на снимке экрана: наружу уходит только он, а не весь экран."""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image

from .ocr import Line

CELL = 20
MAX_SIDE = 1100


def find_picture(im: Image.Image, lines: list[Line]) -> Image.Image | None:
    gray = np.asarray(im.convert("L")).astype(np.int16)
    h, w = gray.shape
    edges = np.zeros((h, w), bool)
    edges[:, 1:] |= np.abs(np.diff(gray, axis=1)) > 20
    edges[1:] |= np.abs(np.diff(gray, axis=0)) > 20
    for l in lines:
        pad = max(4, (l.box[3] - l.box[1]) // 4)
        edges[max(l.box[1] - pad, 0):l.box[3] + pad, max(l.box[0] - pad, 0):l.box[2] + pad] = False
    edges[:h // 30] = False  # строка состояния
    rows, cols = h // CELL, w // CELL
    busy = (edges[:rows * CELL, :cols * CELL].reshape(rows, CELL, cols, CELL).sum(axis=(1, 3)) >= 4).astype(np.uint8)
    joined = cv2.dilate(busy, np.ones((3, 3), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    boxes = []
    for i in range(1, count):
        x, y, bw, bh, _ = stats[i]
        inner = busy[y + 3:y + bh - 3, x + 3:x + bw - 3]  # у рамок, карточек и кнопок без текста внутри пусто
        if bw >= cols * 0.2 and bh >= rows * 0.09 and inner.size and inner.mean() >= 0.06:
            boxes.append((x, y, x + bw, y + bh))
    if not boxes:
        return None
    x0, y0 = min(b[0] for b in boxes) * CELL, min(b[1] for b in boxes) * CELL
    x1, y1 = max(b[2] for b in boxes) * CELL, max(b[3] for b in boxes) * CELL
    part = im.crop((x0, y0, min(x1, w), min(y1, h)))
    part.thumbnail((MAX_SIDE, MAX_SIDE))
    return part


def signature(im: Image.Image) -> bytes:
    """Грубый отпечаток: один и тот же рисунок в соседних кадрах не отправляется дважды."""
    return bytes(int(v) // 32 for v in np.asarray(im.convert("L").resize((12, 12))).ravel())
