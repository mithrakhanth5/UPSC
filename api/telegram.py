import json
import sys
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from http.server import BaseHTTPRequestHandler

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from config.settings import (
    TELEGRAM_BOT_TOKEN,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GOOGLE_DRIVE_FOLDER_URL,
)
from src.scheduler import CycleScheduler
from src.drive_manager import DriveManager
from src.mentor import IFSMentor
from src.telegram_mentor import TelegramMentorBot
from api.daily import is_authorized, execute_daily_dispatch


class handler(BaseHTTPRequestHandler):
    """Vercel Serverless Router for Telegram Webhook & Daily 05:00 AM IST Cron."""

    def do_GET(self):
        if self.path.startswith("/api/daily"):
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
            return

        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(
            json.dumps({
                "status": "ok",
                "service": "UPSC IFS AI Mentor Telegram Webhook & Daily Cron",
            }).encode("utf-8")
        )

    def do_POST(self):
        if self.path.startswith("/api/daily"):
            self.do_GET()
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_body = self.rfile.read(length) if length > 0 else b"{}"
            update = json.loads(raw_body.decode("utf-8"))

            msg = update.get("message") or update.get("edited_message")
            if msg:
                chat_id = str(msg.get("chat", {}).get("id", "")).strip()
                text = (msg.get("text") or "").strip()
                if chat_id and text and TELEGRAM_BOT_TOKEN:
                    bot = TelegramMentorBot(token=TELEGRAM_BOT_TOKEN, chat_id=chat_id)
                    scheduler = CycleScheduler(use_calendar=True)
                    drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)
                    mentor = IFSMentor(api_key=GEMINI_API_KEY, model_name=GEMINI_MODEL)
                    ctx_history = []
                    replied_msg = (msg.get("reply_to_message") or {}).get("text", "").strip()
                    if replied_msg:
                        ctx_history.append({
                            "role": "mentor",
                            "timestamp": "previous",
                            "subject": "Telegram Reply Context",
                            "message": replied_msg,
                        })
                    reply_text = bot._handle_command_or_chat(
                        text, scheduler, drive_mgr, mentor, ctx_history
                    )
                    bot.send_message(chat_id, reply_text)

            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok":true}')
        except Exception as e:
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"ok": False, "error": str(e)}).encode("utf-8"))
