"""Правила режима демонстрации экрана: приватность и академическая честность."""
import re

SENSITIVE = re.compile(
    r"парол|password|passwd|пин-?код|\bpin\b|\bcvv\b|\bcvc\b|номер карты|card number|одноразов\w+ код|код из смс|verification code|2fa|"
    r"личные сообщения|direct messages|\bинбокс\b|\binbox\b|входящие|паспорт\w*\s+(?:сери|данн|№)|\bснилс\b|private key|seed phrase", re.I)
CARD = re.compile(r"\b(?:\d{4}[ -]){3}\d{4}\b")
ASSESSED = re.compile(
    r"proctor|прокторинг|lockdown browser|respondus|examus|honorlock|экзамен\w*\s+(?:ид[её]т|начал)|итоговая (?:контрольная|аттестац)|контрольная работа|"
    r"оста(?:лось|вшееся) врем|time (?:left|remaining)|завершить (?:тест|попытку|экзамен)|submit (?:exam|test|quiz)|finish attempt|"
    r"\b(?:егэ|огэ|цт|ент)\b.{0,20}(?:онлайн|экзамен)|final exam|midterm", re.I)
TRAINING = re.compile(r"тренир|пробн|практик|демо|practice|training|sample|разбор", re.I)


def is_sensitive(text: str) -> bool:
    return bool(SENSITIVE.search(text) or CARD.search(text))


def is_assessed(text: str) -> bool:
    """Признаки активной оцениваемой работы. Слова «пробный»/«тренировочный» не снимают запрет при прокторинге."""
    if re.search(r"proctor|прокторинг|lockdown browser|respondus|examus|honorlock", text, re.I):
        return True
    return bool(ASSESSED.search(text)) and not TRAINING.search(text)
