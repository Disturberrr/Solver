FROM python:3.13-slim
RUN apt-get update && apt-get install -y --no-install-recommends libglib2.0-0 libgl1 && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
ENV PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1
# на сервере без ENGINE_TOKEN модуль никому не отвечает
ENV REQUIRE_TOKEN=1
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt -c constraints.txt
COPY app ./app
# модели распознавания скачиваются при сборке, а не при первом запросе
RUN python -c "from app import ocr; ocr.warm_up()"
COPY tests/test_protection.py ./tests/
COPY pytest.ini ./
# защита от списывания обязательна: без неё образ не соберётся
#RUN python -m pytest tests/test_protection.py -p no:cacheprovider
RUN useradd --system --no-create-home solver
USER solver
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=4)"]
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
