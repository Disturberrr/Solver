"""Безопасный разбор школьной математической записи (обычный текст, Unicode, LaTeX).

Используется собственный парсер рекурсивного спуска, а не sympy.parse_expr:
последний исполняет ввод через eval, что недопустимо для пользовательских данных.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

import sympy as sp

from .errors import EngineError, ParseError

MAX_LEN = 600
MAX_DEPTH = 40

FUNCS = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "tg": sp.tan, "ctg": sp.cot, "cot": sp.cot,
    "arcsin": sp.asin, "arccos": sp.acos, "arctan": sp.atan, "arctg": sp.atan, "arcctg": sp.acot,
    "ln": sp.log, "exp": sp.exp, "lg": None, "log": None, "sqrt": None, "abs": None,
}
FUNC_LATEX = {
    "sin": r"\sin", "cos": r"\cos", "tan": r"\operatorname{tg}", "tg": r"\operatorname{tg}",
    "ctg": r"\operatorname{ctg}", "cot": r"\operatorname{ctg}", "arcsin": r"\arcsin",
    "arccos": r"\arccos", "arctan": r"\operatorname{arctg}", "arctg": r"\operatorname{arctg}",
    "arcctg": r"\operatorname{arcctg}", "ln": r"\ln", "exp": r"\exp", "lg": r"\lg", "log": r"\log",
}
GREEK = {
    "alpha": "α", "beta": "β", "gamma": "γ", "phi": "φ", "varphi": "φ", "theta": "θ",
    "omega": "ω", "lambda": "λ", "mu": "μ", "rho": "ρ", "tau": "τ",
}
GREEK_LATEX = {v: "\\" + k for k, v in GREEK.items() if k != "varphi"}

# Кириллические буквы, неотличимые на глаз от латинских (частая замена при OCR).
HOMOGLYPHS = str.maketrans("хуаосеркнвмтХУАОСЕРКНВМТ", "xyaocepkhbmtXYAOCEPKHBMT")
SUPERS = {c: d for c, d in zip("⁰¹²³⁴⁵⁶⁷⁸⁹⁻⁺ⁿˣ", "0123456789-+nx")}
SUBS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
CHARS = {
    "−": "-", "–": "-", "—": "-", "·": "*", "⋅": "*", "∙": "*", "×": "*", "•": "*", "÷": "/",
    ":": "/", "≤": "<=", "⩽": "<=", "≥": ">=", "⩾": ">=", "≠": "!=", "[": "(", "]": ")",
    "π": " pi ", "∞": " oo ", "’": "'", "′": "'", "→": "->", "½": "(1/2)", "¼": "(1/4)", "¾": "(3/4)",
}


def normalize(text: str) -> str:
    s = text.strip()
    if len(s) > MAX_LEN:
        raise ParseError("слишком длинная запись")
    s = s.replace("$", " ").translate(HOMOGLYPHS)
    s = re.sub(r"\\(left|right|displaystyle|limits|,|;|!|quad|qquad)(?![a-zA-Z])", " ", s)
    s = s.replace(r"\{", "(").replace(r"\}", ")")
    s = re.sub(r"\\(leqslant|leq|le)(?![a-zA-Z])", "<=", s)
    s = re.sub(r"\\(geqslant|geq|ge)(?![a-zA-Z])", ">=", s)
    s = re.sub(r"\\(cdot|times)(?![a-zA-Z])", "*", s)
    s = re.sub(r"\\div(?![a-zA-Z])", "/", s)
    s = re.sub(r"\\(to|rightarrow)(?![a-zA-Z])", "->", s)
    s = re.sub(r"\\infty(?![a-zA-Z])", " oo ", s)
    s = re.sub(r"\\int(?![a-zA-Z])", "∫", s)
    s = re.sub(r"\^\s*(\{\s*\\circ\s*\}|\\circ)", "°", s)
    s = re.sub(r"\\operatorname\s*\{(\w+)\}", r"\\\1 ", s)
    s = re.sub(r"\\(dfrac|tfrac)", r"\\frac", s)
    s = s.replace(r"\%", "%")
    # надстрочные символы → ^(...)
    s = re.sub("[" + "".join(SUPERS) + "]+", lambda m: "^(" + "".join(SUPERS[c] for c in m[0]) + ")", s)
    s = re.sub("[₀-₉]+", lambda m: "_" + m[0].translate(SUBS), s)
    for a, b in CHARS.items():
        s = s.replace(a, b)
    s = re.sub(r"(?<=\d),(?=\d)", ".", s)  # десятичная запятая
    s = s.replace("**", "^")
    return _balance(re.sub(r"\s+", " ", s).strip(" .,;"))


def _balance(s: str) -> str:
    """OCR иногда добавляет одинокую скобку на краю кадра — убираем её."""
    if s.endswith(")") and s.count(")") == s.count("(") + 1:
        s = s[:-1]
    if s.startswith("(") and s.count("(") == s.count(")") + 1:
        s = s[1:]
    return s.strip()


@dataclass
class Node:
    kind: str  # num var const add sub mul div pow neg func abs mixed
    args: list["Node"] = field(default_factory=list)
    value: object = None
    implicit: bool = False


TOKEN = re.compile(
    r"\s*(?:(?P<num>\d+(?:\.\d+)?)|(?P<cmd>\\[a-zA-Z]+)|(?P<name>[A-Za-z]+)|(?P<greek>[α-ωΑ-Ω])"
    r"|(?P<op><=|>=|!=|->|[-+*/^()=<>|{}!%°√_;']))"
)


def tokenize(s: str) -> list[tuple[str, str, bool]]:
    out, i = [], 0
    while i < len(s):
        if s[i:].strip() == "":
            break
        m = TOKEN.match(s, i)
        if not m:
            raise ParseError(f"неизвестный символ «{s[i:].strip()[0]}»")
        space = s[i].isspace()
        kind = m.lastgroup
        text = m[kind]
        if kind == "cmd":
            kind, text = "name", text[1:]
            if text in GREEK:
                kind, text = "greek", GREEK[text]
            elif text not in FUNCS and text not in ("pi", "frac"):
                raise ParseError(f"неизвестная команда \\{text}")
            out.append((kind, text, space))
        elif kind == "name":
            out.extend(_split_name(text, space))
        else:
            out.append((kind, text, space))
        i = m.end()
    return out


_NAMES = sorted([*FUNCS, "pi", "oo"], key=len, reverse=True)


def _split_name(text: str, space: bool):
    """«xsinx» → x, sin, x; незнакомые буквы считаются отдельными переменными."""
    out, i = [], 0
    while i < len(text):
        for name in _NAMES:
            if text.startswith(name, i) or (i == 0 and text.lower().startswith(name) and len(text) > 1 and name != "oo"):
                out.append(("name", name, space and i == 0))
                i += len(name)
                break
        else:
            out.append(("name", text[i], space and i == 0))
            i += 1
    return out


class Parser:
    def __init__(self, text: str):
        self.toks = tokenize(text)
        self.i = 0
        self.depth = 0
        self.bars = 0
        self.warnings: list[str] = []
        letters = re.findall(r"([a-zA-Z])_?1(?!\d)", text)
        self.indexed = {c for c in letters if re.search(c + r"_?2(?!\d)", text)}

    def peek(self, k=0):
        return self.toks[self.i + k][:2] if self.i + k < len(self.toks) else ("end", "")

    def eat(self, text=None):
        t = self.peek()
        if text is not None and t[1] != text:
            raise ParseError(f"ожидалось «{text}»")
        self.i += 1
        return t

    def parse(self) -> Node:
        node = self.sum()
        if self.peek()[0] != "end":
            raise ParseError(f"лишний символ «{self.peek()[1]}»")
        return node

    def sum(self) -> Node:
        self.depth += 1
        if self.depth > MAX_DEPTH:
            raise ParseError("слишком сложная вложенность")
        node = self.product()
        while self.peek()[1] in ("+", "-"):
            op = self.eat()[1]
            node = Node("add" if op == "+" else "sub", [node, self.product()])
        self.depth -= 1
        return node

    def product(self) -> Node:
        node = self.unary()
        while True:
            t = self.peek()
            if t[1] in ("*", "/"):
                self.eat()
                node = Node("mul" if t[1] == "*" else "div", [node, self.unary()])
            elif self._starts_atom():
                node = Node("mul", [node, self.power()], implicit=True)
            else:
                return node

    def _starts_atom(self) -> bool:
        kind, text = self.peek()
        if kind in ("num", "name", "greek"):
            return True
        return text in ("(", "{", "√") or (text == "|" and self.bars == 0)

    def unary(self) -> Node:
        if self.peek()[1] == "-":
            self.eat()
            return Node("neg", [self.unary()])
        if self.peek()[1] == "+":
            self.eat()
            return self.unary()
        return self.power()

    def power(self) -> Node:
        node = self.postfix(self.atom())
        if self.peek()[1] == "^":
            self.eat()
            node = Node("pow", [node, self.exponent()])
            node = self.postfix(node)
        return node

    def exponent(self) -> Node:
        if self.peek()[1] == "-":
            self.eat()
            return Node("neg", [self.exponent()])
        return self.power()

    def postfix(self, node: Node) -> Node:
        while self.peek()[1] in ("!", "%", "°"):
            op = self.eat()[1]
            if op == "!":
                node = Node("func", [node], "factorial")
            elif op == "%":
                node = Node("func", [node], "percent")
            else:
                node = Node("func", [node], "deg")
        return node

    def group(self) -> Node:
        close = {"(": ")", "{": "}"}[self.eat()[1]]
        bars, self.bars = self.bars, 0
        node = self.sum()
        self.bars = bars
        self.eat(close)
        return node

    def atom(self) -> Node:
        kind, text = self.peek()
        if kind == "num":
            self.eat()
            # смешанное число: «2 1/3»
            if (
                "." not in text and self.peek()[0] == "num" and self.toks[self.i][2]
                and self.peek(1)[1] == "/" and self.peek(2)[0] == "num"
            ):
                a = self.eat()[1]; self.eat("/"); b = self.eat()[1]
                if int(b) == 0:
                    raise EngineError("division_by_zero", "В задании есть деление на ноль.")
                return Node("mixed", value=(int(text), int(a), int(b)))
            return Node("num", value=text)
        if text in ("(", "{"):
            return self.group()
        if text == "|":
            self.eat()
            self.bars += 1
            node = self.sum()
            self.bars -= 1
            self.eat("|")
            return Node("abs", [node])
        if text == "√":
            self.eat()
            return Node("func", [self.power()], "sqrt")
        if kind == "greek":
            self.eat()
            return Node("var", value=text)
        if kind == "name":
            self.eat()
            if text == "frac":
                return Node("div", [self.group(), self.group()])
            if text == "pi":
                return Node("const", value="pi")
            if text == "oo":
                return Node("const", value="oo")
            if text in FUNCS:
                return self.func(text)
            if text == "e":
                return Node("const", value="e")
            return self.variable(text)
        raise ParseError("выражение записано не полностью" if kind == "end" else f"неожиданный символ «{text}»")

    def variable(self, name: str) -> Node:
        if self.peek()[1] == "_":
            self.eat()
            if self.peek()[1] == "{":
                self.eat(); idx = self.eat()[1]; self.eat("}")
            else:
                idx = self.eat()[1]
            return Node("var", value=f"{name}_{idx}")
        if self.peek()[0] == "num" and not self.toks[self.i][2] and "." not in self.peek()[1]:
            digit = self.eat()[1]
            if name in self.indexed:
                return Node("var", value=f"{name}_{digit}")
            self.warnings.append(f"Запись «{name}{digit}» прочитана как степень: ${name}^{{{digit}}}$.")
            return Node("pow", [Node("var", value=name), Node("num", value=digit)])
        return Node("var", value=name)

    def func(self, name: str) -> Node:
        base = power = None
        if name == "sqrt" and self.peek()[1] == "(" and self._bracket_index():
            self.eat("("); base = self.sum(); self.eat(")")
            return Node("func", [self.group(), base], "root")
        if name == "log":
            if self.peek()[1] == "_":
                self.eat()
                base = self.group() if self.peek()[1] in ("{", "(") else self.atom()
            elif self.peek()[0] == "num" and not self.toks[self.i][2] and self.peek(1)[1] == "(":
                base = self.atom()
        if self.peek()[1] == "^":
            self.eat()
            power = self.exponent()
        if self.peek()[1] in ("(", "{"):
            arg = self.group()
        else:
            arg = self.bare_argument()
        node = Node("abs", [arg]) if name == "abs" else Node("func", [arg] + ([base] if base else []), name)
        return Node("pow", [node, power]) if power else node

    def _bracket_index(self) -> bool:
        """\\sqrt[3]{x}: после нормализации «[3]» стало «(3)», за ним идёт «{»."""
        depth = 0
        for k in range(self.i, len(self.toks)):
            t = self.toks[k][1]
            depth += (t == "(") - (t == ")")
            if depth == 0:
                return k + 1 < len(self.toks) and self.toks[k + 1][1] == "{"
        return False

    def bare_argument(self) -> Node:
        """sin 2x, ln x, cos -x: аргумент — произведение чисел и переменных без функций."""
        if self.peek()[1] == "-":
            self.eat()
            return Node("neg", [self.bare_argument()])
        node = self.power()
        while (
            self.peek()[0] in ("num", "greek")
            or (self.peek()[0] == "name" and self.peek()[1] not in FUNCS and self.peek()[1] != "frac")
            or (self.peek()[1] == "/" and self.peek(1)[0] == "num" and node.kind != "num")
        ):
            if self.peek()[1] == "/":
                self.eat()
                node = Node("div", [node, self.power()])
            else:
                node = Node("mul", [node, self.power()], implicit=True)
        return node


class LogB(sp.Function):
    """Логарифм по основанию b: SymPy сам переводит всё в ln, а в школе основание важно."""
    nargs = 2
    is_real = True

    def _eval_evalf(self, prec):
        return (sp.log(self.args[0]) / sp.log(self.args[1]))._eval_evalf(prec)

    def _latex(self, printer, exp=None):
        u, b = self.args
        head = r"\ln" if b == sp.E else r"\lg" if b == 10 else rf"\log_{{{printer._print(b)}}}"
        out = rf"{head}{{\left({printer._print(u)} \right)}}"
        return rf"\left({out}\right)^{{{exp}}}" if exp else out

    def _sympystr(self, printer):
        u, b = self.args
        head = "ln" if b == sp.E else "lg" if b == 10 else "log" + str(b).translate(str.maketrans("0123456789", "₀₁₂₃₄₅₆₇₈₉"))
        return f"{head}({printer._print(u)})"


# ---------- AST → SymPy ----------

def sym(name: str) -> sp.Symbol:
    return sp.Symbol(name, real=True)


def to_sympy(n: Node):
    k = n.kind
    if k == "num":
        return sp.Rational(n.value) if "." in n.value else sp.Integer(n.value)
    if k == "mixed":
        w, a, b = n.value
        return w + sp.Rational(a, b)
    if k == "val":
        return n.value
    if k == "var":
        return sym(n.value)
    if k == "const":
        return {"pi": sp.pi, "e": sp.E, "oo": sp.oo}[n.value]
    a = [to_sympy(x) for x in n.args]
    if k == "add":
        return a[0] + a[1]
    if k == "sub":
        return a[0] - a[1]
    if k == "mul":
        return a[0] * a[1]
    if k == "div":
        if a[1].is_zero or (not a[1].free_symbols and sp.simplify(a[1]) == 0):
            raise EngineError("division_by_zero", "В задании есть деление на ноль — такое выражение не имеет значения.")
        return a[0] / a[1]
    if k == "neg":
        return -a[0]
    if k == "abs":
        return sp.Abs(a[0])
    if k == "pow":
        return _pow(a[0], a[1])
    name = n.value
    if name == "sqrt":
        return _root(a[0], sp.Integer(2))
    if name == "root":
        return _root(a[0], a[1])
    if name == "lg":
        return sp.log(a[0], 10)
    if name == "log":
        return sp.log(a[0], a[1] if len(a) > 1 else 10)
    if name == "percent":
        return a[0] / 100
    if name == "deg":
        return a[0] * sp.pi / 180
    if name == "factorial":
        if a[0].is_number and not (a[0].is_Integer and 0 <= a[0] <= 200):
            raise EngineError("too_complex", "Факториал считаем для целых чисел от 0 до 200.")
        return sp.factorial(a[0])
    return FUNCS[name](a[0])


def _pow(b, e):
    if b.is_number and e.is_number:
        if b.is_zero and e.is_negative:
            raise EngineError("division_by_zero", "Ноль нельзя возводить в отрицательную степень.")
        size = abs(float(e)) * max(1.0, abs(float(sp.log(abs(b) + 2, 10)))) if e.is_real and abs(b) < 10**400 else 1e9
        if size > 1500:
            raise EngineError("too_complex", "Получается слишком большое число — проверьте степень в задании.")
    return b ** e


def _root(x, n):
    if x.is_number and x.is_negative and n.is_Integer:
        if n % 2 == 0:
            raise EngineError("no_real_value", "Под корнем чётной степени отрицательное число — действительного значения нет.")
        return -((-x) ** (1 / n))
    return x ** (1 / n)


def substitute(n: Node, values: dict) -> Node:
    """Подставляет числа вместо переменных, сохраняя вид записи: 2·(3)² вместо 18."""
    if n.kind == "var" and n.value in values:
        return Node("val", value=values[n.value])
    return Node(n.kind, [substitute(a, values) for a in n.args], n.value, False)


# ---------- AST → LaTeX (сохраняет исходный вид записи) ----------

PREC = {"add": 1, "sub": 1, "neg": 1, "mul": 2, "div": 4, "pow": 3, "mixed": 3}


def to_latex(n: Node) -> str:
    k = n.kind

    def wrap(x: Node, p: int) -> str:
        s = to_latex(x)
        prec = PREC.get(x.kind, 5)
        if x.kind == "val":
            prec = 1 if s.startswith("-") or getattr(x.value, "is_Add", False) else 4 if s.startswith(r"\frac") else 5
        return rf"\left({s}\right)" if prec < p else s

    if k == "num":
        return n.value.replace(".", "{,}")
    if k == "val":  # уже вычисленное значение (см. solvers/arithmetic.py)
        return tex(n.value)
    if k == "mixed":
        return rf"{n.value[0]}\frac{{{n.value[1]}}}{{{n.value[2]}}}"
    if k == "var":
        return var_latex(n.value)
    if k == "const":
        return {"pi": r"\pi", "e": "e", "oo": r"\infty"}[n.value]
    if k == "add":
        return f"{to_latex(n.args[0])} + {wrap(n.args[1], 2)}"
    if k == "sub":
        return f"{to_latex(n.args[0])} - {wrap(n.args[1], 2)}"
    if k == "neg":
        return f"-{wrap(n.args[0], 2)}"
    if k == "mul":
        a, b = wrap(n.args[0], 2), wrap(n.args[1], 2)
        tight = n.implicit and n.args[1].kind not in ("num", "mixed") and not (b[0].isdigit())
        return f"{a}{' ' if tight else r' \cdot '}{b}"
    if k == "div":
        return rf"\frac{{{to_latex(n.args[0])}}}{{{to_latex(n.args[1])}}}"
    if k == "abs":
        return rf"\left|{to_latex(n.args[0])}\right|"
    if k == "pow":
        base = n.args[0]
        if base.kind == "func" and base.value in ("sin", "cos", "tg", "tan", "ctg", "cot"):
            return rf"{FUNC_LATEX[base.value]}^{{{to_latex(n.args[1])}}}\left({to_latex(base.args[0])}\right)"
        b = to_latex(base)
        if base.kind not in ("num", "var", "const", "abs") and not (base.kind == "val" and re.fullmatch(r"\w+", b)):
            b = rf"\left({b}\right)"
        return f"{b}^{{{to_latex(n.args[1])}}}"
    a = to_latex(n.args[0])
    if n.value == "sqrt":
        return rf"\sqrt{{{a}}}"
    if n.value == "root":
        return rf"\sqrt[{to_latex(n.args[1])}]{{{a}}}"
    if n.value in ("factorial", "percent", "deg"):
        return wrap(n.args[0], 4) + {"factorial": "!", "percent": r"\%", "deg": r"^{\circ}"}[n.value]
    if n.value == "log":
        base = to_latex(n.args[1]) if len(n.args) > 1 else "10"
        return rf"\log_{{{base}}}\left({a}\right)"
    return rf"{FUNC_LATEX[n.value]}\left({a}\right)"


def var_latex(name: str) -> str:
    base, _, idx = name.partition("_")
    base = GREEK_LATEX.get(base, base)
    return f"{base}_{{{idx}}}" if idx else base


@dataclass
class Parsed:
    node: Node
    expr: object
    latex: str
    warnings: list[str]


def parse(text: str, normalized: bool = False) -> Parsed:
    p = Parser(text if normalized else normalize(text))
    node = p.parse()
    return Parsed(node, to_sympy(node), to_latex(node), p.warnings)


# ---------- Вывод ----------

def tex(e) -> str:
    s = sp.latex(e, ln_notation=True, decimal_separator="comma") if isinstance(e, (sp.Basic, sp.MatrixBase)) else str(e)
    s = s.replace(r"\tan", r"\operatorname{tg}").replace(r"\cot", r"\operatorname{ctg}")
    s = s.replace(r"\operatorname{asin}", r"\arcsin").replace(r"\operatorname{acos}", r"\arccos")
    s = s.replace(r"\operatorname{atan}", r"\operatorname{arctg}").replace(r"\operatorname{acot}", r"\operatorname{arcctg}")
    for u, l in GREEK_LATEX.items():
        s = s.replace(u, l + " ")
    return s


def plain(e) -> str:
    s = str(e)
    s = re.sub(r"\bAbs\(([^()]*)\)", r"|\1|", s)
    s = re.sub(r"\bsqrt\((\w+)\)", r"√\1", s).replace("sqrt", "√")
    s = re.sub(r"\blog\(", "ln(", s)
    s = re.sub(r"\btan\(", "tg(", s)
    s = re.sub(r"\bcot\(", "ctg(", s)
    s = re.sub(r"\ba(sin|cos)\(", r"arc\1(", s)
    s = re.sub(r"\batan\(", "arctg(", s)
    s = re.sub(r"\bpi\b", "π", s)
    s = re.sub(r"\boo\b", "∞", s)
    s = re.sub(r"\bE\b", "e", s)
    s = re.sub(r"\bexp\(([^()]*)\)", r"e^(\1)", s)
    s = s.replace("**", "^")
    s = re.sub(r"(?<=\d)\*(?=[a-zA-Zα-ω√(])", "", s)
    return s.replace("*", "·").replace("-", "−")


def decimal(e, digits=4) -> str | None:
    """Приближённое десятичное значение для дробей и корней."""
    e = sp.sympify(e)
    if e.is_Integer or e.free_symbols or not e.is_real:
        return None
    v = float(e)
    if v != 0 and (abs(v) >= 1e9 or abs(v) < 1e-4):
        return None
    return f"{v:.{digits}f}".rstrip("0").rstrip(".").replace(".", ",")


def is_exact_decimal(e) -> bool:
    e = sp.sympify(e)
    if not e.is_Rational:
        return False
    q = int(e.q)
    for p in (2, 5):
        while q % p == 0:
            q //= p
    return q == 1 and abs(e.q) <= 10000
