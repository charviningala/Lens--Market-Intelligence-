"""
agent/scraper.py
────────────────
Collects raw signals from 5 sources.

HOW EACH SCRAPER WORKS:
  devto_scraper    → uses Dev.to REST API to fetch articles by tag/keyword
  github_scraper   → calls GitHub REST API for trending repos + keyword search
  hn_scraper       → hits the official Hacker News Algolia search API (no auth)
  rss_scraper      → fetches RSS feeds from TechCrunch, Wired, etc.
  news_scraper     → calls NewsAPI for keyword-based news articles

All scrapers return a list of dicts with the same shape:
  { title, url, body, score, source }

This uniform shape means the agent loop can process all sources the same way.

── BALANCE PASS ─────────────────────────────────────────────────────────────
SOURCE_CAPS puts a per-cycle ceiling on NEW signals saved per source.
GitHub/Dev.to filters loosened, NewsAPI capped, HN/RSS unchanged but capped
for consistency. See previous pass notes inline.

── COMPETITOR RADAR PASS ────────────────────────────────────────────────────
_save() now optionally tags any configured competitor names that appear in
a signal's title/body into raw["mentioned_competitors"]. This rides along
in the existing raw JSON blob — no schema change needed. collect_all_signals
passes `competitors` through to every scraper so mentions are detected
across ALL sources, not just GitHub.
"""

import json
import time
import httpx
import feedparser
from datetime import datetime, timedelta
from config import get_settings
from db.database import signal_exists, insert_signal, get_profile

settings = get_settings()


# ── PER-CYCLE SOURCE CAPS ────────────────────────────────────────────────────
SOURCE_CAPS = {
    "devto":  8,
    "github": 8,
    "hn":    10,
    "rss":   10,
    "news":   6,
}


# ── HELPERS ────────────────────────────────────────────────────────────────────

def _already_seen(url: str) -> bool:
    """Skip signals we've already collected."""
    return signal_exists(url)


def _detect_competitors(text: str, competitors: list[str]) -> list[str]:
    """Case-insensitive substring match for configured competitor names."""
    text_lower = text.lower()
    return [c for c in competitors if c.strip() and c.strip().lower() in text_lower]


def _save(source: str, title: str, url: str, body: str,
          score: int, topic: str, raw: dict,
          competitors: list[str] | None = None) -> bool:
    """Save a signal if it's new. Returns True if saved.

    If `competitors` is provided, tags any mentioned competitor names into
    raw["mentioned_competitors"] for the competitor radar feature.
    """
    if not url or _already_seen(url):
        return False
    if competitors:
        mentioned = _detect_competitors(f"{title} {body}", competitors)
        if mentioned:
            raw["mentioned_competitors"] = mentioned
    insert_signal(source, title, url, body, score, topic, json.dumps(raw))
    return True


# ── DEV.TO SCRAPER ─────────────────────────────────────────────────────────────

DEVTO_TAG_MAP = {
    "ai": ["ai", "machinelearning", "deeplearning", "llm"],
    "coding": ["programming", "webdev", "codenewbie", "coding"],
    "startup": ["startup", "entrepreneur", "productivity", "career"],
    "python": ["python", "django", "fastapi"],
    "javascript": ["javascript", "typescript", "react", "node"],
    "default": ["programming", "ai", "webdev", "discuss", "career"],
}

def _get_devto_tags(topic: str, keywords: list[str]) -> list[str]:
    tags = set()
    combined = (topic + " " + " ".join(keywords)).lower()

    for key, tag_list in DEVTO_TAG_MAP.items():
        if key in combined:
            tags.update(tag_list)

    if not tags:
        tags.update(DEVTO_TAG_MAP["default"])

    return list(tags)[:6]


def devto_scraper(topic: str, keywords: list[str], competitors: list[str]) -> int:
    """
    Fetches the latest articles (by publish date) for topic-mapped tags
    plus tags derived directly from keywords. See previous pass notes for
    why `top=1` and the old search= strategy were removed.
    """
    if not settings.devto_api_key:
        print("Dev.to: no API key set in .env, skipping")
        return 0

    headers = {
        "Accept": "application/vnd.forem.api-v1+json",
        "api-key": settings.devto_api_key,
    }

    saved = 0
    cap = SOURCE_CAPS["devto"]

    tags = _get_devto_tags(topic, keywords)
    for kw in keywords[:3]:
        slug = kw.strip().lower().replace(" ", "")
        if slug and slug not in tags:
            tags.append(slug)

    for tag in tags[:8]:
        if saved >= cap:
            break
        try:
            response = httpx.get(
                "https://dev.to/api/articles",
                headers=headers,
                params={"tag": tag, "per_page": 15},
                timeout=10,
            )
            response.raise_for_status()
            articles = response.json()
            print(f"  Dev.to/tag/{tag}: {len(articles)} articles returned")

            for article in articles:
                if saved >= cap:
                    break
                if article.get("public_reactions_count", 0) < 1:
                    continue

                if _save(
                    source="devto",
                    title=f"[Dev.to] {article['title']}",
                    url=article["url"],
                    body=article.get("description", "")[:500],
                    score=article.get("public_reactions_count", 0),
                    topic=topic,
                    raw={
                        "tag": tag,
                        "author": article.get("user", {}).get("name", ""),
                        "comments_count": article.get("comments_count", 0),
                        "reading_time": article.get("reading_time_minutes", 0),
                        "published_at": article.get("published_at", ""),
                        "tags": article.get("tag_list", []),
                    },
                    competitors=competitors,
                ):
                    saved += 1

            time.sleep(2)

        except Exception as e:
            print(f" Dev.to/tag/{tag}: {e}")

    print(f"Dev.to: saved {saved} new signals")
    return saved


