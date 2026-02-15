import json
from datetime import datetime, timedelta, timezone
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
import redis.asyncio as aioredis

from app.models.url import URL, ClickEvent
from app.schemas.url import URLCreate
from app.utils.shortener import generate_short_code
from app.config import settings


CACHE_TTL = 3600  # 1 hour cache for hot URLs


class URLService:

    @staticmethod
    async def create_short_url(db: AsyncSession, redis: aioredis.Redis, payload: URLCreate) -> URL:
        """Create a shortened URL with optional custom alias and TTL."""
        original_url = str(payload.url)

        # Handle custom alias
        if payload.custom_alias:
            existing = await db.execute(
                select(URL).where(URL.custom_alias == payload.custom_alias)
            )
            if existing.scalar_one_or_none():
                raise ValueError(f"Alias '{payload.custom_alias}' is already taken")
            short_code = payload.custom_alias
        else:
            # Generate unique short code with collision check
            for _ in range(10):
                short_code = generate_short_code(original_url)
                existing = await db.execute(
                    select(URL).where(URL.short_code == short_code)
                )
                if not existing.scalar_one_or_none():
                    break
            else:
                raise RuntimeError("Failed to generate unique short code after 10 attempts")

        # Calculate expiration
        ttl_hours = payload.ttl_hours or settings.DEFAULT_TTL_HOURS
        expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)

        url_entry = URL(
            short_code=short_code,
            original_url=original_url,
            custom_alias=payload.custom_alias,
            expires_at=expires_at,
            is_active=True,
        )
        db.add(url_entry)
        await db.commit()
        await db.refresh(url_entry)

        # Cache in Redis
        cache_data = {
            "original_url": original_url,
            "expires_at": expires_at.isoformat(),
        }
        await redis.setex(
            f"url:{short_code}",
            min(ttl_hours * 3600, CACHE_TTL),
            json.dumps(cache_data),
        )

        return url_entry

    @staticmethod
    async def resolve_url(
        db: AsyncSession,
        redis: aioredis.Redis,
        short_code: str,
        ip_address: str | None = None,
        user_agent: str | None = None,
        referrer: str | None = None,
    ) -> str | None:
        """Resolve short code to original URL. Check Redis cache first, then DB."""
        now = datetime.now(timezone.utc)

        # Try Redis cache first
        cached = await redis.get(f"url:{short_code}")
        if cached:
            data = json.loads(cached)
            expires_at = datetime.fromisoformat(data["expires_at"])
            if expires_at > now:
                # Record click asynchronously
                await URLService._record_click(db, short_code, ip_address, user_agent, referrer)
                return data["original_url"]
            else:
                await redis.delete(f"url:{short_code}")

        # Cache miss — query DB
        result = await db.execute(
            select(URL).where(
                URL.short_code == short_code,
                URL.is_active == True,
            )
        )
        url_entry = result.scalar_one_or_none()

        if not url_entry:
            return None

        # Check expiration
        if url_entry.expires_at and url_entry.expires_at.replace(tzinfo=timezone.utc) < now:
            url_entry.is_active = False
            await db.commit()
            return None

        # Populate cache
        cache_data = {
            "original_url": url_entry.original_url,
            "expires_at": url_entry.expires_at.isoformat() if url_entry.expires_at else "",
        }
        await redis.setex(f"url:{short_code}", CACHE_TTL, json.dumps(cache_data))

        # Record click
        await URLService._record_click(db, short_code, ip_address, user_agent, referrer)

        return url_entry.original_url

    @staticmethod
    async def _record_click(
        db: AsyncSession,
        short_code: str,
        ip_address: str | None,
        user_agent: str | None,
        referrer: str | None,
    ):
        """Record a click event and increment counter."""
        click = ClickEvent(
            short_code=short_code,
            ip_address=ip_address,
            user_agent=user_agent,
            referrer=referrer,
        )
        db.add(click)

        # Increment click count
        result = await db.execute(select(URL).where(URL.short_code == short_code))
        url_entry = result.scalar_one_or_none()
        if url_entry:
            url_entry.click_count += 1

        await db.commit()

    @staticmethod
    async def get_url_stats(db: AsyncSession, short_code: str) -> URL | None:
        """Get URL metadata and click count."""
        result = await db.execute(select(URL).where(URL.short_code == short_code))
        return result.scalar_one_or_none()

    @staticmethod
    async def get_click_analytics(db: AsyncSession, short_code: str, limit: int = 100) -> list[ClickEvent]:
        """Get detailed click events for a short code."""
        result = await db.execute(
            select(ClickEvent)
            .where(ClickEvent.short_code == short_code)
            .order_by(ClickEvent.clicked_at.desc())
            .limit(limit)
        )
        return list(result.scalars().all())

    @staticmethod
    async def delete_url(db: AsyncSession, redis: aioredis.Redis, short_code: str) -> bool:
        """Soft-delete a URL and remove from cache."""
        result = await db.execute(select(URL).where(URL.short_code == short_code))
        url_entry = result.scalar_one_or_none()
        if not url_entry:
            return False

        url_entry.is_active = False
        await db.commit()
        await redis.delete(f"url:{short_code}")
        return True
