"""Tests for NewsAPI client."""

from unittest.mock import MagicMock, patch
import pytest

from newsapi.api import NewsAPIClient, get_client


# ─── Formatters ─────────────────────────────────────────────────────

class TestFormatArticle:
    def test_full_article(self):
        raw = {
            "source": {"id": "bbc-news", "name": "BBC News"},
            "author": "Jane Smith",
            "title": "AI Advances in 2026",
            "description": "Major breakthroughs...",
            "url": "https://bbc.com/article",
            "urlToImage": "https://bbc.com/img.jpg",
            "publishedAt": "2026-03-29T12:00:00Z",
            "content": "Full article content...",
        }
        result = NewsAPIClient._format_article(raw)
        assert result["title"] == "AI Advances in 2026"
        assert result["source"] == "BBC News"
        assert result["source_id"] == "bbc-news"
        assert result["author"] == "Jane Smith"
        assert result["url"] == "https://bbc.com/article"
        assert result["image_url"] == "https://bbc.com/img.jpg"

    def test_missing_fields(self):
        result = NewsAPIClient._format_article({})
        assert result["title"] == ""
        assert result["source"] == ""
        assert result["author"] == ""

    def test_nested_source_fallback(self):
        raw = {"source": {"id": "cnn"}}
        result = NewsAPIClient._format_article(raw)
        assert result["source"] == "cnn"


class TestFormatSource:
    def test_full_source(self):
        raw = {
            "id": "bbc-news",
            "name": "BBC News",
            "description": "World news",
            "url": "https://bbc.co.uk",
            "category": "general",
            "language": "en",
            "country": "gb",
        }
        result = NewsAPIClient._format_source(raw)
        assert result["id"] == "bbc-news"
        assert result["category"] == "general"
        assert result["country"] == "gb"

    def test_missing_fields(self):
        result = NewsAPIClient._format_source({})
        assert result["id"] == ""
        assert result["name"] == ""


# ─── API Methods ────────────────────────────────────────────────────

class TestSearch:
    @patch.object(NewsAPIClient, "_get")
    def test_search_basic(self, mock_get):
        mock_get.return_value = {
            "status": "ok",
            "totalResults": 1,
            "articles": [{"title": "Test", "source": {"id": "t", "name": "Test"}}],
        }
        client = NewsAPIClient()
        result = client.search("AI agents")
        assert len(result["articles"]) == 1
        assert result["query"] == "AI agents"
        mock_get.assert_called_once()
        args = mock_get.call_args
        assert args[1]["params"]["q"] == "AI agents"

    @patch.object(NewsAPIClient, "_get")
    def test_search_with_filters(self, mock_get):
        mock_get.return_value = {"status": "ok", "totalResults": 0, "articles": []}
        client = NewsAPIClient()
        client.search(
            "AI", from_date="2026-03-01", to_date="2026-03-29",
            domains="bbc.co.uk", language="en", sort_by="relevancy",
        )
        params = mock_get.call_args[1]["params"]
        assert params["from"] == "2026-03-01"
        assert params["to"] == "2026-03-29"
        assert params["domains"] == "bbc.co.uk"
        assert params["sortBy"] == "relevancy"

    @patch.object(NewsAPIClient, "_get")
    def test_search_caps_page_size(self, mock_get):
        mock_get.return_value = {"status": "ok", "totalResults": 0, "articles": []}
        client = NewsAPIClient()
        client.search("test", page_size=200)
        params = mock_get.call_args[1]["params"]
        assert params["pageSize"] == 100

    @patch.object(NewsAPIClient, "_get")
    def test_search_error(self, mock_get):
        mock_get.return_value = {"error": "Rate limited"}
        client = NewsAPIClient()
        result = client.search("test")
        assert "error" in result


class TestTopHeadlines:
    @patch.object(NewsAPIClient, "_get")
    def test_headlines_default(self, mock_get):
        mock_get.return_value = {
            "status": "ok",
            "totalResults": 1,
            "articles": [{"title": "Breaking", "source": {"id": "x", "name": "X"}}],
        }
        client = NewsAPIClient()
        result = client.top_headlines()
        params = mock_get.call_args[1]["params"]
        assert params["country"] == "us"

    @patch.object(NewsAPIClient, "_get")
    def test_headlines_by_category(self, mock_get):
        mock_get.return_value = {"status": "ok", "totalResults": 0, "articles": []}
        client = NewsAPIClient()
        client.headlines_by_category("technology", country="gb")
        params = mock_get.call_args[1]["params"]
        assert params["category"] == "technology"
        assert params["country"] == "gb"

    @patch.object(NewsAPIClient, "_get")
    def test_headlines_by_source(self, mock_get):
        mock_get.return_value = {"status": "ok", "totalResults": 0, "articles": []}
        client = NewsAPIClient()
        client.headlines_by_source("bbc-news,cnn")
        params = mock_get.call_args[1]["params"]
        assert params["sources"] == "bbc-news,cnn"
        assert "country" not in params  # sources excludes country


class TestSources:
    @patch.object(NewsAPIClient, "_get")
    def test_list_sources(self, mock_get):
        mock_get.return_value = {
            "status": "ok",
            "sources": [
                {"id": "bbc-news", "name": "BBC News", "category": "general",
                 "language": "en", "country": "gb"},
            ],
        }
        client = NewsAPIClient()
        result = client.sources()
        assert len(result["sources"]) == 1
        assert result["sources"][0]["id"] == "bbc-news"

    @patch.object(NewsAPIClient, "_get")
    def test_sources_with_filters(self, mock_get):
        mock_get.return_value = {"status": "ok", "sources": []}
        client = NewsAPIClient()
        client.sources(category="technology", language="en", country="us")
        params = mock_get.call_args[1]["params"]
        assert params["category"] == "technology"
        assert params["language"] == "en"
        assert params["country"] == "us"


class TestDomainSearch:
    @patch.object(NewsAPIClient, "_get")
    def test_search_domain(self, mock_get):
        mock_get.return_value = {"status": "ok", "totalResults": 0, "articles": []}
        client = NewsAPIClient()
        client.search_domain("AI", "bbc.co.uk")
        params = mock_get.call_args[1]["params"]
        assert params["domains"] == "bbc.co.uk"

    @patch.object(NewsAPIClient, "_get")
    def test_search_multiple_domains(self, mock_get):
        mock_get.return_value = {"status": "ok", "totalResults": 0, "articles": []}
        client = NewsAPIClient()
        client.search_multiple_domains("AI", ["bbc.co.uk", "cnn.com"])
        params = mock_get.call_args[1]["params"]
        assert params["domains"] == "bbc.co.uk,cnn.com"


# ─── Error handling ─────────────────────────────────────────────────

class TestErrorHandling:
    def test_format_error(self):
        client = NewsAPIClient()
        err = client._format_error("something broke")
        assert err["error"] == "something broke"
        assert err["articles"] == []
        assert err["totalResults"] == 0

    def test_default_error(self):
        client = NewsAPIClient()
        err = client._default_error()
        assert "error" in err
        assert err["articles"] == []


# ─── Factory ────────────────────────────────────────────────────────

class TestFactory:
    def test_get_client_returns_instance(self):
        client = get_client()
        assert isinstance(client, NewsAPIClient)
        assert client.cache is not None
        assert client.rate_limiter is not None

    def test_get_client_no_cache(self):
        client = get_client(use_cache=False)
        assert not client.use_cache
