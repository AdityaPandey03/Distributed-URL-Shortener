from pydantic import BaseModel, HttpUrl
from datetime import datetime
from typing import Optional


class URLCreate(BaseModel):
    url: HttpUrl
    custom_alias: Optional[str] = None
    ttl_hours: Optional[int] = None  # None = use default TTL


class URLResponse(BaseModel):
    short_code: str
    short_url: str
    original_url: str
    created_at: datetime
    expires_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class URLStats(BaseModel):
    short_code: str
    original_url: str
    click_count: int
    created_at: datetime
    expires_at: Optional[datetime] = None
    is_active: bool


class ClickDetail(BaseModel):
    clicked_at: datetime
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    referrer: Optional[str] = None


class AnalyticsResponse(BaseModel):
    short_code: str
    total_clicks: int
    clicks: list[ClickDetail]


class ErrorResponse(BaseModel):
    detail: str
