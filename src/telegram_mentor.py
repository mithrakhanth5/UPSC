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
from src.book_rag import BookRAG

logger = logging.getLogger(__name__)


def _set_gh_output(key: str, value: str) -> None:
    gh_out = os.getenv("GITHUB_OUTPUT")
    if gh_out:
        try:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write(f"{key}={value}\n")
        except Exception:
            pass


def _split_telegram_chunks(text: str, max_len: int = 3600) -> List[str]:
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


def _md_to_telegram_html(md_text: str) -> str:
    """
    Converts Markdown into attractive Telegram HTML with bold headings,
    clean bullets, inline code, and visual dividers.
    """
    lines = md_text.strip().splitlines()
    out_lines: List[str] = []

    def format_inline(raw: str) -> str:
        escaped = html.escape(raw)
        # Convert `code` first so bold/italic inside code isn't touched
        escaped = re.sub(r"`([^`]+)`", r"<code>\1</code>", escaped)
        # Convert **bold** and __bold__
        escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
        escaped = re.sub(r"__(.+?)__", r"<b>\1</b>", escaped)
        # Convert *italic* (single asterisk not adjacent to space)
        escaped = re.sub(r"(?<!\*)\*(?!\s)(.+?)(?<!\s)\*(?!\*)", r"<i>\1</i>", escaped)
        return escaped

    for line in lines:
        stripped = line.strip()
        if re.match(r"^[-*_]{3,}$", stripped):
            out_lines.append("━━━━━━━━━━━━━━━━━━━━")
            continue
        heading_match = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            title = format_inline(heading_match.group(2).strip())
            # Remove redundant outer <b> if already wrapped
            clean_title = re.sub(r"</?b>", "", title)
            if level == 1:
                out_lines.append(f"\n🏛️ <b>{clean_title.upper()}</b>")
            elif level == 2:
                out_lines.append(f"\n📌 <b>{clean_title}</b>")
            else:
                out_lines.append(f"\n🔹 <b>{clean_title}</b>")
            continue
        bullet_match = re.match(r"^[-*]\s+(.+)$", stripped)
        if bullet_match:
            out_lines.append(f"  ▸ {format_inline(bullet_match.group(1))}")
            continue
        out_lines.append(format_inline(line))

    return "\n".join(out_lines).strip()


def _strip_html_tags(html_text: str) -> str:
    plain = re.sub(r"</?(?:b|i|code|u|s|pre)>", "", html_text)
    return html.unescape(plain)


