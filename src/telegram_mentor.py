import os
import re
import json
import time
import html
import argparse
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional

from config.settings import (
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    TELEGRAM_STATE_FILE_PATH,
    CHAT_HISTORY_FILE_PATH,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GOOGLE_DRIVE_FOLDER_URL,
    ASPIRANT_NAME,
    TARGET_EXAM,
)
from src.utils import load_json, save_json, format_ist_timestamp
from src.scheduler import CycleScheduler
from src.drive_manager import DriveManager
from src.mentor import IFSMentor

logger = logging.getLogger(__name__)


def _set_gh_output(key: str, value: str) -> None:
    gh_out = os.getenv("GITHUB_OUTPUT")
    if gh_out:
        try:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write(f"{key}={value}\n")
        except Exception:
            pass


def _split_telegram_chunks(text: str, max_len: int = 3800) -> List[str]:
    """Splits long mentor responses cleanly on paragraph/line boundaries for Telegram."""
    if len(text) <= max_len:
        return [text]
    chunks: List[str] = []
    remaining = text
    while len(remaining) > max_len:
        split_at = remaining.rfind("\n\n", 0, max_len)
        if split_at < max_len // 3:
            split_at = remaining.rfind("\n", 0, max_len)
        if split_at < max_len // 3:
            split_at = max_len
        chunks.append(remaining[:split_at].strip())
        remaining = remaining[split_at:].strip()
    if remaining:
        chunks.append(remaining)
    return chunks


def _md_to_telegram_plain(md_text: str) -> str:
    """Tidies Markdown syntax for crisp, readable Telegram messages without parse errors."""
    text = md_text.replace("**", "").replace("__", "")
    text = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    return text.strip()


