import smtplib
import ssl
import logging
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Dict, Any, Optional

try:
    import markdown
    HAS_MARKDOWN = True
except ImportError:
    HAS_MARKDOWN = False

from config.settings import (
    GMAIL_USER,
    GMAIL_APP_PASSWORD,
    RECIPIENT_EMAIL,
    SMTP_HOST,
    SMTP_PORT,
    ASPIRANT_NAME,
    TARGET_EXAM,
    TARGET_TIMEZONE,
    BASE_DIR
)
from src.utils import format_ist_timestamp

logger = logging.getLogger(__name__)

EMAIL_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>UPSC 300-Day Daily Mentor</title>
  <style>
    body {{
      margin: 0;
      padding: 0;
      background-color: #0f172a;
      font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
      color: #334155;
      line-height: 1.6;
    }}
    .wrapper {{
      width: 100%;
      table-layout: fixed;
      background-color: #0f172a;
      padding: 30px 10px;
    }}
    .main-card {{
      max-width: 680px;
      margin: 0 auto;
      background-color: #ffffff;
      border-radius: 12px;
      overflow: hidden;
      box-shadow: 0 10px 25px rgba(0, 0, 0, 0.3);
    }}
    .header {{
      background: linear-gradient(135deg, #064e3b 0%, #065f46 50%, #047857 100%);
      padding: 30px 25px;
      color: #ffffff;
      text-align: center;
    }}
    .header h1 {{
      margin: 0 0 8px 0;
      font-size: 24px;
      font-weight: 800;
      letter-spacing: -0.5px;
      color: #ecfdf5;
    }}
    .header .subtitle {{
      margin: 0;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 1.5px;
      color: #a7f3d0;
      font-weight: 600;
    }}
    .badge-bar {{
      display: flex;
      justify-content: space-around;
      background-color: #f8fafc;
      border-bottom: 1px solid #e2e8f0;
      padding: 14px 15px;
      text-align: center;
    }}
    .badge-item {{
      flex: 1;
      padding: 0 8px;
    }}
    .badge-label {{
      font-size: 10px;
      text-transform: uppercase;
      color: #64748b;
      font-weight: 700;
      letter-spacing: 0.5px;
      margin-bottom: 2px;
    }}
    .badge-val {{
      font-size: 14px;
      font-weight: 800;
      color: #065f46;
    }}
    .content-area {{
      padding: 30px 28px;
      color: #1e293b;
    }}
    .drive-banner {{
      background-color: #f0fdf4;
      border: 1px solid #bbf7d0;
      border-left: 4px solid #16a34a;
      border-radius: 8px;
      padding: 16px 20px;
      margin: 20px 0 30px 0;
    }}
    .drive-banner h3 {{
      margin: 0 0 6px 0;
      color: #166534;
      font-size: 15px;
      font-weight: 700;
    }}
    .drive-banner p {{
      margin: 0 0 12px 0;
      font-size: 13px;
      color: #14532d;
    }}
    .drive-btn {{
      display: inline-block;
      background-color: #16a34a;
      color: #ffffff !important;
      text-decoration: none;
      font-size: 13px;
      font-weight: 700;
      padding: 9px 18px;
      border-radius: 6px;
      box-shadow: 0 2px 4px rgba(22, 163, 74, 0.25);
    }}
    .markdown-body h1, .markdown-body h2, .markdown-body h3 {{
      color: #0f172a;
      margin-top: 24px;
      margin-bottom: 10px;
      font-weight: 800;
      border-bottom: 1px solid #f1f5f9;
      padding-bottom: 6px;
    }}
    .markdown-body h1 {{ font-size: 20px; }}
    .markdown-body h2 {{ font-size: 17px; }}
    .markdown-body h3 {{ font-size: 15px; }}
    .markdown-body p, .markdown-body li {{
      font-size: 14px;
      color: #334155;
      line-height: 1.65;
    }}
    .markdown-body ul, .markdown-body ol {{
      padding-left: 20px;
      margin-bottom: 16px;
    }}
    .markdown-body blockquote {{
      border-left: 4px solid #059669;
      background-color: #f8fafc;
      margin: 16px 0;
      padding: 10px 16px;
      color: #475569;
      font-style: italic;
    }}
    .markdown-body code {{
      background-color: #f1f5f9;
      padding: 2px 6px;
      border-radius: 4px;
      font-size: 12px;
      font-family: monospace;
      color: #0f766e;
    }}
    .footer {{
      background-color: #f8fafc;
      border-top: 1px solid #e2e8f0;
      padding: 20px;
      text-align: center;
      font-size: 12px;
      color: #64748b;
    }}
    .footer strong {{
      color: #065f46;
    }}
  </style>
</head>
<body>
  <div class="wrapper">
    <div class="main-card">
      <div class="header">
        <div class="subtitle">{target_exam} &bull; {formatted_date}</div>
        <h1>{phase_title}</h1>
        <div style="font-size: 13px; opacity: 0.9;">Target Candidate: <strong>{aspirant_name}</strong></div>
      </div>

      <div class="badge-bar">
        <div class="badge-item">
          <div class="badge-label">300-Day Plan</div>
          <div class="badge-val">Day {day_number}/{total_days}</div>
        </div>
        <div class="badge-item">
          <div class="badge-label">Cycle Stage</div>
          <div class="badge-val">{cycle_badge}</div>
        </div>
        <div class="badge-item">
          <div class="badge-label">Active Streak</div>
          <div class="badge-val">🔥 {streak} Days</div>
        </div>
        <div class="badge-item">
          <div class="badge-label">Plan Progress</div>
          <div class="badge-val">📈 {progress_pct}%</div>
        </div>
      </div>

      <div class="content-area">
        <div class="drive-banner">
          <h3>📚 Google Drive UPSC Library Assigned Reading</h3>
          <p><strong>Primary Book:</strong> {book_name}<br><strong>Chapter / Topic:</strong> {chapter_name}</p>
          <a href="{drive_link}" target="_blank" class="drive-btn">📂 Open Google Drive Books Folder</a>
        </div>

        <div class="markdown-body">
          {body_html}
        </div>
      </div>

      <div class="footer">
        <p><strong>UPSC Civil Services 300-Day AI Mentor &amp; Skill Coach</strong><br>
        💬 <em>Chat anytime with your Mentor on Telegram (<strong>@Mithran_ifs_mentor_bot</strong>) or reply to this email!</em><br>
        Powered by Google Gemini &amp; Vercel Cloud &bull; 5:00 AM IST Daily Schedule.<br>
        <em>"Discipline and daily skill building turn UPSC preparation into assured mastery."</em></p>
      </div>
    </div>
  </div>
</body>
</html>
"""

class EmailService:
    """Builds and delivers HTML email briefings via SMTP."""

    def __init__(self):
        self.user = GMAIL_USER.strip()
        self.password = GMAIL_APP_PASSWORD.replace(" ", "").strip()
        self.recipient = RECIPIENT_EMAIL.strip() or self.user
        self.host = SMTP_HOST
        self.port = SMTP_PORT

    def send_daily_email(
        self,
        subject: str,
        content_markdown: str,
        plan: Dict[str, Any],
        drive_info: Dict[str, str],
        progress: Dict[str, Any],
        in_reply_to: Optional[str] = None,
        references: Optional[str] = None,
        save_preview: bool = True,
    ) -> bool:
        """Renders HTML email and sends to the aspirant."""
        if HAS_MARKDOWN:
            body_html = markdown.markdown(
                content_markdown,
                extensions=["extra", "sane_lists", "nl2br", "tables"]
            )
        else:
            import html
            safe_text = html.escape(content_markdown)
            body_html = f"<pre style='white-space: pre-wrap; font-family: inherit;'>{safe_text}</pre>"

        cycle_day = plan.get("cycle_day", 1)
        if cycle_day == 1:
            cycle_badge = "Day 1 (Learn)"
        elif cycle_day == 2:
            cycle_badge = "Day 2 (Learn)"
        else:
            cycle_badge = "Day 3 (TEST DAY)"

        rendered_html = EMAIL_TEMPLATE.format(
            target_exam=TARGET_EXAM,
            formatted_date=format_ist_timestamp(),
            phase_title=plan.get("phase_title", "Daily Masterclass"),
            aspirant_name=ASPIRANT_NAME,
            day_number=progress.get("day_number", 1),
            total_days=progress.get("total_days", 300),
            cycle_badge=cycle_badge,
            streak=progress.get("streak", 0),
            progress_pct=progress.get("percentage", 0.0),
            book_name=drive_info.get("book_name", "UPSC Reference Library"),
            chapter_name=drive_info.get("chapter", "Current Assigned Reading"),
            drive_link=drive_info.get("drive_link", "https://drive.google.com"),
            body_html=body_html
        )

        # Save copy of latest email locally for inspection
        if save_preview:
            try:
                latest_file = BASE_DIR / "data" / "latest_email.html"
                latest_file.parent.mkdir(parents=True, exist_ok=True)
                with open(latest_file, "w", encoding="utf-8") as f:
                    f.write(rendered_html)
                logger.info(f"Saved local preview to {latest_file}")
            except OSError:
                pass

        # Check SMTP configuration
        diag_file = BASE_DIR / "data" / "run_diagnostics.txt"
        def append_diag(m):
            try:
                with open(diag_file, "a", encoding="utf-8") as df:
                    df.write(f"[SMTP DIAG] {m}\n")
            except Exception:
                pass

        if not self.user or not self.password:
            msg = f"GMAIL_USER ('{self.user}') or GMAIL_APP_PASSWORD (len={len(self.password)}) is empty. Skipping SMTP."
            logger.warning(msg)
            append_diag(msg)
            return False

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = f"IFS AI Mentor <{self.user}>"
            msg["To"] = self.recipient
            msg["Reply-To"] = self.user
            if in_reply_to:
                msg["In-Reply-To"] = in_reply_to
            if references:
                msg["References"] = references

            # Plaintext fallback
            plain_text = f"{subject}\n\nCandidate: {ASPIRANT_NAME}\nCycle: {cycle_badge}\n\n{content_markdown}"
            msg.attach(MIMEText(plain_text, "plain", "utf-8"))
            msg.attach(MIMEText(rendered_html, "html", "utf-8"))

            context = ssl.create_default_context()
            sent_ok = False
            # Try port 587 with EHLO + STARTTLS first (standard for Gmail)
            try:
                append_diag(f"Connecting to {self.host}:587 (STARTTLS) for {self.user}...")
                with smtplib.SMTP(self.host, 587, timeout=30) as server:
                    server.ehlo()
                    server.starttls(context=context)
                    server.ehlo()
                    server.login(self.user, self.password)
                    server.sendmail(self.user, self.recipient, msg.as_string())
                    server.quit()
                sent_ok = True
                append_diag("Successfully delivered email via STARTTLS (port 587)!")
                logger.info(f"Successfully delivered email via STARTTLS (port 587) to {self.recipient}!")
            except Exception as e_587:
                append_diag(f"Port 587 attempt failed: {e_587}. Trying port 465 (SMTP_SSL)...")
                logger.warning(f"Port 587 attempt failed: {e_587}. Attempting port 465 (SMTP_SSL)...")
                try:
                    with smtplib.SMTP_SSL(self.host, 465, context=context, timeout=30) as server:
                        server.ehlo()
                        server.login(self.user, self.password)
                        server.sendmail(self.user, self.recipient, msg.as_string())
                        server.quit()
                    sent_ok = True
                    append_diag("Successfully delivered email via SMTP_SSL (port 465)!")
                    logger.info(f"Successfully delivered email via SMTP_SSL (port 465) to {self.recipient}!")
                except Exception as e_465:
                    append_diag(f"Port 465 attempt also failed: {e_465}")
                    logger.error(f"Port 465 attempt also failed: {e_465}")

            return sent_ok
        except Exception as e:
            append_diag(f"SMTP dispatch fatal error: {e}")
            logger.error(f"Failed to dispatch email via SMTP: {e}")
            return False
