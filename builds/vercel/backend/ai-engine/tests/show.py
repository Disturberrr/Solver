"""Отладочный вывод решения: python -m tests.show "2x+3=5" ..."""
import sys, time
def show(s, full=True):
    print('  =>', s.short_answer, '|', s.alternatives, '|', 'ok' if s.verified else 'NOT VERIFIED', s.topic, s.warnings or '')
    if full:
        for q in s.steps: print('     -', q['title'], ':', q['formula'])
if __name__ == '__main__':
    from app.interpret import solve_text
    for t in sys.argv[1:]:
        t0 = time.time(); print(t)
        try: show(solve_text(t))
        except Exception as e: print('  ERR', type(e).__name__, e)
        if time.time() - t0 > 2: print('  SLOW', round(time.time() - t0, 1))
