from fastapi import APIRouter
from app.database import get_redis

router = APIRouter()


@router.get("/health")
async def health_check():
    """Health check endpoint for liveness probes."""
    try:
        redis = get_redis()
        await redis.ping()
        redis_status = "connected"
    except Exception:
        redis_status = "disconnected"

    return {
        "status": "healthy",
        "redis": redis_status,
    }
