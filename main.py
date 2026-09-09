import sys
import asyncio
import argparse
import os
import yaml
from pathlib import Path

# Windowsコンソールの文字化け対策
if sys.stdout.encoding != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
from dotenv import load_dotenv

from digest.arxiv_client import fetch_papers
from digest.news_client import fetch_news
from digest.summarizer import summarize, translate_papers
from digest.mailer import build_html, send_email
from digest.storage import init_db, is_sent, mark_sent
from digest.notebooklm_client import add_to_notebooklm
from digest.note_writer import generate_note_article, save_article

load_dotenv()
CONFIG_PATH = Path(__file__).parent / "config.yaml"


def load_config() -> dict:
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


async def run(dry_run: bool = False, no_summary: bool = False, notebooklm: bool = False, note: bool = False):
    config = load_config()
    await init_db()

    # --- 論文取得 ---
    print("arXiv 論文を取得中...")
    papers = await fetch_papers(
        categories=config["arxiv"]["categories"],
        max_items=config["arxiv"]["max_items"],
    )
    # 未送信のみ
    new_papers = [p for p in papers if not await is_sent(p.url)]
    print(f"  -> {len(new_papers)}件（新規）/ {len(papers)}件（取得）")

    # --- ニュース取得 ---
    print("ニュースRSSを取得中...")
    news_items = fetch_news(
        sources=config["news"]["sources"],
        max_items=config["news"]["max_items"],
    )
    new_news = [n for n in news_items if not await is_sent(n.url)]
    print(f"  -> {len(new_news)}件（新規）/ {len(news_items)}件（取得）")

    if not new_papers and not new_news:
        print("新規アイテムなし。終了します。")
        return

    # --- 論文タイトル・要旨を日本語化 ---
    if not no_summary and new_papers:
        print(f"Ollama ({config['ollama']['model']}) で論文を日本語化中...")
        new_papers = await translate_papers(
            papers=new_papers,
            base_url=config["ollama"]["base_url"],
            model=config["ollama"]["model"],
            timeout=config["ollama"].get("translate_timeout", 300),
        )
        print("日本語化完了")

    # --- AI要約 ---
    summary_text = ""
    if not no_summary:
        print(f"Ollama ({config['ollama']['model']}) で要約生成中...")
        summary_text = await summarize(
            papers=new_papers,
            news=new_news,
            base_url=config["ollama"]["base_url"],
            model=config["ollama"]["model"],
            timeout=config["ollama"]["timeout"],
        )
        print("要約生成完了")

    # --- HTML生成 ---
    html = build_html(new_papers, new_news, summary_text)

    if dry_run:
        print("\n" + "=" * 60)
        print("【DRY RUN】メールは送信しません。内容プレビュー:")
        print("=" * 60)
        # テキスト版を簡易表示
        for p in new_papers:
            print(f"[論文] {p.title}")
        for n in new_news:
            print(f"[ニュース] {n.source}: {n.title}")
        if summary_text:
            print("\n--- AI要約 ---")
            print(summary_text)
        print("=" * 60)

        # --- Note記事プレビュー（dry-run） ---
        if note:
            print("\nNote記事を生成中...")
            article = await generate_note_article(
                new_papers, new_news, summary_text,
                base_url=config["ollama"]["base_url"],
                model=config["ollama"]["model"],
                timeout=config["ollama"].get("translate_timeout", 300),
            )
            print("\n" + "=" * 60)
            print("【DRY RUN】Note記事プレビュー:")
            print("=" * 60)
            print(article)
            print("=" * 60)
        return

    # --- メール送信 ---
    gmail_addr = os.getenv("GMAIL_ADDRESS")
    gmail_pass = os.getenv("GMAIL_APP_PASSWORD")
    if not gmail_addr or not gmail_pass:
        print("エラー: .env に GMAIL_ADDRESS / GMAIL_APP_PASSWORD を設定してください")
        return

    print(f"メール送信中 -> {gmail_addr}")
    send_email(
        html=html,
        from_addr=gmail_addr,
        to_addr=gmail_addr,
        app_password=gmail_pass,
        smtp_host=config["email"]["smtp_host"],
        smtp_port=config["email"]["smtp_port"],
    )
    print("送信完了")

    # --- 送信済み記録 ---
    for p in new_papers:
        await mark_sent(p.url, p.title, "arxiv")
    for n in new_news:
        await mark_sent(n.url, n.title, n.source)
    print(f"DB記録: 論文{len(new_papers)}件 + ニュース{len(new_news)}件")

    # --- Note記事生成 ---
    if note:
        print("Note記事を生成中...")
        article = await generate_note_article(
            new_papers, new_news, summary_text,
            base_url=config["ollama"]["base_url"],
            model=config["ollama"]["model"],
            timeout=config["ollama"].get("translate_timeout", 300),
        )
        output_dir = config.get("note", {}).get("output_dir", "articles")
        output_dir = str(Path(__file__).parent / output_dir)
        saved_path = save_article(article, output_dir)
        print(f"Note記事保存完了: {saved_path}")

    # --- NotebookLM ---
    if notebooklm:
        all_urls = [p.url for p in new_papers] + [n.url for n in new_news]
        print(f"NotebookLM にURLを追加中（{len(all_urls)}件）...")
        await add_to_notebooklm(all_urls)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="AI Daily Digest")
    parser.add_argument("--dry-run", action="store_true", help="メール送信せずに内容を表示")
    parser.add_argument("--no-summary", action="store_true", help="Ollama要約をスキップ")
    parser.add_argument("--notebooklm", action="store_true", help="NotebookLMにURLを自動追加")
    parser.add_argument("--note", action="store_true", help="Note向け記事をMarkdownファイルに生成")
    args = parser.parse_args()

    asyncio.run(run(dry_run=args.dry_run, no_summary=args.no_summary, notebooklm=args.notebooklm, note=args.note))
