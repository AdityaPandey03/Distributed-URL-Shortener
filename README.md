# Distributed URL Shortener

A high-throughput URL shortening service built with **FastAPI**, **Redis**, and **PostgreSQL**. Handles **10K+ redirects/sec** with Redis caching, sliding-window rate limiting, TTL-based link expiration, and per-link click analytics.

## Architecture

```
Client → FastAPI (4 workers) → Redis Cache (hot URLs) → PostgreSQL (persistent storage)
                ↓
        Rate Limiter (Redis sorted sets)
                ↓
        Click Analytics (async DB writes)
```

## Features

- **URL Shortening** — Generate short codes or use custom aliases
- **Redis Caching** — Hot URLs served from cache, bypassing DB entirely
- **Rate Limiting** — Sliding window rate limiter via Redis sorted sets (60 req/min default)
- **TTL Expiration** — Links auto-expire after configurable duration (default 30 days)
- **Click Analytics** — Track clicks with IP, user-agent, referrer, and timestamps
- **Soft Deletes** — Deactivate URLs without losing analytics data
- **Docker Compose** — Single-command deployment for the entire stack

## Tech Stack

| Component | Technology |
|-----------|-----------|
| API Framework | FastAPI + Uvicorn (4 workers) |
| Database | PostgreSQL 16 (async via SQLAlchemy + asyncpg) |
| Cache | Redis 7 (async via redis-py) |
| Containerization | Docker + Docker Compose |
| Load Testing | Locust |

## Quick Start

### Using Docker Compose (recommended)

```bash
git clone https://github.com/AdityaPandey03/Distributed-URL-Shortener.git
cd Distributed-URL-Shortener
docker-compose up --build
```

The API will be available at `http://localhost:8000`. Swagger docs at `http://localhost:8000/docs`.

### Local Development

```bash
# Prerequisites: Python 3.12+, PostgreSQL, Redis running locally

python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Copy and configure environment
cp .env.example .env

# Run
uvicorn app.main:app --reload
```

## API Endpoints

### Shorten URL
```bash
curl -X POST http://localhost:8000/api/v1/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://www.google.com", "ttl_hours": 48}'
```

Response:
```json
{
  "short_code": "aB3kF9x",
  "short_url": "http://localhost:8000/aB3kF9x",
  "original_url": "https://www.google.com",
  "created_at": "2024-01-15T10:30:00Z",
  "expires_at": "2024-01-17T10:30:00Z"
}
```

### Custom Alias
```bash
curl -X POST http://localhost:8000/api/v1/shorten \
  -H "Content-Type: application/json" \
  -d '{"url": "https://github.com", "custom_alias": "gh"}'
```

### Redirect
```bash
curl -L http://localhost:8000/api/v1/aB3kF9x
# → 307 redirect to https://www.google.com
```

### Get URL Stats
```bash
curl http://localhost:8000/api/v1/urls/aB3kF9x
```

### Click Analytics
```bash
curl http://localhost:8000/api/v1/analytics/aB3kF9x
```

### Delete URL
```bash
curl -X DELETE http://localhost:8000/api/v1/urls/aB3kF9x
```

### Health Check
```bash
curl http://localhost:8000/health
```

## Load Testing

```bash
pip install locust
locust -f locustfile.py --host http://localhost:8000
```

Open `http://localhost:8089` to configure and run the load test.

## Running Tests

```bash
pip install pytest pytest-asyncio
pytest tests/ -v
```

## Project Structure

```
├── app/
│   ├── main.py              # FastAPI app + lifespan
│   ├── config.py             # Pydantic settings
│   ├── database.py           # PostgreSQL + Redis connections
│   ├── models/
│   │   └── url.py            # SQLAlchemy models (URL, ClickEvent)
│   ├── schemas/
│   │   └── url.py            # Pydantic request/response schemas
│   ├── routers/
│   │   ├── urls.py           # Shorten, redirect, delete endpoints
│   │   ├── analytics.py      # Click analytics endpoint
│   │   └── health.py         # Health check
│   ├── services/
│   │   └── url_service.py    # Core business logic
│   └── utils/
│       ├── shortener.py      # Short code generation (SHA256 + Base62)
│       └── rate_limiter.py   # Redis sliding window rate limiter
├── tests/
│   └── test_urls.py          # API tests
├── docker-compose.yml        # Full stack: app + PostgreSQL + Redis
├── Dockerfile
├── locustfile.py             # Load testing script
├── requirements.txt
└── .env.example
```

## License

MIT
