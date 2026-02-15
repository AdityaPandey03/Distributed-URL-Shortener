import pytest
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, patch, MagicMock
from app.main import app


@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    mock = AsyncMock()
    mock.get = AsyncMock(return_value=None)
    mock.setex = AsyncMock(return_value=True)
    mock.delete = AsyncMock(return_value=True)
    mock.ping = AsyncMock(return_value=True)
    mock.pipeline = MagicMock()
    pipe_mock = AsyncMock()
    pipe_mock.execute = AsyncMock(return_value=[0, 1, 1, True])
    mock.pipeline.return_value = pipe_mock
    return mock


@pytest.mark.asyncio
async def test_health_check(mock_redis):
    """Test health endpoint returns healthy status."""
    with patch("app.routers.health.get_redis", return_value=mock_redis):
        with patch("app.utils.rate_limiter.get_redis", return_value=mock_redis):
            transport = ASGITransport(app=app)
            async with AsyncClient(transport=transport, base_url="http://test") as client:
                response = await client.get("/health")
                assert response.status_code == 200
                data = response.json()
                assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_shorten_url_missing_body(mock_redis):
    """Test that shorten endpoint rejects empty body."""
    with patch("app.utils.rate_limiter.get_redis", return_value=mock_redis):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.post("/api/v1/shorten")
            assert response.status_code == 422


@pytest.mark.asyncio
async def test_redirect_not_found(mock_redis):
    """Test redirect for non-existent short code returns 404."""
    with patch("app.utils.rate_limiter.get_redis", return_value=mock_redis):
        with patch("app.database.get_redis", return_value=mock_redis):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test", follow_redirects=False
            ) as client:
                response = await client.get("/api/v1/nonexistent")
                assert response.status_code == 404


@pytest.mark.asyncio
async def test_get_url_info_not_found(mock_redis):
    """Test URL info for non-existent code returns 404."""
    with patch("app.utils.rate_limiter.get_redis", return_value=mock_redis):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/urls/nonexistent")
            assert response.status_code == 404


@pytest.mark.asyncio
async def test_analytics_not_found(mock_redis):
    """Test analytics for non-existent code returns 404."""
    with patch("app.utils.rate_limiter.get_redis", return_value=mock_redis):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            response = await client.get("/api/v1/analytics/nonexistent")
            assert response.status_code == 404