class TelegramMentorBot:
    """Two-way Telegram AI Mentor & Morning Briefing companion for UPSC 300-Day Plan."""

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

    def send_message(self, chat_id: str, text: str, is_already_html: bool = False) -> bool:
        """Sends an attractive HTML-formatted message (with plain-text safety fallback)."""
        if not self.token or not chat_id:
            return False

        html_text = text if is_already_html else _md_to_telegram_html(text)
        chunks = _split_telegram_chunks(html_text, max_len=3600)
        all_ok = True
        for chunk in chunks:
            try:
                res = self._api_call(
                    "sendMessage",
                    {
                        "chat_id": chat_id,
                        "text": chunk,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                    },
                )
                if not res.get("ok"):
                    logger.warning(f"Telegram sendMessage non-ok: {res}")
                    all_ok = False
            except urllib.error.HTTPError as e:
                err_txt = e.read().decode("utf-8", errors="ignore")
                logger.warning(f"Telegram HTML send HTTP {e.code}, retrying plain text: {err_txt[:150]}")
                try:
                    plain_chunk = _strip_html_tags(chunk)
                    res2 = self._api_call(
                        "sendMessage",
                        {
                            "chat_id": chat_id,
                            "text": plain_chunk,
                            "disable_web_page_preview": True,
                        },
                    )
                    if not res2.get("ok"):
                        all_ok = False
                except Exception as e2:
                    logger.error(f"Telegram plain fallback error: {e2}")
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
        """Dispatches an attractive, bold-formatted 05:00 AM IST briefing + Drive link to Telegram."""
        if not self.is_configured:
            logger.info("TELEGRAM_BOT_TOKEN not set; skipping Telegram briefing.")
            return False

        chat_id = self.resolve_chat_id()
        if not chat_id:
            logger.info("No Telegram chat_id registered yet. Send /start to your bot once to activate Telegram briefings.")
            return False

        topic = plan.get("primary_topic", {})
        reading_plan_html = BookRAG().format_reading_plan_html(topic, top_lessons=3)
        header_html = (
            f"🌅 <b>05:00 AM IST • UPSC DAILY BRIEFING</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"🎯 <b>{html.escape(subject)}</b>\n\n"
            f"👤 <b>Candidate:</b> {html.escape(ASPIRANT_NAME)}\n"
            f"📅 <b>Plan Day:</b> <b>Day {progress.get('day_number', 1)} of {progress.get('total_days', 300)}</b> "
            f"(<code>{progress.get('percentage', 0)}%</code>)\n"
            f"🔥 <b>Streak:</b> <b>{progress.get('streak', 0)} Days</b> | "
            f"🔄 <b>Cycle:</b> {progress.get('cycle_number', 1)}/{progress.get('total_cycles', 100)}\n"
            f"🛠️ <b>Skill Lab:</b> <b>{html.escape(topic.get('skill_focus', 'Active Recall'))}</b>\n"
            f"{reading_plan_html}\n"
            f"📂 <b>Drive Library:</b> {html.escape(drive_info.get('drive_link', ''))}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"<i>📩 Full formatted copy also sent to s.mithrakhanth@gmail.com</i>\n\n"
        )
        body_html = _md_to_telegram_html(content_markdown)
        footer_html = (
            "\n\n━━━━━━━━━━━━━━━━━━━━\n"
            "💬 <b>Reply right here</b> to chat with your Mentor, ask NCERT/UPSC doubts, "
            "or type <b>/test</b> for a rapid 5-MCQ quiz!"
        )
        full_html = header_html + body_html + footer_html
        ok = self.send_message(chat_id, full_html, is_already_html=True)
        if ok:
            logger.info(f"Delivered attractive 05:00 AM IST Telegram briefing to chat_id={chat_id}.")
        return ok

    def _build_status_text(self, scheduler: CycleScheduler, drive_mgr: DriveManager) -> str:
        plan = scheduler.get_current_plan()
        summary = scheduler.get_progress_summary()
        topic = plan["primary_topic"]
        reading_plan_html = BookRAG().format_reading_plan_html(topic, top_lessons=3)
        return (
            f"🏛️ <b>UPSC 300-DAY MASTERY &amp; SKILL STATUS</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"👤 <b>Candidate:</b> {html.escape(ASPIRANT_NAME)}\n"
            f"📌 <b>Stage:</b> {html.escape(plan.get('program_phase', '300-Day UPSC Plan'))}\n"
            f"📅 <b>Plan Progress:</b> <b>Day {summary['day_number']} of {summary['total_days']}</b> "
            f"(<code>{summary['percentage']}%</code>)\n"
            f"🔄 <b>Cycle:</b> <b>{summary['cycle_number']}/{summary['total_cycles']}</b> "
            f"(Cycle Day {summary['cycle_day']} of 3)\n"
            f"🔥 <b>Streak:</b> <b>{summary['streak']} days</b> | "
            f"🎯 <b>Tests Completed:</b> <b>{summary['total_tests']}</b>\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"📖 <b>Today's Topic:</b> <b>{html.escape(topic['topic'])}</b>\n"
            f"📚 <b>Subject:</b> {html.escape(topic['subject'])}\n"
            f"🛠️ <b>Skill Lab:</b> <b>{html.escape(topic.get('skill_focus', 'Active Recall'))}</b>\n"
            f"{reading_plan_html}\n"
            f"📂 <b>Drive Library:</b> {html.escape(drive_mgr.get_accessible_folder_url())}\n"
            f"━━━━━━━━━━━━━━━━━━━━\n"
            f"💡 Type <b>/lesson</b> for today's lecture or <b>/test</b> for a 5-MCQ drill!"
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
            topic.get("target_book", "UPSC Reference Library"),
            topic.get("target_chapter", "Assigned Reading"),
        )

        if cmd in ("/start", "/help"):
            return (
                f"🙏 <b>Vanakkam {html.escape(ASPIRANT_NAME)}!</b>\n"
                f"Welcome to your <b>UPSC 300-Day Mastery &amp; Skill Mentor</b>.\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"🌅 <b>Daily Briefing:</b> 05:00 AM IST (Email + Telegram)\n"
                f"📅 <b>Today:</b> <b>Day {progress['day_number']}/{progress['total_days']}</b> — "
                f"<b>{html.escape(topic['topic'])}</b>\n"
                f"🛠️ <b>Skill Focus:</b> <b>{html.escape(topic.get('skill_focus', 'Active Recall'))}</b>\n"
                f"📂 <b>Drive Books:</b> {html.escape(drive_info['drive_link'])}\n"
                f"━━━━━━━━━━━━━━━━━━━━\n"
                f"⚡ <b>Quick Commands:</b>\n"
                f"  ▸ <b>/status</b> — Check 300-day progress &amp; today's skill lab\n"
                f"  ▸ <b>/lesson</b> — Read today's masterclass + NCERT Grade &amp; Regulation guide\n"
                f"  ▸ <b>/test</b> — Take a rapid 5-question UPSC Prelims MCQ drill\n\n"
                f"💬 <i>Or simply message me ANY doubt, NCERT question, or your answers!</i>"
            )

        if cmd == "/status":
            return self._build_status_text(scheduler, drive_mgr)

        if cmd == "/lesson":
            return mentor.generate_daily_lesson(plan, drive_info, progress)

        if cmd == "/test":
            prompt = (
                f"Generate an attractive, rapid-fire 5-question UPSC Prelims MCQ drill on "
                f"**{topic['topic']}** ({topic['subject']}) for {ASPIRANT_NAME}. "
                "Use **bold** for question numbers and key concepts, include authentic UPSC multi-statement traps, "
                "DO NOT reveal answers yet, and ask the student to reply with their choices (e.g. 1. A, 2. B...) for instant grading!"
            )
            res = mentor.call_gemini(prompt, temperature=0.65)
            return res or mentor.generate_practice_test(plan, drive_info, progress)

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

    @staticmethod
    def is_preformatted_html(text: str) -> bool:
        cmd = text.strip().split()[0].lower() if text.strip() else ""
        return cmd in ("/start", "/help", "/status")

    def process_and_reply(
        self,
        chat_id: str,
        text: str,
        scheduler: CycleScheduler,
        drive_mgr: DriveManager,
        mentor: IFSMentor,
        chat_history: List[Dict[str, str]],
    ) -> bool:
        reply_text = self._handle_command_or_chat(text, scheduler, drive_mgr, mentor, chat_history)
        return self.send_message(
            chat_id,
            reply_text,
            is_already_html=self.is_preformatted_html(text),
        )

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

            if self.state.get("chat_id") != chat_id:
                self.state["chat_id"] = chat_id
                state_changed = True
                logger.info(f"Registered Telegram chat_id={chat_id}")

            logger.info(f"Processing Telegram message from chat_id={chat_id}: {text[:60]}...")
            if self.process_and_reply(chat_id, text, scheduler, drive_mgr, mentor, chat_history):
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
    parser = argparse.ArgumentParser(description="UPSC 300-Day Telegram AI Mentor Bot")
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
