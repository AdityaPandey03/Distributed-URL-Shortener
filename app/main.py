from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from app.database import engine, Base, init_redis, close_redis
from app.routers import urls, analytics, health
from app.utils.rate_limiter import RateLimiterMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Handle startup and shutdown events."""
    # Startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await init_redis()
    yield
    # Shutdown
    await close_redis()
    await engine.dispose()


app = FastAPI(
    title="Distributed URL Shortener",
    description="A high-throughput URL shortening service with Redis caching, rate limiting, TTL-based expiration, and click analytics.",
    version="1.0.0",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Rate limiting middleware
app.add_middleware(RateLimiterMiddleware, requests_per_minute=60)

# Routers
app.include_router(health.router, tags=["Health"])
app.include_router(urls.router, prefix="/api/v1", tags=["URLs"])
app.include_router(analytics.router, prefix="/api/v1", tags=["Analytics"])
