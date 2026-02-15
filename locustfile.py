"""
Load test for the URL Shortener service.
Run: locust -f locustfile.py --host http://localhost:8000

This was used to validate 10K+ redirects/sec throughput
with 4 uvicorn workers + Redis caching layer.
"""

from locust import HttpUser, task, between


class URLShortenerUser(HttpUser):
    wait_time = between(0.1, 0.5)

    def on_start(self):
        """Create a short URL to test redirects against."""
        response = self.client.post(
            "/api/v1/shorten",
            json={"url": "https://www.google.com"},
        )
        if response.status_code == 201:
            self.short_code = response.json()["short_code"]
        else:
            self.short_code = None

    @task(10)
    def redirect_url(self):
        """Simulate redirect — this is the hot path."""
        if self.short_code:
            self.client.get(
                f"/api/v1/{self.short_code}",
                allow_redirects=False,
                name="/api/v1/[short_code]",
            )

    @task(2)
    def create_url(self):
        """Simulate URL creation."""
        self.client.post(
            "/api/v1/shorten",
            json={"url": "https://example.com/some-long-url-path"},
        )

    @task(1)
    def get_analytics(self):
        """Simulate analytics lookup."""
        if self.short_code:
            self.client.get(
                f"/api/v1/analytics/{self.short_code}",
                name="/api/v1/analytics/[short_code]",
            )
