import pytest

from app.checking import check, hint
from app.errors import EngineError, NotDeterministic
from app.interpret import solve_text

CASES = [
    ("2x+3=5", "x = 1"), ("2х+3=8", "x = 5/2"), ("3) Решите уравнение 3(х-2)=9", "x = 5"), ("2. 2x+3=5", "x = 1"),
    ("x²-5x+6=0", "x₁ = 2; x₂ = 3"), ("x2-5x+6=0", "x₁ = 2; x₂ = 3"), ("x^2+1=0", "Нет действительных решений"),
    ("√(x+7)=x+1", "x = 2"), ("|x-1|=2x", "x = 1/3"), ("log_2(x)=3", "x = 8"), ("2^x=8", "x = 3"), ("ln x + ln(x-1)=ln 2", "x = 2"),
    ("cos(2x)=0", "x = π/4 + π·n/2, n ∈ ℤ"), ("1/(x-1)=1/(x-1)+x", "x = 0"), ("1/(x-1)=1/(x-1)+x-1", "Нет действительных решений"), ("ln(x)-ln(x)=x+1", "Нет действительных решений"), ("x/(x-1)=1/(x-1)", "Нет действительных решений"),
    ("x+y=5; x-y=1", "x = 3; y = 2"), (r"\begin{cases} x+y=3 \\ 2x-y=0 \end{cases}", "x = 1; y = 2"), ("x+y=1; x+y=2", "Система не имеет решений"),
    ("x+y+z=6; x-y+z=2; 2x+y-z=1", "x = 1; y = 2; z = 3"),
    ("-2x>6", "x < −3"), ("1<2x+3<7", "x ∈ (−1; 2)"), ("x²-5x+6≤0", "x ∈ [2; 3]"), ("(x-1)/(x+2)>0", "x ∈ (−∞; −2) ∪ (1; +∞)"),
    ("2+2*2=", "6"), ("(1/2+1/3)*6-2^2", "1"), ("0,1+0,2", "0,3"), ("2 1/3 - 5/6", "3/2"), ("√8+√2", "3√2"),
    ("∫x^2 dx", "x^3/3 + C"), ("∫(2x+1)^3 dx", "(2x + 1)^4/8 + C"), ("∫_0^1 x^2 dx", "1/3"), ("∫1/x dx", "ln(|x|) + C"),
    ("(sin(x^2))'", "2x·cos(x^2)"), ("lim x->0 sin(x)/x", "1"),
    ("KMnO4+HCl=KCl+MnCl2+Cl2+H2O", "2KMnO₄ + 16HCl → 2KCl + 2MnCl₂ + 5Cl₂ + 8H₂O"), ("Молярная масса H2SO4", "98 г/моль"),
    ("m = 2 кг, v = 36 км/ч, Ek = ?", "Eₖ = 100 Дж"), ("U=220 В, R=44 Ом, найти I", "I = 5 А"),
    ("Прямоугольный треугольник с катетами 3 и 4. Найдите гипотенузу", "c = 5"), ("Найдите площадь круга радиусом 5 см", "S = 25π см²"),
    ("Найдите значение выражения x^2+1 при x=3", "10"), ("Разложите на множители x^2-9", "(x − 3)·(x + 3)"),
]


@pytest.mark.parametrize("text,answer", CASES)
def test_answer(text, answer):
    s = solve_text(text)
    assert s.short_answer == answer
    assert s.verified and s.steps and s.answer_latex and s.question_latex
    assert not any("Matrix(" in q["formula"] for q in s.steps)


@pytest.mark.parametrize("text", ["Поезд прошёл 120 км за 2 ч. Найдите скорость", "привет", "Столица Франции?", "__import__('os').system('x')"])
def test_not_math_goes_to_ai(text):
    with pytest.raises(NotDeterministic):
        solve_text(text)


@pytest.mark.parametrize("text,code", [("1/0", "division_by_zero"), ("9^9^9", "too_complex"), ("√(-4)", "no_real_value"), ("H2+O2=NaCl", "unbalanceable")])
def test_clear_errors(text, code):
    with pytest.raises(EngineError) as e:
        solve_text(text)
    assert e.value.code == code


@pytest.mark.parametrize("text,ans,ok", [
    ("x²-5x+6=0", "2 и 3", True), ("x²-5x+6=0", "x=3; x=2", True), ("x²-5x+6=0", "2", False), ("x²-5x+6=0", "2; 4", False),
    ("2x+3=8", "2,5", True), ("x^2+1=0", "нет решений", True), ("x^2=4", "±2", True), ("2x-3<5", "x<4", True), ("2x-3<5", "x≤4", False),
    ("x²-5x+6≤0", "[2;3]", True), ("x+y=5; x-y=1", "x=3; y=2", True), ("x+y=5; x-y=1", "(2; 3)", False), ("∫x^2 dx", "x^3/3+C", True),
    ("H2 + O2 = H2O", "2H2+O2=2H2O", True), ("H2 + O2 = H2O", "H2+O2=H2O", False), ("m = 2 кг, v = 36 км/ч, Ek = ?", "100 Дж", True),
])
def test_check(text, ans, ok):
    r = check(text, ans)
    assert r["correct"] is ok
    assert ok or r["feedback"]


@pytest.mark.parametrize("text", [c[0] for c in CASES])
def test_hint_exists(text):
    h = hint(text)
    assert h["idea"] and h["question"]
