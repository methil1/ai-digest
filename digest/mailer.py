import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import date
from .arxiv_client import Paper
from .news_client import NewsItem


def build_html(papers: list[Paper], news: list[NewsItem], summary: str) -> str:
    d = date.today()
    today = f"{d.year}年{d.month}月{d.day}日"

    def paper_rows():
        if not papers:
            return "<p>本日の対象論文はありません。</p>"
        return "".join(f"""
        <tr>
          <td style="padding:10px 0;border-bottom:1px solid #eee;">
            <a href="{p.url}" style="color:#2563eb;font-weight:bold;text-decoration:none;">{p.title}</a><br>
            <span style="color:#888;font-size:12px;">{', '.join(p.authors)} &nbsp;|&nbsp; {p.published}</span><br>
            <span style="color:#555;font-size:13px;">{p.abstract}</span>
          </td>
        </tr>""" for p in papers)

    def news_rows():
        if not news:
            return "<p>本日の対象記事はありません。</p>"
        return "".join(f"""
        <tr>
          <td style="padding:10px 0;border-bottom:1px solid #eee;">
            <a href="{n.url}" style="color:#2563eb;font-weight:bold;text-decoration:none;">{n.title}</a><br>
            <span style="color:#888;font-size:12px;">{n.source} &nbsp;|&nbsp; {n.published}</span><br>
            <span style="color:#555;font-size:13px;">{n.description}</span>
          </td>
        </tr>""" for n in news)

    summary_html = summary.replace("\n", "<br>") if summary else ""

    return f"""<!DOCTYPE html>
<html lang="ja">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"></head>
<body style="margin:0;padding:0;background:#f5f5f0;font-family:'Hiragino Kaku Gothic ProN',Meiryo,sans-serif;">
  <div style="max-width:640px;margin:20px auto;background:#fff;border-radius:8px;overflow:hidden;box-shadow:0 2px 8px rgba(0,0,0,.08);">
    <!-- ヘッダー -->
    <div style="background:#1e40af;padding:24px 28px;">
      <div style="color:#93c5fd;font-size:12px;margin-bottom:4px;">AI Daily Digest</div>
      <div style="color:#fff;font-size:22px;font-weight:bold;">{today} のAIトレンド</div>
    </div>

    <!-- AI要約 -->
    <div style="padding:20px 28px;background:#eff6ff;border-bottom:1px solid #dbeafe;">
      <div style="color:#1e40af;font-weight:bold;font-size:13px;margin-bottom:10px;">AIまとめ（Ollama生成）</div>
      <div style="color:#374151;font-size:14px;line-height:1.7;">{summary_html}</div>
    </div>

    <!-- arXiv論文 -->
    <div style="padding:20px 28px 0;">
      <div style="color:#1e40af;font-weight:bold;font-size:15px;border-left:4px solid #1e40af;padding-left:10px;margin-bottom:12px;">
        arXiv 新着論文（{len(papers)}件）
      </div>
      <table width="100%" cellpadding="0" cellspacing="0">
        {paper_rows()}
      </table>
    </div>

    <!-- 国内ニュース -->
    <div style="padding:20px 28px 0;">
      <div style="color:#1e40af;font-weight:bold;font-size:15px;border-left:4px solid #1e40af;padding-left:10px;margin-bottom:12px;">
        国内AIニュース（{len(news)}件）
      </div>
      <table width="100%" cellpadding="0" cellspacing="0">
        {news_rows()}
      </table>
    </div>

    <!-- フッター -->
    <div style="padding:20px 28px;margin-top:20px;border-top:1px solid #eee;color:#aaa;font-size:12px;text-align:center;">
      AI Daily Digest &nbsp;|&nbsp; 配信停止はメールを削除してください
    </div>
  </div>
</body>
</html>"""


def send_email(
    html: str,
    from_addr: str,
    to_addr: str,
    app_password: str,
    smtp_host: str = "smtp.gmail.com",
    smtp_port: int = 587,
):
    d2 = date.today()
    today = f"{d2.year}/{d2.month:02d}/{d2.day:02d}"
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"【AI日次まとめ】{today} のAIトレンド"
    msg["From"] = from_addr
    msg["To"] = to_addr
    msg.attach(MIMEText(html, "html", "utf-8"))

    with smtplib.SMTP(smtp_host, smtp_port) as server:
        server.ehlo()
        server.starttls()
        server.login(from_addr, app_password)
        server.sendmail(from_addr, to_addr, msg.as_string())
