"""Ошибки движка: код для клиента и понятное человеку сообщение."""


class EngineError(Exception):
    def __init__(self, code: str, message: str, status: int = 422):
        super().__init__(message)
        self.code, self.message, self.status = code, message, status

    def __reduce__(self):  # ошибка пересекает границу процесса-песочницы
        return (EngineError, (self.code, self.message, self.status))


class NotDeterministic(Exception):
    """Символьный решатель не берётся за задачу — её нужно передать языковой модели."""


class ParseError(NotDeterministic):
    """Текст не является математическим выражением."""
