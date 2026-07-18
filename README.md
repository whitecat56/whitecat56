# Telegram Music Search Bot 🎧✨

Production-ready асинхронный Telegram-бот для красивого поиска музыки по названию, исполнителю или части текста. Бот объединяет результаты официальных источников (Deezer, YouTube Data API, расширяемый Spotify-провайдер), удаляет дубликаты, сортирует по fuzzy-релевантности и показывает обложки, альбомы, длительность, год и жанр, если источник отдал эти данные.

## Возможности

- 🔎 Поиск по треку: `Mockingbird`
- 👤 Поиск по исполнителю: `Eminem`
- 🧩 Поиск по части названия: `love`
- 🪄 Исправление опечаток через `rapidfuzz`: `eminemm` найдёт релевантные результаты Eminem
- 🖼 Красивые карточки с inline-кнопками: открыть, избранное, поделиться, похожие
- 🕘 История поиска: `/history`
- ❤️ Избранное: `/favorites`
- 🔥 Популярные запросы: `/popular`
- 🛡 Админ-панель и статистика: `/admin`
- 🐘 PostgreSQL + SQLAlchemy 2 + Alembic
- ⚡ Redis готов для кеширования и rate-limit сценариев
- 🐳 Docker и Docker Compose
- 🧪 Unit tests, Ruff, Black

## Быстрый запуск

1. Создайте Telegram-бота через [@BotFather](https://t.me/BotFather) и получите токен.
2. Скопируйте переменные окружения:

```bash
cp .env.example .env
```

3. Заполните `.env`:

```env
BOT_TOKEN=ваш-токен
ADMIN_IDS=ваш_telegram_id
YOUTUBE_API_KEY=опционально
```

4. Запустите проект:

```bash
docker compose up --build
```

Compose поднимет PostgreSQL, Redis, применит Alembic-миграции и запустит бота.

## Локальная разработка

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
alembic upgrade head
python -m app.main
```

## Проверки качества

```bash
ruff check .
black --check .
pytest
```

## Архитектура

```text
app/
  bot/            # handlers, keyboards, middlewares
  core/           # settings and logging
  db/             # async SQLAlchemy session
  models/         # ORM models
  repositories/   # database access
  services/       # music providers and ranking
alembic/          # migrations
tests/            # unit tests
```

## Production notes

- Не храните реальные токены в Git.
- Используйте webhook и reverse proxy для high-load production, если long polling недостаточно.
- Добавьте Redis-кеширование результатов и rate limiting для публичного запуска с большой нагрузкой.
- Spotify-провайдер оставлен как расширяемая точка: добавьте OAuth client credentials и нормализацию ответа в `SpotifyProvider`.
