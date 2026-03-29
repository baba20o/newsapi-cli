"""CLI for NewsAPI.org — search news, headlines, and sources."""

from __future__ import annotations

import json
import logging

import click
from rich.console import Console

from research_cli_base.cli_helpers import (
    output_option,
    truncate,
    format_date,
    strip_html,
    escape_md,
    error_exit,
    render_table,
    render_json,
    render_markdown_table,
)
from newsapi.api import get_client

console = Console()


# ─── Renderers ──────────────────────────────────────────────────────

def _render_articles(articles: list[dict], title: str = "Articles") -> None:
    columns = [
        ("Source", "cyan"),
        ("Title", "white"),
        ("Author", "green"),
        ("Published", "yellow"),
        ("URL", "blue"),
    ]
    rows = []
    for a in articles:
        rows.append([
            a.get("source", ""),
            truncate(a.get("title", ""), 60),
            truncate(a.get("author", ""), 20),
            format_date(a.get("published_at", "")),
            truncate(a.get("url", ""), 40),
        ])
    render_table(title, columns, rows)


def _render_articles_md(articles: list[dict]) -> str:
    rows = []
    for a in articles:
        rows.append([
            escape_md(a.get("source", "")),
            escape_md(truncate(a.get("title", ""), 80)),
            escape_md(a.get("author", "") or ""),
            format_date(a.get("published_at", "")),
            a.get("url", ""),
        ])
    return render_markdown_table(
        ["Source", "Title", "Author", "Published", "URL"],
        rows,
    )


def _render_sources(sources: list[dict], title: str = "Sources") -> None:
    columns = [
        ("ID", "cyan"),
        ("Name", "white"),
        ("Category", "green"),
        ("Country", "yellow"),
        ("URL", "blue"),
    ]
    rows = []
    for s in sources:
        rows.append([
            s.get("id", ""),
            s.get("name", ""),
            s.get("category", ""),
            s.get("country", ""),
            truncate(s.get("url", ""), 40),
        ])
    render_table(title, columns, rows)


def _render_sources_md(sources: list[dict]) -> str:
    rows = []
    for s in sources:
        rows.append([
            s.get("id", ""),
            escape_md(s.get("name", "")),
            s.get("category", ""),
            s.get("country", ""),
            s.get("url", ""),
        ])
    return render_markdown_table(
        ["ID", "Name", "Category", "Country", "URL"],
        rows,
    )


def _render_article_detail(article: dict) -> None:
    console.print(f"\n[bold]{article.get('title', '')}[/bold]")
    console.print(f"[cyan]{article.get('source', '')}[/cyan] | "
                  f"[green]{article.get('author', '')}[/green] | "
                  f"[yellow]{format_date(article.get('published_at', ''))}[/yellow]")
    console.print(f"[blue]{article.get('url', '')}[/blue]")
    desc = article.get("description", "")
    if desc:
        console.print(f"\n{strip_html(desc)}")
    content = article.get("content", "")
    if content:
        console.print(f"\n{strip_html(content)}")
    console.print()


def _output_articles(result: dict, title: str, json_output: bool, markdown: bool) -> None:
    error_exit(result)
    articles = result.get("articles", [])
    total = result.get("totalResults", len(articles))
    if not articles:
        click.echo("No articles found.")
        return
    if json_output:
        render_json(result)
    elif markdown:
        click.echo(_render_articles_md(articles))
        click.echo(f"\n*{len(articles)} of {total} results*")
    else:
        _render_articles(articles, f"{title} ({len(articles)} of {total})")


def _output_sources(result: dict, title: str, json_output: bool, markdown: bool) -> None:
    error_exit(result)
    sources = result.get("sources", [])
    if not sources:
        click.echo("No sources found.")
        return
    if json_output:
        render_json(result)
    elif markdown:
        click.echo(_render_sources_md(sources))
        click.echo(f"\n*{len(sources)} sources*")
    else:
        _render_sources(sources, f"{title} ({len(sources)})")


# ─── CLI Group ──────────────────────────────────────────────────────

@click.group()
@click.option("--debug", is_flag=True, help="Enable debug logging")
@click.option("--no-cache", is_flag=True, help="Skip cache")
@click.pass_context
def cli(ctx, debug, no_cache):
    """NewsAPI CLI — search news articles, headlines, and sources."""
    if debug:
        logging.basicConfig(level=logging.DEBUG)
    ctx.ensure_object(dict)
    ctx.obj["no_cache"] = no_cache


# ─── Search commands ────────────────────────────────────────────────

@cli.command()
@click.argument("query")
@click.option("--sort", type=click.Choice(["publishedAt", "relevancy", "popularity"]),
              default="publishedAt", help="Sort order")
