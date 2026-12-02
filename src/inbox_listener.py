import os
import re
import html
import imaplib
import email
from email.header import decode_header
import logging
from typing import Optional

from config.settings import (
    GMAIL_USER,
    GMAIL_APP_PASSWORD,
    RECIPIENT_EMAIL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GOOGLE_DRIVE_FOLDER_URL,
    CHAT_HISTORY_FILE_PATH,
)
from src.utils import load_json, save_json, format_ist_timestamp
from src.email_service import EmailService
from src.scheduler import CycleScheduler
from src.drive_manager import DriveManager
from src.mentor import IFSMentor

logger = logging.getLogger(__name__)


def _decode_mime_header(raw_val: Optional[str]) -> str:
    if not raw_val:
        return ""
    parts = []
    for chunk, encoding in decode_header(raw_val):
        if isinstance(chunk, bytes):
            parts.append(chunk.decode(encoding or "utf-8", errors="ignore"))
        else:
            parts.append(str(chunk))
    return "".join(parts).strip()


def _extract_body_text(msg: email.message.Message) -> str:
    plain_parts = []
    html_parts = []

    if msg.is_multipart():
        for part in msg.walk():
            content_type = part.get_content_type()
            content_disposition = str(part.get("Content-Disposition") or "")
            if "attachment" in content_disposition.lower():
                continue
            payload = part.get_payload(decode=True)
            if not payload:
                continue
            charset = part.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="ignore")
            if content_type == "text/plain":
                plain_parts.append(decoded)
            elif content_type == "text/html":
                html_parts.append(decoded)
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            charset = msg.get_content_charset() or "utf-8"
            decoded = payload.decode(charset, errors="ignore")
            if msg.get_content_type() == "text/html":
                html_parts.append(decoded)
            else:
                plain_parts.append(decoded)

    if plain_parts:
        return "\n".join(plain_parts).strip()
    if html_parts:
        raw_html = "\n".join(html_parts)
        text = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", raw_html, flags=re.DOTALL | re.IGNORECASE)
        text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"</(p|div|li|tr|h[1-6])>", "\n", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", "", text)
        return html.unescape(text).strip()
    return ""


def _strip_quoted_reply(raw_text: str) -> str:
    """Strips quoted Gmail/Outlook history (including wrapped multi-line 'On ... wrote:') so only the student's new message remains."""
    # First cut off multi-line Gmail quote headers like "On Tue, 1 Dec, 2026, 9:49 pm ... <...>\nwrote:"
    text = re.sub(
        r"(?is)\r?\nOn\s+[^\n]{10,160}(?:\r?\n[^\n]{0,80})?\bwrote:\s*[\s\S]*$",
        "",
        raw_text,
    )
    lines = text.splitlines()
    kept = []
    for line in lines:
        stripped = line.strip()
        if re.match(r"^On\s.+wrote:\s*$", stripped, re.IGNORECASE):
            break
        if re.match(r"^-{2,}\s*(Original Message|Forwarded message)\s*-{2,}$", stripped, re.IGNORECASE):
            break
        if stripped.startswith("From:") and any("Sent:" in l or "Date:" in l for l in lines[:10]):
            break
        if stripped.startswith(">"):
            continue
        kept.append(line)

    cleaned = "\n".join(kept).strip()
    return cleaned if cleaned else raw_text.strip()


def _set_github_output(key: str, value: str) -> None:
    gh_out = os.getenv("GITHUB_OUTPUT")
    if gh_out:
        try:
            with open(gh_out, "a", encoding="utf-8") as f:
                f.write(f"{key}={value}\n")
        except Exception:
            pass


