# Pulse Music — Telegram Music App 🎧

Pulse Music — production-ready Telegram-бот с UX как у мини-приложения: один экран, редактирование сообщений, пагинация, избранное, история, профиль, популярное и новинки.

## Что умеет

- 🎵 Один красивый экран результатов вместо спама сообщениями.
- 📄 Пагинация по 10 треков через `editMessageText`.
- 🎛 Typed `CallbackData` для меню, результатов и карточек треков.
- 🔍 Поиск по названию, исполнителю и части текста: `Mockingbird`, `Eminem`, `love`.
- 🪄 Case-insensitive и typo-tolerant поиск через RapidFuzz: `emnem`, `EMINEM`, `EmInEm`.
- 🌐 Официальные источники: Spotify Web API, Deezer API, YouTube Data API.
- 🧠 Redis-кеш всех поисков и новинок.
- ⏳ Redis anti-spam: при частых действиях бот отвечает `⏳ Подождите несколько секунд.`
- ❤️ Избранное в PostgreSQL: добавить, удалить, просмотреть.
- 🕓 История последних запросов.
- 🔥 Популярные запросы.
- 🎧 Новинки на базе Deezer chart.
- 👤 Профиль: поиски, любимые песни, дата регистрации, последний вход.
- 🛡 Админ-команды: `/users`, `/searches`, `/top`, `/stats`, `/admin`.
- 🐳 Docker, Docker Compose, Alembic, SQLAlchemy 2, aiogram 3, structlog, Ruff, Black.

## Быстрый запуск

```bash
cp .env.example .env
```

Заполните `.env`:

```env
BOT_TOKEN=ваш_telegram_bot_token
ADMIN_IDS=123456789
SPOTIFY_CLIENT_ID=опционально
SPOTIFY_CLIENT_SECRET=опционально
YOUTUBE_API_KEY=опционально
```

Запустите:

```bash
docker compose up --build
```

Compose поднимет PostgreSQL, Redis, применит Alembic-миграции и запустит бота.

## UX-сценарий

1. Пользователь нажимает `/start`.
2. Видит главное меню Pulse Music.
3. Нажимает `🔍 Найти музыку`.
4. Бот редактирует экран: `Введите название песни или исполнителя.`
5. Пользователь пишет запрос.
6. Бот показывает `🔍 Ищу...`.
7. Это же сообщение превращается в список результатов:

```text
🎵 Найдено 27 результатов

1. Eminem — Mockingbird
2. Eminem — Without Me
...
10. Eminem — Venom

────────────────────
Страница 1 / 3
```

Навигация, карточка трека, избранное и возврат происходят через редактирование текущего сообщения.

## Архитектура

```text
app/
  bot/
    callbacks.py       # typed CallbackData
    filters/           # место для кастомных фильтров
    handlers/          # user/admin handlers
    keyboards/         # inline keyboard builders
    middlewares/       # DB session + Redis anti-spam
    states/            # FSM states
  cache/               # Redis client
  core/                # settings + structlog
  db/                  # async SQLAlchemy session
  models/              # ORM models
  repositories/        # optimized DB access
  services/            # providers, cache, ranking
alembic/               # migrations
tests/                 # unit tests
```

## Локальная разработка

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
alembic upgrade head
python -m app.main
```

## Проверки

```bash
ruff check .
black --check .
pytest
```

## Production notes

- Для максимальной скорости укажите Spotify и YouTube ключи; Deezer работает без ключа.
- Redis используется для FSM, кеша результатов и anti-spam.
- PostgreSQL хранит пользователей, историю, избранное и аналитику.
- Для high-load production можно заменить polling на webhook за reverse proxy.