@click.option("--language", "-l", default="en", help="Language code (e.g., en, es, fr)")
@click.option("--from-date", help="Oldest article date (YYYY-MM-DD)")
@click.option("--to-date", help="Newest article date (YYYY-MM-DD)")
@click.option("--domains", help="Comma-separated domains (e.g., bbc.co.uk,cnn.com)")
@click.option("--exclude-domains", help="Domains to exclude")
@click.option("--sources", help="Comma-separated source IDs")
@click.option("--search-in", help="Restrict search to: title,description,content")
@click.option("--limit", "-n", default=20, help="Max results (default 20, max 100)")
@click.option("--page", "-p", default=1, help="Page number")
@output_option
@click.pass_context
def search(ctx, query, sort, language, from_date, to_date, domains,
           exclude_domains, sources, search_in, limit, page, json_output, markdown):
    """Search all articles (last 5 years)."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.search(
        query, sort_by=sort, language=language, from_date=from_date,
        to_date=to_date, domains=domains, exclude_domains=exclude_domains,
        sources=sources, search_in=search_in, page_size=limit, page=page,
    )
    _output_articles(result, f"Search: {query}", json_output, markdown)


@cli.command()
@click.argument("query")
@click.option("--language", "-l", default="en")
@click.option("--limit", "-n", default=20)
@output_option
@click.pass_context
def relevant(ctx, query, language, limit, json_output, markdown):
    """Search articles sorted by relevance."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.search_by_relevance(query, language=language, page_size=limit)
    _output_articles(result, f"Relevant: {query}", json_output, markdown)


@cli.command()
@click.argument("query")
@click.option("--language", "-l", default="en")
@click.option("--limit", "-n", default=20)
@output_option
@click.pass_context
def popular(ctx, query, language, limit, json_output, markdown):
    """Search articles sorted by popularity."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.search_by_popularity(query, language=language, page_size=limit)
    _output_articles(result, f"Popular: {query}", json_output, markdown)


# ─── Headlines commands ─────────────────────────────────────────────

@cli.command()
@click.option("--query", "-q", help="Optional keyword filter")
@click.option("--country", "-c", default="us", help="Country code (default: us)")
@click.option("--category", type=click.Choice(
    ["business", "entertainment", "general", "health", "science", "sports", "technology"]),
    help="News category")
@click.option("--sources", help="Source IDs (cannot mix with country/category)")
@click.option("--limit", "-n", default=20)
@click.option("--page", "-p", default=1)
@output_option
@click.pass_context
def headlines(ctx, query, country, category, sources, limit, page, json_output, markdown):
    """Get top headlines."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.top_headlines(
        query=query, country=country, category=category,
        sources=sources, page_size=limit, page=page,
    )
    _output_articles(result, "Top Headlines", json_output, markdown)


@cli.command()
@click.argument("category", type=click.Choice(
    ["business", "entertainment", "general", "health", "science", "sports", "technology"]))
@click.option("--country", "-c", default="us")
@click.option("--limit", "-n", default=20)
@output_option
@click.pass_context
def category(ctx, category, country, limit, json_output, markdown):
    """Get headlines by category."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.headlines_by_category(category, country=country, page_size=limit)
    _output_articles(result, f"Headlines: {category.title()}", json_output, markdown)


@cli.command()
@click.argument("source_ids")
@click.option("--limit", "-n", default=20)
@output_option
@click.pass_context
def source_headlines(ctx, source_ids, limit, json_output, markdown):
    """Get headlines from specific sources (comma-separated IDs)."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.headlines_by_source(source_ids, page_size=limit)
    _output_articles(result, f"Headlines: {source_ids}", json_output, markdown)


# ─── Domain search ──────────────────────────────────────────────────

@cli.command()
@click.argument("query")
@click.argument("domain")
@click.option("--limit", "-n", default=20)
@output_option
@click.pass_context
def domain(ctx, query, domain, limit, json_output, markdown):
    """Search articles from a specific domain."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.search_domain(query, domain, page_size=limit)
    _output_articles(result, f"Domain: {domain}", json_output, markdown)


# ─── Sources commands ───────────────────────────────────────────────

@cli.command()
@click.option("--category", type=click.Choice(
    ["business", "entertainment", "general", "health", "science", "sports", "technology"]),
    help="Filter by category")
@click.option("--language", "-l", help="Filter by language code")
@click.option("--country", "-c", help="Filter by country code")
@output_option
@click.pass_context
def sources(ctx, category, language, country, json_output, markdown):
    """List available news sources."""
    client = get_client(use_cache=not ctx.obj["no_cache"])
    result = client.sources(category=category, language=language, country=country)
    _output_sources(result, "News Sources", json_output, markdown)


# ─── Utility ────────────────────────────────────────────────────────

@cli.command("clear-cache")
def clear_cache():
    """Clear the local cache."""
    from research_cli_base import FileCache
    cache = FileCache(cache_dir="~/.newsapi_cache")
    count = cache.clear()
    click.echo(f"Cleared {count} cached entries.")
