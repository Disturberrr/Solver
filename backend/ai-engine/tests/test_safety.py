import pytest
from app import safety


@pytest.mark.parametrize("text", [
    "Введите пароль",
    "Введите номер карты",
    "Введите код из СМС",
    "1234 5678 9012 3456",
    "Private key",
    "Seed phrase",
])
def test_sensitive_data(text):
    assert safety.is_sensitive(text) is True


@pytest.mark.parametrize("text", [
    "Решите уравнение x + 5 = 10",
    "Домашнее задание",
    "Тренировочный тест",
    "Практическая работа",
])
def test_normal_tasks(text):
    assert safety.is_assessed(text) is False


@pytest.mark.parametrize("text", [
    "Контрольная работа №3",
    "Осталось времени 12:30",
    "Прокторинг включён",
    "Respondus LockDown Browser",
    "Завершить попытку",
])
def test_assessed_tasks(text):
    assert safety.is_assessed(text) is True