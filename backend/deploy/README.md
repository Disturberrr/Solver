# Сервер на Vercel

Проект `solver-backend`, адрес `https://solver-backend-red.vercel.app`. Код берётся из GitHub, настройки и ключи хранятся в Vercel, база — в Neon. Части сервера описаны в `vercel.json` в корне репозитория.

Опубликовать изменения: закоммитить их в ветку `main`. Сборка начнётся сама и займёт около минуты. Автор коммита должен иметь доступ к команде в Vercel, иначе Vercel заблокирует публикацию.

Проверить, что сервер работает (все значения должны быть `true`):

```powershell
curl.exe https://solver-backend-red.vercel.app/v1/health
```

Если защита от списывания отключена, сборка не пройдёт. Лимиты `DAILY_LIMIT` и `DAILY_LIMIT_TOTAL` меняются в Settings → Environment Variables, затем нужна новая публикация (Redeploy).

# Запуск на VPS

Нужно: Ubuntu 24.04, 2 ядра, 4 ГБ памяти, 20 ГБ диска, домен или поддомен.

Ниже замените `IP` на адрес сервера, а `solver.example.com` на свой домен.

## 1. Домен

В панели домена добавьте запись типа `A` с адресом сервера. Проверка на компьютере (должен показаться `IP`):

```powershell
nslookup solver.example.com
```

## 2. Архив (на компьютере, PowerShell)

```powershell
node "C:\Users\weezl\OneDrive\Desktop\Solver\scripts\pack.mjs"
```

```powershell
scp "C:\Users\weezl\OneDrive\Desktop\Solver\builds\solver-server.tgz" root@IP:/root/
```

Ключи и локальная база в архив не попадают. Если защита от списывания отключена, архив не создастся.

## 3. Сервер

```powershell
ssh root@IP
```

Дальше команды выполняются уже на сервере.

Docker ставится один раз:

```bash
curl -fsSL https://get.docker.com | sh
```

Открыть только нужные порты:

```bash
ufw allow OpenSSH && ufw allow 80 && ufw allow 443 && ufw --force enable
```

Распаковать и запустить. Скрипт спросит домен и ключ DeepSeek, остальные секреты создаст сам:

```bash
mkdir -p /opt/solver && tar -xzf /root/solver-server.tgz -C /opt/solver
```

```bash
bash /opt/solver/backend/deploy/setup.sh
```

Первый запуск занимает несколько минут. В конце должно быть `Готово: https://…` и `"ai":true`.

## 4. Приложение

Приложение должно знать новый адрес:

- APK: соберите с `EXPO_PUBLIC_API_URL=https://solver.example.com`.

## Обслуживание (на сервере)

| Что | Команда |
| --- | --- |
| Состояние | `docker compose -f /opt/solver/backend/deploy/docker-compose.yml ps` |
| Последние записи | `docker compose -f /opt/solver/backend/deploy/docker-compose.yml logs --tail 100` |
| Остановить | `docker compose -f /opt/solver/backend/deploy/docker-compose.yml stop` |
| Обновить | загрузить новый архив (шаг 2), распаковать и снова запустить `setup.sh` |
| Изменить лимиты или ключ | `nano /opt/solver/backend/deploy/.env`, затем `setup.sh` |
| Копия базы | `bash /opt/solver/backend/deploy/backup.sh` |

Копия базы каждую ночь:

```bash
(crontab -l 2>/dev/null; echo '0 3 * * * bash /opt/solver/backend/deploy/backup.sh') | crontab -
```

Копии лежат на том же сервере, поэтому время от времени скачивайте их к себе.

## Безопасность

- Из интернета доступны только SSH, 80 и 443. База и модуль решения закрыты.
- `backend/deploy/.env` содержит секреты: никому его не отправляйте.
- Пароль и ключ от сервера не передавайте тем, кому не доверяете: с ними можно изменить всё, включая защиту.