def check_and_evaluate_replies() -> bool:
    """
    Checks smithrakhanth4@gmail.com inbox for unread email replies or questions from
    s.mithrakhanth@gmail.com, replies in the same Gmail thread as the UPSC IFS Mentor,
    and saves conversational memory in data/chat_history.json.
    """
    user = GMAIL_USER.strip()
    pwd = GMAIL_APP_PASSWORD.replace(" ", "").strip()
    if not user or not pwd:
        logger.warning("GMAIL_USER or GMAIL_APP_PASSWORD not set. Cannot check inbox.")
        _set_github_output("replied", "false")
        return False

    candidate_email = RECIPIENT_EMAIL.strip().lower()
    replied_any = False

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(user, pwd)
        mail.select("inbox")

        search_query = f'(UNSEEN FROM "{candidate_email}")'
        status, messages = mail.search(None, search_query)

        if status != "OK" or not messages[0]:
            logger.info(f"No unread emails found from {candidate_email}.")
            mail.close()
            mail.logout()
            _set_github_output("replied", "false")
            return False

        message_ids = messages[0].split()
        logger.info(f"Found {len(message_ids)} unread message(s) from {candidate_email}!")

        email_svc = EmailService()
        scheduler = CycleScheduler()
        plan = scheduler.get_current_plan()
        progress = scheduler.get_progress_summary()
        drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)
        primary_topic = plan.get("primary_topic", {})
        drive_info = drive_mgr.format_book_reference(
            target_book=primary_topic.get("target_book", "UPSC IFS Reference Library"),
            target_chapter=primary_topic.get("target_chapter", "Assigned Reading"),
        )
        mentor = IFSMentor(api_key=GEMINI_API_KEY, model_name=GEMINI_MODEL)
        chat_history = load_json(CHAT_HISTORY_FILE_PATH, default=[])

        for mid in message_ids:
            res, msg_data = mail.fetch(mid, "(RFC822)")
            for response_part in msg_data:
                if not isinstance(response_part, tuple):
                    continue
                msg = email.message_from_bytes(response_part[1])
                orig_subject = _decode_mime_header(msg.get("Subject")) or "UPSC IFS Mentor Chat"
                incoming_msg_id = (msg.get("Message-ID") or "").strip()
                incoming_refs = (msg.get("References") or "").strip()

                raw_body = _extract_body_text(msg)
                student_msg = _strip_quoted_reply(raw_body)
                if not student_msg:
                    continue

                logger.info(f"Replying to candidate email '{orig_subject}' ({len(student_msg)} chars)...")

                reply_md = mentor.generate_chat_reply(
                    student_message=student_msg,
                    email_subject=orig_subject,
                    plan=plan,
                    drive_info=drive_info,
                    chat_history=chat_history,
                )

                reply_subject = orig_subject if orig_subject.lower().startswith("re:") else f"Re: {orig_subject}"
                combined_refs = " ".join(x for x in [incoming_refs, incoming_msg_id] if x).strip()

                reply_plan = {
                    "phase_title": "💬 Mentor Chat & Doubt Resolution",
                    "cycle_day": plan.get("cycle_day", 1),
                }

                sent = email_svc.send_daily_email(
                    subject=reply_subject,
                    content_markdown=reply_md,
                    plan=reply_plan,
                    drive_info=drive_info,
                    progress=progress,
                    in_reply_to=incoming_msg_id or None,
                    references=combined_refs or None,
                    save_preview=False,
                )

                if sent:
                    replied_any = True
                    ts_now = format_ist_timestamp()
                    chat_history.append({
                        "role": "user",
                        "timestamp": ts_now,
                        "subject": orig_subject,
                        "message": student_msg,
                    })
                    chat_history.append({
                        "role": "mentor",
                        "timestamp": ts_now,
                        "subject": reply_subject,
                        "message": reply_md,
                    })
                    chat_history = chat_history[-40:]
                    save_json(CHAT_HISTORY_FILE_PATH, chat_history)
                    mail.store(mid, "+FLAGS", "\\Seen")
                    logger.info(f"Successfully sent threaded reply to {candidate_email}!")
                else:
                    logger.error(f"Failed to send reply for '{orig_subject}'; leaving email unread for retry.")

        mail.close()
        mail.logout()
        _set_github_output("replied", "true" if replied_any else "false")
        return replied_any
    except Exception as e:
        logger.error(f"Error checking email replies: {e}")
        _set_github_output("replied", "false")
        return False


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    check_and_evaluate_replies()