# ── GITHUB SCRAPER ─────────────────────────────────────────────────────────────

def github_scraper(topic: str, keywords: list[str], competitors: list[str]) -> int:
    """
    Searches repos for topic + individual keywords + competitors, created
    in the last 14 days, ranked by stars. Star-count hard filter removed
    (see previous pass notes — it was killing nearly all results for niche
    topics).
    """
    if not settings.github_token:
        print(" GitHub: no token, skipping")
        return 0

    headers = {
        "Authorization": f"Bearer {settings.github_token}",
        "Accept": "application/vnd.github+json",
    }

    since_date = (datetime.utcnow() - timedelta(days=14)).strftime("%Y-%m-%d")
    saved = 0
    cap = SOURCE_CAPS["github"]

    raw_terms = [topic] + keywords[:3] + competitors[:3]
    search_terms = []
    for t in raw_terms:
        t = t.strip()
        if t and len(t) > 2 and t.lower() not in [s.lower() for s in search_terms]:
            search_terms.append(t)

    for term in search_terms:
        if saved >= cap:
            break
        try:
            url = "https://api.github.com/search/repositories"
            params = {
                "q": f"{term} created:>{since_date}",
                "sort": "stars",
                "order": "desc",
                "per_page": 10,
            }
            response = httpx.get(url, headers=headers, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            items = data.get("items", [])
            print(f"  GitHub/'{term}': {len(items)} repos (total available: {data.get('total_count', 0)})")

            for repo in items:
                if saved >= cap:
                    break
                if _save(
                    source="github",
                    title=f"[GitHub] {repo['full_name']} — {repo['description'] or ''}",
                    url=repo["html_url"],
                    body=repo.get("description", ""),
                    score=repo["stargazers_count"],
                    topic=topic,
                    raw={"stars": repo["stargazers_count"],
                         "language": repo.get("language"),
                         "topics": repo.get("topics", []),
                         "matched_term": term},
                    competitors=competitors,
                ):
                    saved += 1

            time.sleep(2)
        except Exception as e:
            print(f"  GitHub/{term}: {e}")

    print(f" GitHub: saved {saved} new signals")
    return saved


# ── HACKER NEWS SCRAPER ────────────────────────────────────────────────────────

def hn_scraper(topic: str, keywords: list[str], competitors: list[str]) -> int:
    """
    HN's Algolia search, per-keyword, search_by_date, no points cutoff,
    7-day window. 0 results on quiet days is often accurate for niche
    topics — see previous pass notes.
    """
    saved = 0
    cap = SOURCE_CAPS["hn"]

    raw_terms = [topic] + keywords
    search_terms = []
    for t in raw_terms:
        t = t.strip()
        if t and len(t) > 2 and t.lower() not in [s.lower() for s in search_terms]:
            search_terms.append(t)

    seven_days_ago = int((datetime.utcnow() - timedelta(days=7)).timestamp())

    for term in search_terms:
        if saved >= cap:
            break
        try:
            url = "https://hn.algolia.com/api/v1/search_by_date"
            params = {
                "query": term,
                "tags": "story",
                "numericFilters": f"created_at_i>{seven_days_ago}",
                "hitsPerPage": 20,
            }
            response = httpx.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            hits = data.get("hits", [])

            print(f"  HN/'{term}': {len(hits)} hits (total available: {data.get('nbHits', 0)})")

            for hit in hits:
                if saved >= cap:
                    break
                hn_url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit['objectID']}"
                if _save(
                    source="hn",
                    title=f"[HN] {hit.get('title', '')}",
                    url=hn_url,
                    body=hit.get("story_text", "")[:500] if hit.get("story_text") else "",
                    score=hit.get("points", 0) or 0,
                    topic=topic,
                    raw={"hn_id": hit["objectID"], "author": hit.get("author"),
                         "num_comments": hit.get("num_comments", 0),
                         "matched_term": term},
                    competitors=competitors,
                ):
                    saved += 1

            time.sleep(1)
        except Exception as e:
            print(f"  HN/{term}: {e}")

    print(f" Hacker News: saved {saved} new signals")
    return saved


# ── RSS SCRAPER ────────────────────────────────────────────────────────────────

