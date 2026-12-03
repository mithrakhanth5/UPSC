import os
import json
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.settings import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GOOGLE_DRIVE_FOLDER_URL,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
)
from src.scheduler import CycleScheduler
from src.drive_manager import DriveManager
from src.mentor import IFSMentor
from src.email_service import EmailService
from src.telegram_mentor import TelegramMentorBot
from src.utils import format_ist_timestamp


def is_authorized(headers, path: str) -> bool:
    cron_secret = os.getenv("CRON_SECRET", "").strip()
    if not cron_secret:
        return True
    auth_header = (headers.get("Authorization") or "").strip()
    if auth_header == f"Bearer {cron_secret}":
        return True
    query = parse_qs(urlparse(path).query)
    if query.get("key", [""])[0] == cron_secret:
        return True
    return False


def execute_daily_dispatch(force_test: bool = False) -> dict:
    """Generates and dispatches today's UPSC IFS briefing via Email and Telegram."""
    scheduler = CycleScheduler(use_calendar=True)
    if force_test:
        scheduler.state["cycle_day"] = 3

    plan = scheduler.get_current_plan()
    progress = scheduler.get_progress_summary()
    drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)
    primary_topic = plan["primary_topic"]
    drive_info = drive_mgr.format_book_reference(
        target_book=primary_topic.get("target_book", "UPSC IFS Reference Library"),
        target_chapter=primary_topic.get("target_chapter", "Assigned Reading"),
    )

    mentor = IFSMentor(api_key=GEMINI_API_KEY, model_name=GEMINI_MODEL)
    is_test_day = plan.get("is_test_day", False)
    cycle_day = plan.get("cycle_day", 1)

    day_num = progress.get("day_number", 1)
    total_days = progress.get("total_days", 300)

    if is_test_day:
        subject = f"🎯 [UPSC Day {day_num}/{total_days} TEST] {primary_topic.get('topic')} & {plan['paired_topic'].get('topic')}"
        content_markdown = mentor.generate_practice_test(plan, drive_info, progress)
    else:
        subject = f"🏛️ [UPSC Day {day_num}/{total_days}] {primary_topic.get('topic')} + Skill: {primary_topic.get('skill_focus', 'Mastery')}"
        content_markdown = mentor.generate_daily_lesson(plan, drive_info, progress)

    email_svc = EmailService()
    email_sent = email_svc.send_daily_email(
        subject=subject,
        content_markdown=content_markdown,
        plan=plan,
        drive_info=drive_info,
        progress=progress,
        save_preview=False,
    )

    tg_bot = TelegramMentorBot(token=TELEGRAM_BOT_TOKEN, chat_id=TELEGRAM_CHAT_ID)
    telegram_sent = tg_bot.send_morning_briefing(
        subject=subject,
        content_markdown=content_markdown,
        plan=plan,
        drive_info=drive_info,
        progress=progress,
    )

    return {
        "ok": True,
        "timestamp_ist": format_ist_timestamp(),
        "cycle_day": cycle_day,
        "topic": primary_topic.get("topic"),
        "email_sent": email_sent,
        "telegram_sent": telegram_sent,
    }


class handler(BaseHTTPRequestHandler):
    """Vercel Serverless endpoint for automated 05:00 AM IST daily briefing."""

    def do_GET(self):
        if not is_authorized(self.headers, self.path):
            self.send_response(401)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":false,"error":"Unauthorized"}')
            return

        try:
            query = parse_qs(urlparse(self.path).query)
            force_test = query.get("force_test", ["0"])[0] == "1"
            result = execute_daily_dispatch(force_test=force_test)
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode("utf-8"))
        except Exception as e:
            self.send_response(500)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode("utf-8"))

    def do_POST(self):
        self.do_GET()
