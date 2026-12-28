import sympy as sp

from .mathparse import parse


def compare(expression: str, expected: str) -> bool:
    """Сверяет вычисление языковой модели с точным значением SymPy."""
    a, b = parse(expression).expr, parse(expected).expr
    if a.free_symbols or b.free_symbols:
        return sp.simplify(a - b) == 0
    va, vb = complex(sp.N(a)), complex(sp.N(b))
    return abs(va - vb) <= 5e-3 * max(1.0, abs(va))
