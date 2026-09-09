import feedparser
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass
from email.utils import parsedate_to_datetime

@dataclass
class NewsItem:
    title: str
    url: str
    description: str
    published: str
    source: str

def _parse_date(entry) -> datetime | None:
    for field in ("published", "updated"):
        val = getattr(entry, field, None)
        if val:
            try:
                return parsedate_to_datetime(val).astimezone(timezone.utc)
            except Exception:
                pass
    if hasattr(entry, "published_parsed") and entry.published_parsed:
        import time
        return datetime(*entry.published_parsed[:6], tzinfo=timezone.utc)
    return None

def _matches_filter_tags(entry, filter_tags: list[str]) -> bool:
    if not filter_tags:
        return True
    entry_tags = [t.get("term", "") for t in entry.get("tags", [])]
    entry_tags_str = " ".join(entry_tags).upper()
    return any(ft.upper() in entry_tags_str for ft in filter_tags)

def fetch_news(sources: list[dict], max_items: int = 10) -> list[NewsItem]:
    since = datetime.now(timezone.utc) - timedelta(hours=48)
    items: list[NewsItem] = []

    for src in sources:
        try:
            feed = feedparser.parse(src["rss"])
        except Exception as e:
            print(f"[RSS Error] {src['name']}: {e}")
            continue

        filter_tags = src.get("filter_tags", [])

        for entry in feed.entries:
            dt = _parse_date(entry)
            if dt and dt < since:
                continue

            if not _matches_filter_tags(entry, filter_tags):
                continue

            title = getattr(entry, "title", "").strip()
            url = getattr(entry, "link", "").strip()
            desc = getattr(entry, "summary", "") or getattr(entry, "description", "")
            # HTMLタグ除去（簡易）
            import re
            desc = re.sub(r"<[^>]+>", "", desc).strip()[:200]
            published = dt.strftime("%Y-%m-%d %H:%M") if dt else ""

            if title and url:
                items.append(NewsItem(
                    title=title,
                    url=url,
                    description=desc,
                    published=published,
                    source=src["name"],
                ))

    # 新しい順にソート
    items.sort(key=lambda x: x.published, reverse=True)
    return items[:max_items]
