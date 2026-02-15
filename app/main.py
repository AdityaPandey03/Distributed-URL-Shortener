from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from sqlalchemy import text

from app.database import engine, Base, init_redis, close_redis
from app.routers import urls, analytics, health
from app.utils.rate_limiter import RateLimiterMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events."""
    async with engine.begin() as conn:
        # Use advisory lock to ensure only one worker creates tables
        await conn.execute(text("SELECT pg_advisory_lock(12345)"))
        try:
            await conn.execute(text("""
                CREATE TABLE IF NOT EXISTS urls (
                    id SERIAL PRIMARY KEY,
                    short_code VARCHAR(20) UNIQUE NOT NULL,
                    original_url TEXT NOT NULL,
                    custom_alias VARCHAR(50) UNIQUE,
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    expires_at TIMESTAMP WITH TIME ZONE,
                    is_active BOOLEAN DEFAULT true,
                    click_count INTEGER DEFAULT 0
                )
            """))
            await conn.execute(text("""
                CREATE TABLE IF NOT EXISTS click_events (
                    id SERIAL PRIMARY KEY,
                    short_code VARCHAR(20) NOT NULL,
                    clicked_at TIMESTAMP WITH TIME ZONE DEFAULT now(),
                    ip_address VARCHAR(45),
                    user_agent TEXT,
                    referrer TEXT
                )
            """))
            await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_short_code_active ON urls (short_code, is_active)"))
            await conn.execute(text("CREATE INDEX IF NOT EXISTS idx_click_short_code_time ON click_events (short_code, clicked_at)"))
        finally:
            await conn.execute(text("SELECT pg_advisory_unlock(12345)"))
    await init_redis()
    yield
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title="Distributed URL Shortener",
    description="A high-throughput URL shortening service with Redis caching, rate limiting, TTL-based expiration, and click analytics.",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(RateLimiterMiddleware, requests_per_minute=60)

app.include_router(health.router, tags=["Health"])
app.include_router(urls.router, prefix="/api/v1", tags=["URLs"])
app.include_router(analytics.router, prefix="/api/v1", tags=["Analytics"])