RSS_FEEDS = [
    "https://techcrunch.com/feed/",
    "https://www.wired.com/feed/rss",
    "https://feeds.feedburner.com/venturebeat/SZYF",
    "https://www.theverge.com/rss/index.xml",
    "https://hnrss.org/frontpage",
]

def rss_scraper(topic: str, keywords: list[str], competitors: list[str]) -> int:
    """
    Title-word + 2-keyword match, per-feed cap of 3, plus overall
    SOURCE_CAPS["rss"] cap. "Less than before" is the expected
    backlog-then-trickle dedup curve.
    """
    saved = 0
    cap = SOURCE_CAPS["rss"]

    topic_words = [w.lower() for w in topic.split() if len(w) > 3]
    specific_keywords = [k.lower() for k in keywords if len(k) > 3]

    PER_FEED_LIMIT = 10

    for feed_url in RSS_FEEDS:
        if saved >= cap:
            break
        try:
            feed = feedparser.parse(feed_url)
            feed_saved = 0

            for entry in feed.entries[:PER_FEED_LIMIT]:
                if saved >= cap or feed_saved >= 5:
                    break

                title   = entry.get("title", "")
                summary = entry.get("summary", "")[:500]
                link    = entry.get("link", "")

                title_lower = title.lower()
                combined    = (title_lower + " " + summary.lower())
                kw_matches = sum(1 for k in specific_keywords if k in combined)
                comp_match = any(c.lower() in combined for c in competitors) if competitors else False
                if kw_matches < 1 and not comp_match:
                    continue
                if _save(
                    source="rss",
                    title=f"[News] {title}",
                    url=link,
                    body=summary,
                    score=0,
                    topic=topic,
                    raw={"feed": feed_url, "published": entry.get("published", "")},
                    competitors=competitors,
                ):
                    saved += 1
                    feed_saved += 1

            print(f"  RSS/{feed_url}: {feed_saved} saved")

        except Exception as e:
            print(f"  RSS/{feed_url}: {e}")

    print(f" RSS: saved {saved} new signals")
    return saved


# ── NEWSAPI SCRAPER ────────────────────────────────────────────────────────────

def news_scraper(topic: str, keywords: list[str], competitors: list[str]) -> int:
    """
    NewsAPI /everything, OR'd keywords, 7-day window, sorted by most
    recent, hard-capped per cycle (SOURCE_CAPS["news"]) — this cap was
    the actual fix for "too much".
    """
    if not settings.news_api_key:
        print("NewsAPI: no key, skipping")
        return 0

    terms = []
    for k in keywords:
        k = k.strip()
        if not k:
            continue
        if " " in k:
            terms.append(f'"{k}"')
        else:
            terms.append(k)

    if not terms:
        terms = [topic]

    query = " OR ".join(terms[:5])
    from_date = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%S")
    cap = SOURCE_CAPS["news"]

    try:
        url = "https://newsapi.org/v2/everything"
        params = {
            "q": query,
            "from": from_date,
            "sortBy": "publishedAt",
            "language": "en",
            "pageSize": 20,
            "apiKey": settings.news_api_key,
        }
        response = httpx.get(url, params=params, timeout=10)
        data = response.json()

        if data.get("status") != "ok":
            print(f" NewsAPI error: code={data.get('code')} message={data.get('message')}")
            return 0

        print(f"  NewsAPI query='{query}': totalResults={data.get('totalResults')}, "
              f"returned={len(data.get('articles', []))}")

        response.raise_for_status()

        saved = 0
        for article in data.get("articles", []):
            if saved >= cap:
                break
            if not article.get("title") or article.get("title") == "[Removed]":
                continue
            if _save(
                source="news",
                title=f"[News] {article['title']}",
                url=article["url"],
                body=article.get("description", "")[:500] if article.get("description") else "",
                score=0,
                topic=topic,
                raw={"source": article["source"]["name"],
                     "publishedAt": article["publishedAt"]},
                competitors=competitors,
            ):
                saved += 1

        print(f" NewsAPI: saved {saved} new signals")
        return saved

    except Exception as e:
        print(f" NewsAPI: {e}")
        return 0


# ── MASTER COLLECT FUNCTION ────────────────────────────────────────────────────
def collect_all_signals() -> int:
    """
    Called by the agent loop every N minutes.
    Reads the user's profile, runs all scrapers, returns total saved.
    """
    profile = get_profile()
    topic = profile.get("topic") or settings.default_topic
    keywords = profile.get("keywords") or ["AI", "LLM"]
    competitors = profile.get("competitors") or []

    print(f"\n Collecting signals for: '{topic}' | keywords: {keywords}")

    results = {
        "devto":  devto_scraper(topic, keywords, competitors),
        "github": github_scraper(topic, keywords, competitors),
        "hn":     hn_scraper(topic, keywords, competitors),
        "rss":    rss_scraper(topic, keywords, competitors),
        "news":   news_scraper(topic, keywords, competitors),
    }

    total = sum(results.values())
    print(f" Per-source breakdown: {results}")
    print(f" Total new signals collected: {total}\n")
    return total