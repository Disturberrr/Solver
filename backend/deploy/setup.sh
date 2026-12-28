#!/usr/bin/env bash
# Создаёт deploy/.env и запускает сервер. Повторный запуск не меняет секреты, а только обновляет сервер.
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -f .env ]; then
  read -rp "Домен (например solver.example.com): " domain
  [[ "$domain" =~ ^[A-Za-z0-9.-]+\.[A-Za-z]{2,}$ ]] || { echo "Это не похоже на домен."; exit 1; }
  read -rsp "Ключ DeepSeek (при вводе не виден): " key; echo
  [[ "$key" =~ ^[A-Za-z0-9_-]+$ ]] || { echo "Ключ пустой или содержит лишние символы."; exit 1; }
  umask 077
  cat > .env <<EOF
DOMAIN=$domain
DEEPSEEK_API_KEY=$key
POSTGRES_PASSWORD=$(openssl rand -hex 24)
ENGINE_TOKEN=$(openssl rand -hex 32)
# Решений в сутки на одного пользователя
DAILY_LIMIT=600
# Запросов к ИИ в сутки на всех вместе
DAILY_LIMIT_TOTAL=3000
EOF
  echo "Настройки сохранены в deploy/.env"
fi
[ "${1:-}" = "--only-env" ] && exit 0
docker compose up -d --build --wait
domain=$(grep '^DOMAIN=' .env | cut -d= -f2)
for _ in $(seq 1 20); do
  if curl -fsS "https://$domain/v1/health"; then echo; echo "Готово: https://$domain"; exit 0; fi
  sleep 3
done
echo "Сервер запущен, но https://$domain не отвечает. Проверьте, что домен указывает на этот сервер и открыты порты 80 и 443."
exit 1
