"""NewsAPI.org client using research-cli-base.

Endpoints:
  /v2/everything       — full-text article search (5 years archive)
  /v2/top-headlines    — breaking news by country/category/source
  /v2/top-headlines/sources — list available news sources

Auth: API key via X-Api-Key header (env: NEWSAPI_KEY).
Rate limit: 1000 requests/day on free tier.
"""

from __future__ import annotations

import os
import logging
from typing import Optional

from research_cli_base import FileCache, SharedRateLimiter, BaseAPIClient

log = logging.getLogger(__name__)

# NewsAPI free tier: 1000 req/day ≈ 1 req/90s, but bursty usage is fine.
# Use 2s min interval to be safe with shared access.
DEFAULT_RATE_LIMIT_INTERVAL = 2.0
DEFAULT_CACHE_TTL = 1800  # 30 min — news is time-sensitive


def _get_api_key() -> str:
    key = os.environ.get("NEWSAPI_KEY", "")
    if not key:
        # Try loading from .env files
        for env_path in [
            os.path.expanduser("~/projects/co-deworker/.env"),
            os.path.expanduser("~/.env"),
        ]:
            if os.path.exists(env_path):
                with open(env_path) as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("NEWSAPI_KEY="):
                            key = line.split("=", 1)[1].strip().strip('"').strip("'")
                            break
                if key:
                    break
    return key


def get_client(use_cache: bool = True) -> "NewsAPIClient":
    """Factory for NewsAPIClient with standard cache/rate limiter."""
    cache = FileCache(
        cache_dir="~/.newsapi_cache",
        ttl=DEFAULT_CACHE_TTL,
    )
    rate_limiter = SharedRateLimiter(
        db_path="~/.newsapi/rate_limit.db",
        min_interval=DEFAULT_RATE_LIMIT_INTERVAL,
    )
    return NewsAPIClient(
        cache=cache,
        rate_limiter=rate_limiter,
        use_cache=use_cache,
    )


class NewsAPIClient(BaseAPIClient):
    """NewsAPI.org API client."""

    BASE_URL = "https://newsapi.org/v2"

    def _build_headers(self) -> dict[str, str]:
        key = _get_api_key()
        if not key:
            log.warning("NEWSAPI_KEY not set — API calls will fail")
            return {}
        return {"X-Api-Key": key}

    def _format_error(self, msg: str) -> dict:
        return {"error": msg, "articles": [], "totalResults": 0}

    def _default_error(self) -> dict:
        return {"error": "Request failed", "articles": [], "totalResults": 0}

    # ─── Formatters ────────────────────────────────────────────────

    @staticmethod
    def _format_article(article: dict) -> dict:
        """Normalize an article from the API response."""
        source = article.get("source", {})
        return {
            "title": article.get("title", ""),
            "description": article.get("description", ""),
            "author": article.get("author", ""),
            "source": source.get("name", source.get("id", "")),
            "source_id": source.get("id", ""),
            "url": article.get("url", ""),
            "image_url": article.get("urlToImage", ""),
            "published_at": article.get("publishedAt", ""),
            "content": article.get("content", ""),
        }

    @staticmethod
    def _format_source(source: dict) -> dict:
        """Normalize a source from the API response."""
        return {
            "id": source.get("id", ""),
            "name": source.get("name", ""),
            "description": source.get("description", ""),
            "url": source.get("url", ""),
            "category": source.get("category", ""),
            "language": source.get("language", ""),
            "country": source.get("country", ""),
        }

    # ─── Everything endpoint ───────────────────────────────────────

    def search(
        self,
        query: str,
        search_in: Optional[str] = None,
        sources: Optional[str] = None,
        domains: Optional[str] = None,
        exclude_domains: Optional[str] = None,
        from_date: Optional[str] = None,
        to_date: Optional[str] = None,
        language: str = "en",
        sort_by: str = "publishedAt",
        page_size: int = 20,
        page: int = 1,
    ) -> dict:
        """Search articles via /v2/everything."""
        params: dict = {
            "q": query,
            "language": language,
            "sortBy": sort_by,
            "pageSize": min(page_size, 100),
            "page": page,
        }
        if search_in:
            params["searchIn"] = search_in
        if sources:
            params["sources"] = sources
        if domains:
            params["domains"] = domains
        if exclude_domains:
            params["excludeDomains"] = exclude_domains
        if from_date:
            params["from"] = from_date
        if to_date:
            params["to"] = to_date

        result = self._get("/everything", params=params)
        if "error" in result and "articles" not in result:
            return self._format_error(result.get("error", result.get("message", str(result))))

        articles = [self._format_article(a) for a in result.get("articles", [])]
        return {
            "articles": articles,
            "totalResults": result.get("totalResults", len(articles)),
            "query": query,
        }

    def search_by_relevance(self, query: str, **kwargs) -> dict:
        """Search sorted by relevance."""
        return self.search(query, sort_by="relevancy", **kwargs)

    def search_by_popularity(self, query: str, **kwargs) -> dict:
        """Search sorted by popularity."""
        return self.search(query, sort_by="popularity", **kwargs)

    # ─── Top Headlines endpoint ────────────────────────────────────

    def top_headlines(
        self,
        query: Optional[str] = None,
        country: str = "us",
        category: Optional[str] = None,
        sources: Optional[str] = None,
        page_size: int = 20,
        page: int = 1,
    ) -> dict:
        """Get top headlines via /v2/top-headlines.

        Note: 'sources' cannot be mixed with 'country' or 'category'.
        """
        params: dict = {
            "pageSize": min(page_size, 100),
            "page": page,
        }
        if sources:
            params["sources"] = sources
        else:
            if country:
                params["country"] = country
            if category:
                params["category"] = category
        if query:
            params["q"] = query

        result = self._get("/top-headlines", params=params)
        if "error" in result and "articles" not in result:
            return self._format_error(result.get("error", result.get("message", str(result))))

        articles = [self._format_article(a) for a in result.get("articles", [])]
        return {
            "articles": articles,
            "totalResults": result.get("totalResults", len(articles)),
        }

    def headlines_by_category(self, category: str, country: str = "us", **kwargs) -> dict:
        """Get headlines for a specific category."""
        return self.top_headlines(category=category, country=country, **kwargs)

    def headlines_by_source(self, sources: str, **kwargs) -> dict:
        """Get headlines from specific sources."""
        return self.top_headlines(sources=sources, **kwargs)

    # ─── Sources endpoint ──────────────────────────────────────────

    def sources(
        self,
        category: Optional[str] = None,
        language: Optional[str] = None,
        country: Optional[str] = None,
    ) -> dict:
        """List available news sources via /v2/top-headlines/sources."""
        params: dict = {}
        if category:
            params["category"] = category
        if language:
            params["language"] = language
        if country:
            params["country"] = country

        result = self._get("/top-headlines/sources", params=params)
        if "error" in result and "sources" not in result:
            return self._format_error(result.get("error", result.get("message", str(result))))

        sources_list = [self._format_source(s) for s in result.get("sources", [])]
        return {
            "sources": sources_list,
            "totalResults": len(sources_list),
        }

    # ─── Domain search ─────────────────────────────────────────────

    def search_domain(self, query: str, domain: str, **kwargs) -> dict:
        """Search articles from a specific domain."""
        return self.search(query, domains=domain, **kwargs)

    def search_multiple_domains(self, query: str, domains: list[str], **kwargs) -> dict:
        """Search articles from multiple domains."""
        return self.search(query, domains=",".join(domains), **kwargs)
