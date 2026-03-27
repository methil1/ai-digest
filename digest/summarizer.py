import json
import aiohttp
from .arxiv_client import Paper
from .news_client import NewsItem


async def _call_ollama(base_url: str, model: str, prompt: str, timeout: int) -> str:
    payload = {"model": model, "prompt": prompt, "stream": False}
    async with aiohttp.ClientSession() as session:
        async with session.post(
            f"{base_url}/api/generate",
            json=payload,
            timeout=aiohttp.ClientTimeout(total=timeout),
        ) as resp:
            resp.raise_for_status()
            data = await resp.json(content_type=None, encoding="utf-8")
            return data.get("response", "").strip()


async def translate_papers(
    papers: list[Paper],
    base_url: str,
    model: str,
    timeout: int = 180,
) -> list[Paper]:
    """arXiv論文のタイトルと要旨をまとめてOllamaで日本語化する"""
    if not papers:
        return papers

    items = "\n".join(
        f'[{i}] TITLE: {p.title}\nABSTRACT: {p.abstract}'
        for i, p in enumerate(papers)
    )

    prompt = f"""以下の英語論文リストのタイトルと要旨を、すべて自然な日本語に翻訳してください。
JSON配列で出力してください。各要素は {{"title": "日本語タイトル", "abstract": "日本語要旨"}} の形式です。
余計な説明や```jsonブロックは不要です。JSON配列のみ出力してください。

{items}
"""

    try:
        raw = await _call_ollama(base_url, model, prompt, timeout)
        # JSON部分だけ抽出
        start = raw.find("[")
        end = raw.rfind("]") + 1
        if start == -1 or end == 0:
            return papers
        translated = json.loads(raw[start:end])
        result = []
        for i, p in enumerate(papers):
            if i < len(translated):
                t = translated[i]
                result.append(Paper(
                    title=t.get("title", p.title),
                    abstract=t.get("abstract", p.abstract),
                    url=p.url,
                    authors=p.authors,
                    published=p.published,
                ))
            else:
                result.append(p)
        return result
    except Exception:
        return papers  # 翻訳失敗時はそのまま返す


async def summarize(
    papers: list[Paper],
    news: list[NewsItem],
    base_url: str,
    model: str,
    timeout: int = 120,
) -> str:
    """Ollama でAIトレンドの日本語まとめを生成する"""

    papers_text = "\n".join(
        f"- [{p.published}] {p.title} ({', '.join(p.authors)})\n  概要: {p.abstract}"
        for p in papers
    ) or "（論文なし）"

    news_text = "\n".join(
        f"- [{n.published}] 【{n.source}】{n.title}\n  {n.description}"
        for n in news
    ) or "（記事なし）"

    prompt = f"""あなたはAI研究者向けの日次ニュースレターのキュレーターです。
以下の情報を元に、本日のAIトレンドを日本語で簡潔にまとめてください。

## 本日のarXiv論文
{papers_text}

## 本日の国内AIニュース
{news_text}

---
以下の形式でまとめてください：

## 本日のAIトレンドまとめ

### 注目論文
（上記論文から特に重要なものを2〜3件、1〜2文で説明）

### 国内AIニュース注目
（上記ニュースから特に重要なものを2〜3件、1〜2文で説明）

### 今日のポイント
（全体を通じた今日のAIトレンドの一言まとめ）
"""

    try:
        return await _call_ollama(base_url, model, prompt, timeout)
    except aiohttp.ClientConnectorError:
        return "（Ollamaが起動していないため要約をスキップしました。`ollama serve` を実行してください）"
    except Exception as e:
        return f"（要約生成エラー: {e}）"
