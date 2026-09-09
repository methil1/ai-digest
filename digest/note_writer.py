from datetime import date
from pathlib import Path
import aiohttp


async def generate_note_article(
    papers: list,
    news: list,
    summary_text: str,
    base_url: str,
    model: str,
    timeout: int = 300,
) -> str:
    """OllamaでNote向けAIトレンド記事を生成する。"""
    today = date.today()
    date_str = f"{today.year}/{today.month:02d}/{today.day:02d}"

    papers_text = "\n".join(
        f"- {p.title}\n  著者: {', '.join(p.authors[:3])}\n  概要: {p.abstract[:200]}\n  URL: {p.url}"
        for p in papers[:5]
    ) or "（論文なし）"

    news_text = "\n".join(
        f"- 【{n.source}】{n.title}\n  {n.description[:150]}\n  URL: {n.url}"
        for n in news[:5]
    ) or "（ニュースなし）"

    prompt = f"""あなたはAI技術に詳しいテックライターです。
以下のAI論文・ニュース情報をもとに、Note（日本のブログ）向けの読みやすい記事を日本語で書いてください。

【今日の日付】{date_str}

【arXiv論文（日本語）】
{papers_text}

【AIニュース】
{news_text}

【AIまとめ（参考）】
{summary_text or "（なし）"}

---

以下の構成でMarkdown記事を書いてください：

# （キャッチーなタイトル。例: 「【AIトレンド】{date_str}：○○が注目を集める」）

## はじめに
（2〜3文。今日のAI動向を簡潔に紹介）

## 注目論文ピックアップ
（重要な論文を2〜3本。各論文を100〜150字で解説。専門用語は噛み砕く。論文URLをMarkdownリンクで記載）

## 今日のAIニュース
（注目ニュースを3〜5件。各50〜100字で解説。URLをMarkdownリンクで記載）

## まとめ
（2〜3文。今日全体のトレンドをまとめ、読者へのメッセージ）

#AI #機械学習 #AIニュース #生成AI #テクノロジー

注意：
- 一般的なエンジニアや技術に興味がある人が読みやすいトーンで
- 絵文字を適度に使ってNoteらしい親しみやすさを出す
- URLはMarkdownリンク形式（例: [タイトル](URL)）で記載
"""

    try:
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
    except aiohttp.ClientConnectorError:
        return "（Ollamaが起動していないためNote記事生成をスキップしました。`ollama serve` を実行してください）"
    except Exception as e:
        return f"（Note記事生成エラー: {e}）"


def save_article(article: str, output_dir: str) -> Path:
    """記事をMarkdownファイルとして保存する。"""
    today = date.today()
    dir_path = Path(output_dir)
    dir_path.mkdir(parents=True, exist_ok=True)
    file_path = dir_path / f"{today.isoformat()}.md"
    file_path.write_text(article, encoding="utf-8")
    return file_path
