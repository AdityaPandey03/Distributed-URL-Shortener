from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db, get_redis
from app.schemas.url import URLCreate, URLResponse, URLStats, ErrorResponse
from app.services.url_service import URLService
from app.config import settings

router = APIRouter()


@router.post(
    "/shorten",
    response_model=URLResponse,
    status_code=201,
    responses={409: {"model": ErrorResponse}},
)
async def create_short_url(payload: URLCreate, db: AsyncSession = Depends(get_db)):
    """Create a shortened URL with optional custom alias and TTL."""
    redis = get_redis()
    try:
        url_entry = await URLService.create_short_url(db, redis, payload)
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))

    return URLResponse(
        short_code=url_entry.short_code,
        short_url=f"{settings.BASE_URL}/{url_entry.short_code}",
        original_url=url_entry.original_url,
        created_at=url_entry.created_at,
        expires_at=url_entry.expires_at,
    )


@router.get(
    "/urls/{short_code}",
    response_model=URLStats,
    responses={404: {"model": ErrorResponse}},
)
async def get_url_info(short_code: str, db: AsyncSession = Depends(get_db)):
    """Get URL metadata and click stats."""
    url_entry = await URLService.get_url_stats(db, short_code)
    if not url_entry:
        raise HTTPException(status_code=404, detail="URL not found")

    return URLStats(
        short_code=url_entry.short_code,
        original_url=url_entry.original_url,
        click_count=url_entry.click_count,
        created_at=url_entry.created_at,
        expires_at=url_entry.expires_at,
        is_active=url_entry.is_active,
    )


@router.delete(
    "/urls/{short_code}",
    status_code=204,
    responses={404: {"model": ErrorResponse}},
)
async def delete_url(short_code: str, db: AsyncSession = Depends(get_db)):
    """Soft-delete a shortened URL."""
    redis = get_redis()
    deleted = await URLService.delete_url(db, redis, short_code)
    if not deleted:
        raise HTTPException(status_code=404, detail="URL not found")


@router.get("/{short_code}")
async def redirect_to_url(short_code: str, request: Request, db: AsyncSession = Depends(get_db)):
    """Redirect short URL to original URL. Records click analytics."""
    redis = get_redis()
    original_url = await URLService.resolve_url(
        db=db,
        redis=redis,
        short_code=short_code,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent"),
        referrer=request.headers.get("referer"),
    )

    if not original_url:
        raise HTTPException(status_code=404, detail="URL not found or expired")

    return RedirectResponse(url=original_url, status_code=307)
