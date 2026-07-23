# File Vault

A Django REST API for file management with content-based deduplication, search/filtering, rate limiting, and per-user storage quotas.

I built this to explore how to handle deduplicated file storage cleanly — storing each unique byte-stream once (keyed by SHA-256) while letting many logical files reference it, with atomic reference counting so concurrent uploads and deletes stay consistent.

## Features

- **Content deduplication** — SHA-256 hashing stores identical files once; quota accounting is dedup-aware
- **Search & filtering** — by filename, type, size range, and date, with sorting
- **Rate limiting** — configurable per-user request limits, safe under concurrency
- **Storage quotas** — per-user byte limits enforced on upload
- **Race-condition safety** — atomic `F()` updates and DB-level guards for reference counts

## Technology Stack

- Django 4.x + Django REST Framework
- SQLite (development)
- Gunicorn + WhiteNoise
- Docker / Docker Compose

## Setup

### Docker

```bash
docker-compose up --build
```

API available at http://localhost:8000/api

### Local development

```bash
cd backend
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
mkdir -p media staticfiles data
python manage.py migrate
python manage.py runserver
```

## API

### File endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/files/` | List files (supports `search`, `sort`, filters) |
| POST | `/api/files/` | Upload a file (multipart, `file` field) |
| GET | `/api/files/<id>/` | File metadata |
| DELETE | `/api/files/<id>/` | Delete a file |

Requests are scoped per user via a `UserId` header.

```bash
curl http://localhost:8000/api/files/ -H "UserId: test"
# => []
```

Full endpoint reference in [API.md](API.md). Design details in [IMPLEMENTATION.md](IMPLEMENTATION.md) and [TECHNICAL_NOTES.md](TECHNICAL_NOTES.md).

## Testing

```bash
# All suites
python run_all_tests.py

# Individual
python test_api.py
python test_concurrent_rate_limit.py
python test_race_conditions.py
python test_word_search.py
```

More on the test approach in [TESTING.md](TESTING.md).

## Project structure

```
.
├── backend/                # Django backend
│   ├── files/              # File management app (models, views, serializers)
│   └── core/               # Settings & URLs
├── docker-compose.yml
└── tests + docs
```

## Troubleshooting

- **Port 8000 in use** — `python manage.py runserver 8001`
- **Reset the database** — delete `backend/data/db.sqlite3`, then `python manage.py migrate`
- **Upload rejected** — max file size is 10MB; check media directory permissions