class TelegramMentorBot:
    """Two-way Telegram AI Mentor & Morning Briefing companion for UPSC IFS."""

    def __init__(self, token: Optional[str] = None, chat_id: Optional[str] = None):
        self.token = (token or TELEGRAM_BOT_TOKEN).strip()
        self.env_chat_id = str(chat_id or TELEGRAM_CHAT_ID).strip()
        self.state = load_json(
            TELEGRAM_STATE_FILE_PATH,
            default={"last_update_id": 0, "chat_id": ""},
        )

    @property
    def is_configured(self) -> bool:
        return bool(self.token)

    def resolve_chat_id(self) -> str:
        return self.env_chat_id or str(self.state.get("chat_id", "")).strip()

    def _api_call(self, method: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 25) -> Dict[str, Any]:
        url = f"https://api.telegram.org/bot{self.token}/{method}"
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            req = urllib.request.Request(
                url,
                data=data,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
        else:
            req = urllib.request.Request(url, method="GET")

        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def send_message(self, chat_id: str, text: str) -> bool:
        """Sends a text message (automatically chunked if > 3800 chars)."""
        if not self.token or not chat_id:
            return False
        clean_text = _md_to_telegram_plain(text)
        chunks = _split_telegram_chunks(clean_text, max_len=3800)
        all_ok = True
        for chunk in chunks:
            try:
                res = self._api_call("sendMessage", {"chat_id": chat_id, "text": chunk})
                if not res.get("ok"):
                    logger.warning(f"Telegram sendMessage non-ok: {res}")
                    all_ok = False
            except Exception as e:
                logger.error(f"Telegram sendMessage error: {e}")
                all_ok = False
        return all_ok

    def send_morning_briefing(
        self,
        subject: str,
        content_markdown: str,
        plan: Dict[str, Any],
        drive_info: Dict[str, str],
        progress: Dict[str, Any],
    ) -> bool:
        """Dispatches the 05:00 AM IST briefing summary + Drive link to Telegram."""
        if not self.is_configured:
            logger.info("TELEGRAM_BOT_TOKEN not set; skipping Telegram briefing.")
            return False

        chat_id = self.resolve_chat_id()
        if not chat_id:
            logger.info("No Telegram chat_id registered yet. Send /start to your bot once to activate Telegram briefings.")
            return False

        topic = plan.get("primary_topic", {})
        header = (
            f"🌅 05:00 AM IST UPSC 300-Day Briefing\n"
            f"{subject}\n\n"
            f"Candidate: {ASPIRANT_NAME}\n"
            f"Plan Progress: Day {progress.get('day_number', 1)}/{progress.get('total_days', 300)} ({progress.get('percentage', 0)}%) | Streak: {progress.get('streak', 0)} days\n"
            f"Skill Focus: {topic.get('skill_focus', 'Active Recall & Structuring')}\n"
            f"Book: {drive_info.get('book_name')}\n"
            f"Drive Folder: {drive_info.get('drive_link')}\n\n"
            f"--- Full lecture emailed to s.mithrakhanth@gmail.com ---\n\n"
        )
        preview = _md_to_telegram_plain(content_markdown)
        full_msg = (
            header
            + preview[:3200]
            + ("\n\n...(Full masterclass is in your email!)" if len(preview) > 3200 else "")
            + "\n\n💬 Reply right here anytime to chat with your Mentor, ask doubts, or type /test for a quick MCQ drill!"
        )
        ok = self.send_message(chat_id, full_msg)
        if ok:
            logger.info(f"Delivered 05:00 AM IST Telegram briefing to chat_id={chat_id}.")
        return ok

    def _build_status_text(self, scheduler: CycleScheduler, drive_mgr: DriveManager) -> str:
        plan = scheduler.get_current_plan()
        summary = scheduler.get_progress_summary()
        topic = plan["primary_topic"]
        return (
            f"🏛️ UPSC 300-Day Mastery & Skill Status\n"
            f"Candidate: {ASPIRANT_NAME}\n"
            f"Stage: {plan.get('program_phase', '300-Day UPSC Plan')}\n"
            f"Plan Day: Day {summary['day_number']} of {summary['total_days']} ({summary['percentage']}%)\n"
            f"Cycle: {summary['cycle_number']}/{summary['total_cycles']} (Day {summary['cycle_day']} of 3)\n"
            f"Streak: {summary['streak']} days | Tests Completed: {summary['total_tests']}\n"
            f"Today's Topic: {topic['topic']} ({topic['subject']})\n"
            f"Today's Skill Lab: {topic.get('skill_focus', 'Active Recall')}\n"
            f"Book: {topic['target_book']}\n"
            f"Drive Folder: {drive_mgr.get_accessible_folder_url()}"
        )

    def _handle_command_or_chat(
        self,
        text: str,
        scheduler: CycleScheduler,
        drive_mgr: DriveManager,
        mentor: IFSMentor,
        chat_history: List[Dict[str, str]],
    ) -> str:
        cmd = text.strip().split()[0].lower() if text.strip() else ""
        plan = scheduler.get_current_plan()
        progress = scheduler.get_progress_summary()
        topic = plan["primary_topic"]
        drive_info = drive_mgr.format_book_reference(
            topic.get("target_book", "UPSC IFS Reference Library"),
            topic.get("target_chapter", "Assigned Reading"),
        )

        if cmd in ("/start", "/help"):
            return (
                f"🙏 Vanakkam {ASPIRANT_NAME}! I am your UPSC 300-Day Mastery & Skill Mentor.\n\n"
                f"📅 Daily 05:00 AM IST briefings are active (Email + Telegram).\n"
                f"📌 Day {progress['day_number']}/{progress['total_days']} — {topic['topic']} ({topic['subject']})\n"
                f"🛠️ Today's Skill Lab: {topic.get('skill_focus', 'Active Recall')}\n"
                f"📂 Google Drive Books: {drive_info['drive_link']}\n\n"
                f"Available commands:\n"
                f"• /status — Check 300-day progress & today's skill focus\n"
                f"• /lesson — Get today's full UPSC masterclass & skill lab here\n"
                f"• /test — Get a quick 5-question UPSC Prelims MCQ drill\n"
                f"• Or simply message me ANY doubt, Mains answer, or MCQ answers!"
            )

        if cmd == "/status":
            return self._build_status_text(scheduler, drive_mgr)

        if cmd == "/lesson":
            return mentor.generate_daily_lesson(plan, drive_info, progress)

        if cmd == "/test":
            prompt = (
                f"Generate a rapid-fire 5-question UPSC Prelims MCQ drill on '{topic['topic']}' ({topic['subject']}) "
                f"for {ASPIRANT_NAME}. Use authentic UPSC multi-statement traps, do NOT show answers yet, "
                "and ask the student to reply with their choices (e.g. 1. A, 2. B...) for instant grading."
            )
            res = mentor.call_gemini(prompt, temperature=0.65)
            return res or mentor.generate_practice_test(plan, drive_info, progress)

        # Free-form mentor chat, doubt resolution, or test answer grading
        reply = mentor.generate_chat_reply(
            student_message=text,
            email_subject="Telegram Mentor Chat",
            plan=plan,
            drive_info=drive_info,
            chat_history=chat_history,
        )
        ts_now = format_ist_timestamp()
        chat_history.append({
            "role": "user",
            "timestamp": ts_now,
            "subject": "Telegram Chat",
            "message": text,
        })
        chat_history.append({
            "role": "mentor",
            "timestamp": ts_now,
            "subject": "Telegram Chat",
            "message": reply,
        })
        return reply

    def poll_once(self, long_poll_timeout: int = 0) -> bool:
        """Polls Telegram getUpdates once, handles all unread messages, and persists offset/chat_id."""
        if not self.is_configured:
            logger.info("TELEGRAM_BOT_TOKEN not configured yet. Exiting cleanly.")
            _set_gh_output("replied", "false")
            _set_gh_output("state_changed", "false")
            return False

        last_uid = int(self.state.get("last_update_id", 0) or 0)
        offset = last_uid + 1 if last_uid > 0 else 0
        try:
            url_method = f"getUpdates?timeout={long_poll_timeout}" + (f"&offset={offset}" if offset else "")
            res = self._api_call(url_method, payload=None, timeout=long_poll_timeout + 15)
        except Exception as e:
            logger.error(f"Telegram getUpdates failed: {e}")
            _set_gh_output("replied", "false")
            _set_gh_output("state_changed", "false")
            return False

        updates = res.get("result", [])
        if not updates:
            logger.info("No new Telegram messages.")
            _set_gh_output("replied", "false")
            _set_gh_output("state_changed", "false")
            return False

        scheduler = CycleScheduler()
        drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)
        mentor = IFSMentor(api_key=GEMINI_API_KEY, model_name=GEMINI_MODEL)
        chat_history = load_json(CHAT_HISTORY_FILE_PATH, default=[])

        replied_any = False
        state_changed = False
        max_uid = last_uid

        for upd in updates:
            uid = int(upd.get("update_id", 0))
            if uid > max_uid:
                max_uid = uid

            msg = upd.get("message") or upd.get("edited_message")
            if not msg:
                continue

            chat_id = str(msg.get("chat", {}).get("id", "")).strip()
            text = (msg.get("text") or "").strip()
            if not chat_id or not text:
                continue

            # Auto-register chat_id so 05:00 AM daily briefings also reach Telegram!
            if self.state.get("chat_id") != chat_id:
                self.state["chat_id"] = chat_id
                state_changed = True
                logger.info(f"Registered Telegram chat_id={chat_id}")

            logger.info(f"Processing Telegram message from chat_id={chat_id}: {text[:60]}...")
            reply_text = self._handle_command_or_chat(text, scheduler, drive_mgr, mentor, chat_history)

            if self.send_message(chat_id, reply_text):
                replied_any = True

        if max_uid > last_uid:
            self.state["last_update_id"] = max_uid
            state_changed = True

        if state_changed:
            save_json(TELEGRAM_STATE_FILE_PATH, self.state)

        if replied_any:
            chat_history = chat_history[-40:]
            save_json(CHAT_HISTORY_FILE_PATH, chat_history)

        _set_gh_output("replied", "true" if replied_any else "false")
        _set_gh_output("state_changed", "true" if (state_changed or replied_any) else "false")
        return replied_any


def main():
    parser = argparse.ArgumentParser(description="UPSC IFS Telegram AI Mentor Bot")
    parser.add_argument("--watch", action="store_true", help="Run continuous real-time long-polling loop")
    args = parser.parse_args()

    bot = TelegramMentorBot()
    if args.watch:
        logger.info("Starting Telegram Mentor Bot in real-time watch mode (Ctrl+C to stop)...")
        while True:
            try:
                bot.poll_once(long_poll_timeout=20)
            except KeyboardInterrupt:
                break
            except Exception as e:
                logger.error(f"Watch loop error: {e}")
                time.sleep(3)
    else:
        bot.poll_once(long_poll_timeout=0)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    main()
