import asyncio
from datetime import date
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout

PROFILE_DIR = str(Path(__file__).parent.parent / "data" / "browser_profile")


async def add_to_notebooklm(urls: list[str]) -> bool:
    """NotebookLMに新しいノートブックを作成してURLをソースとして追加する。
    初回はGoogleログインが必要（ブラウザが開く）。2回目以降は自動。
    """
    today = date.today()
    notebook_title = f"AI Digest {today.year}/{today.month:02d}/{today.day:02d}"

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=PROFILE_DIR,
            headless=False,
            args=[
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-blink-features=AutomationControlled",
            ],
            ignore_default_args=["--enable-automation"],
            viewport={"width": 1280, "height": 900},
        )
        page = context.pages[0] if context.pages else await context.new_page()

        print("NotebookLM を開いています...")
        await page.goto("https://notebooklm.google.com/", wait_until="domcontentloaded")
        await page.wait_for_timeout(2000)

        # Googleログインが必要な場合
        if "accounts.google.com" in page.url:
            print("=" * 50)
            print("【初回ログインが必要です】")
            print("開いたブラウザでGoogleアカウントにログインしてください。")
            print("ログイン完了後、自動で続きを実行します。（5分以内）")
            print("=" * 50)
            try:
                await page.wait_for_url("**/notebooklm.google.com/**", timeout=300000)
                print("ログイン完了。NotebookLMに移動します...")
            except PlaywrightTimeout:
                print("タイムアウト: ログインが完了しませんでした")
                await context.close()
                return False

        # ログイン後のリダイレクト先に関わらず、NotebookLMトップに明示的に移動
        await page.goto("https://notebooklm.google.com/", wait_until="networkidle")
        await page.wait_for_timeout(3000)

        # 「新規作成」ボタンをクリック（クリック後にソース追加ダイアログが自動で開く）
        print(f"ノートブック「{notebook_title}」を作成中...")
        clicked = False
        for selector in [
            "[aria-label='ノートブックを新規作成']",
            "[aria-label='Create new notebook']",
            "button:has-text('新規作成')",
            "button:has-text('New notebook')",
        ]:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=5000):
                    await btn.click()
                    clicked = True
                    break
            except Exception:
                continue

        if not clicked:
            print(f"「新規作成」ボタンが見つかりません。URL: {page.url}")
            await context.close()
            return False

        # ダイアログが開くのを待つ（?addSource=true が付いたURLへ遷移）
        await page.wait_for_timeout(4000)

        # URLを追加
        added = 0
        for i, url in enumerate(urls):
            print(f"  ({i+1}/{len(urls)}) 追加中: {url[:60]}...")
            try:
                success = await _add_url_to_dialog(page, url, is_first=(i == 0))
                if success:
                    added += 1
                await page.wait_for_timeout(3000)
            except Exception as e:
                print(f"  [エラー] {e}")

        # ノートブックのタイトルを設定
        try:
            await _set_notebook_title(page, notebook_title)
        except Exception:
            pass

        print(f"NotebookLM: {added}/{len(urls)} 件のURLを追加しました")
        await page.wait_for_timeout(2000)
        await context.close()

    return added > 0


async def _add_url_to_dialog(page, url: str, is_first: bool = False) -> bool:
    """ソース追加ダイアログにURLを1件追加する"""

    # 2件目以降は「ソースを追加」ボタンを押してダイアログを開く
    if not is_first:
        for selector in [
            "[aria-label='ソースを追加']",
            "[aria-label='Add source']",
            "button:has-text('ソースを追加')",
        ]:
            try:
                btn = page.locator(selector).first
                if await btn.is_visible(timeout=5000):
                    await btn.click()
                    await page.wait_for_timeout(2000)
                    break
            except Exception:
                continue

    # ダイアログ内の「ウェブサイト」タブをクリック
    for selector in [
        ".cdk-overlay-container button:has-text('ウェブサイト')",
        ".cdk-overlay-container button:has-text('Website')",
    ]:
        try:
            btn = page.locator(selector).first
            if await btn.is_visible(timeout=5000):
                await btn.click()
                await page.wait_for_timeout(1000)
                break
        except Exception:
            continue

    # URL入力欄を探して入力
    url_filled = False
    for selector in [
        "[aria-label='URL を入力']",
        "[aria-label='Enter URL']",
        "[placeholder='リンクを貼り付け']",
        "[placeholder='Paste link']",
    ]:
        try:
            inp = page.locator(selector).first
            if await inp.is_visible(timeout=3000):
                await inp.fill(url)
                url_filled = True
                await page.wait_for_timeout(300)
                break
        except Exception:
            continue

    if not url_filled:
        print(f"  URL入力欄が見つかりません")
        return False

    # 「挿入」または「Insert」ボタンをクリック
    for selector in [
        ".cdk-overlay-container button:has-text('挿入')",
        ".cdk-overlay-container button:has-text('Insert')",
        ".cdk-overlay-container button[type='submit']",
    ]:
        try:
            btn = page.locator(selector).first
            if await btn.is_visible(timeout=3000):
                await btn.click()
                print(f"  [追加完了]")
                return True
        except Exception:
            continue

    return False


async def _set_notebook_title(page, title: str):
    """ノートブックのタイトルを設定する"""
    for selector in [
        "[aria-label='ノートブックのタイトルを編集']",
        "[aria-label='Edit notebook title']",
        ".title-input",
    ]:
        try:
            inp = page.locator(selector).first
            if await inp.is_visible(timeout=3000):
                await inp.triple_click()
                await inp.fill(title)
                await page.keyboard.press("Enter")
                print(f"  タイトル設定: {title}")
                return
        except Exception:
            continue
