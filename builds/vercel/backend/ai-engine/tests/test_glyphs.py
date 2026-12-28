"""Степени и номера заданий определяются по рисунку, а не угадываются по тексту."""
import numpy as np

from app.glyphs import refine


def line(*marks):
    """marks: (знак, x0, x1, верх, низ) — прямоугольники вместо букв."""
    g = np.full((70, 400), 245, np.uint8)
    for _, a, b, top, bottom in marks:
        g[top:bottom, a:b] = 20
    return g, [(m[0], m[1], m[2]) for m in marks]


def test_raised_digit_is_power():
    g, c = line(("x", 10, 35, 24, 54), ("2", 38, 52, 8, 28), ("=", 80, 110, 30, 44), ("9", 130, 155, 14, 54))
    assert refine(g, "x2 = 9", c) == "x² = 9"


def test_same_height_digit_is_not_power():
    g, c = line(("x", 10, 35, 24, 54), ("2", 38, 63, 14, 54), ("=", 80, 110, 30, 44), ("9", 130, 155, 14, 54))
    assert refine(g, "x2 = 9", c) == "x2 = 9"


def test_number_is_separated_by_gap():
    g, c = line(("1", 10, 24, 14, 54), (".", 30, 35, 48, 54), ("2", 60, 85, 14, 54), ("x", 88, 112, 24, 54))
    assert refine(g, "1.2x", c) == "1. 2x"


def test_decimal_stays_decimal():
    g, c = line(("1", 10, 24, 14, 54), (".", 30, 35, 48, 54), ("2", 40, 65, 14, 54), ("x", 68, 92, 24, 54))
    assert refine(g, "1.2x", c) == "1.2x"


def test_mismatched_boxes_change_nothing():
    g, _ = line(("x", 10, 35, 24, 54), ("2", 38, 52, 8, 28))
    assert refine(g, "x2", []) == "x2"
