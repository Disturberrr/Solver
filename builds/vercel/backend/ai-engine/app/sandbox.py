"""Вычисления в отдельных процессах: зависшую задачу можно остановить, не роняя сервис."""
from __future__ import annotations

import multiprocessing as mp
import queue
import threading

from .config import settings
from .errors import EngineError, NotDeterministic


def public(s) -> dict:
    return {
        "recognized_question": "", "question_latex": s.question_latex, "subject": s.subject, "topic": s.topic, "topic_title": s.topic_title,
        "short_answer": s.short_answer, "answer_latex": s.answer_latex, "steps": s.steps, "alternatives": s.alternatives,
        "warnings": s.warnings, "confidence": s.confidence, "verified": s.verified, "engine": "sympy",
    }


def _worker(conn):
    from .checking import check, hint
    from .interpret import solve_text
    from .numeric import compare
    solve_text("x^2-5x+6=0")  # прогрев SymPy
    conn.send(("ready", None))
    table = {"solve": lambda t: public(solve_text(t)), "hint": hint, "check": check, "compare": compare}
    while True:
        try:
            op, args = conn.recv()
        except (EOFError, KeyboardInterrupt):
            return
        try:
            conn.send(("ok", table[op](*args)))
        except EngineError as e:
            conn.send(("engine", (e.code, e.message, e.status)))
        except NotDeterministic as e:
            conn.send(("nd", str(e)))
        except Exception as e:  # неожиданная форма ввода SymPy — пусть попробует языковая модель
            conn.send(("nd", f"{type(e).__name__}: {e}"))


class Worker:
    def __init__(self):
        ctx = mp.get_context("spawn")
        self.conn, child = ctx.Pipe()
        self.proc = ctx.Process(target=_worker, args=(child,), daemon=True)
        self.proc.start()
        child.close()
        self.ready = False

    def call(self, op, args, timeout):
        if not self.ready:
            if not self.conn.poll(60):
                raise TimeoutError
            self.conn.recv()
            self.ready = True
        self.conn.send((op, args))
        if not self.conn.poll(timeout):
            raise TimeoutError
        return self.conn.recv()

    def kill(self):
        self.proc.kill()
        self.conn.close()


class Sandbox:
    def __init__(self, size: int):
        self.free: queue.Queue[Worker] = queue.Queue()
        for _ in range(size):
            self.free.put(Worker())

    def run(self, op: str, *args):
        try:
            w = self.free.get(timeout=20)
        except queue.Empty:
            raise EngineError("busy", "Сейчас много запросов. Попробуйте ещё раз через несколько секунд.", 503)
        try:
            kind, data = w.call(op, args, settings().solve_timeout)
        except (TimeoutError, EOFError, OSError):
            w.kill()
            w = Worker()
            raise NotDeterministic("превышено время вычисления") from None
        finally:
            self.free.put(w)
        if kind == "engine":
            raise EngineError(*data)
        if kind == "nd":
            raise NotDeterministic(data)
        return data

    def close(self):
        while not self.free.empty():
            self.free.get().kill()


_lock = threading.Lock()
_box: Sandbox | None = None


def sandbox() -> Sandbox:
    global _box
    with _lock:
        if _box is None:
            _box = Sandbox(settings().workers)
        return _box
