from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.url import AnalyticsResponse, ClickDetail, ErrorResponse
from app.services.url_service import URLService

router = APIRouter()


@router.get(
    "/analytics/{short_code}",
    response_model=AnalyticsResponse,
    responses={404: {"model": ErrorResponse}},
)
async def get_analytics(
    short_code: str,
    limit: int = Query(default=100, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """Get detailed click analytics for a shortened URL."""
    url_entry = await URLService.get_url_stats(db, short_code)
    if not url_entry:
        raise HTTPException(status_code=404, detail="URL not found")

    clicks = await URLService.get_click_analytics(db, short_code, limit)

    return AnalyticsResponse(
        short_code=short_code,
        total_clicks=url_entry.click_count,
        clicks=[
            ClickDetail(
                clicked_at=click.clicked_at,
                ip_address=click.ip_address,
                user_agent=click.user_agent,
                referrer=click.referrer,
            )
            for click in clicks
        ],
    )
