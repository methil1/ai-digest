import asyncio
import aiohttp
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass
from xml.etree import ElementTree as ET

ARXIV_API = "https://export.arxiv.org/api/query"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}

@dataclass
class Paper:
    title: str
    abstract: str
    url: str
    authors: list[str]
    published: str
    source: str = "arXiv"

async def fetch_papers(categories: list[str], max_items: int = 10) -> list[Paper]:
    query = " OR ".join(f"cat:{c}" for c in categories)
    params = {
        "search_query": query,
        "start": 0,
        "max_results": max_items * 4,  # フィルタ後に絞るため多めに取得
        "sortBy": "submittedDate",
        "sortOrder": "descending",
    }

    since = datetime.now(timezone.utc) - timedelta(hours=72)  # 3日分まで遡る

    async with aiohttp.ClientSession() as session:
        async with session.get(ARXIV_API, params=params, timeout=aiohttp.ClientTimeout(total=30)) as resp:
            resp.raise_for_status()
            xml = await resp.text()

    root = ET.fromstring(xml)
    papers = []

    for entry in root.findall("atom:entry", NS):
        published_str = (entry.findtext("atom:published", "", NS) or "").strip()
        try:
            published_dt = datetime.fromisoformat(published_str.replace("Z", "+00:00"))
        except ValueError:
            continue

        if published_dt < since:
            continue

        title = (entry.findtext("atom:title", "", NS) or "").replace("\n", " ").strip()
        abstract = (entry.findtext("atom:summary", "", NS) or "").replace("\n", " ").strip()
        url = (entry.findtext("atom:id", "", NS) or "").strip()
        authors = [
            a.findtext("atom:name", "", NS) or ""
            for a in entry.findall("atom:author", NS)
        ][:3]

        papers.append(Paper(
            title=title,
            abstract=abstract[:400] + ("..." if len(abstract) > 400 else ""),
            url=url,
            authors=authors,
            published=published_dt.strftime("%Y-%m-%d"),
        ))

        if len(papers) >= max_items:
            break

    return papers
