import imaplib
import email
from email.header import decode_header
import logging
from typing import Optional, Tuple

from config.settings import GMAIL_USER, GMAIL_APP_PASSWORD, RECIPIENT_EMAIL
from evaluate_answers import evaluate_submission
from src.email_service import EmailService
from src.scheduler import CycleScheduler

logger = logging.getLogger(__name__)

def check_and_evaluate_replies() -> bool:
    """
    Checks smithrakhanth4@gmail.com inbox for unread email replies from s.mithrakhanth@gmail.com,
    evaluates the submitted answers using Gemini AI, and emails back a scorecard report.
    """
    if not GMAIL_USER or not GMAIL_APP_PASSWORD:
        logger.warning("GMAIL_USER or GMAIL_APP_PASSWORD not set. Cannot check inbox.")
        return False

    candidate_email = RECIPIENT_EMAIL.strip().lower()

    try:
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(GMAIL_USER.strip(), GMAIL_APP_PASSWORD.replace(" ", "").strip())
        mail.select("inbox")

        # Search for unread emails from candidate
        search_query = f'(UNSEEN FROM "{candidate_email}")'
        status, messages = mail.search(None, search_query)

        if status != "OK" or not messages[0]:
            logger.info(f"No unread test replies found from {candidate_email}.")
            mail.close()
            mail.logout()
            return False

        message_ids = messages[0].split()
        logger.info(f"Found {len(message_ids)} unread reply message(s) from {candidate_email}!")

        email_svc = EmailService()
        scheduler = CycleScheduler()
        progress = scheduler.get_progress_summary()

        for mid in message_ids:
            res, msg_data = mail.fetch(mid, "(RFC822)")
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    body_text = ""

                    if msg.is_multipart():
                        for part in msg.walk():
                            content_type = part.get_content_type()
                            content_disposition = str(part.get("Content-Disposition"))
                            if content_type == "text/plain" and "attachment" not in content_disposition:
                                body_text = part.get_payload(decode=True).decode("utf-8", errors="ignore")
                                break
                    else:
                        body_text = msg.get_payload(decode=True).decode("utf-8", errors="ignore")

                    if body_text.strip():
                        logger.info(f"Processing candidate email ({len(body_text)} chars)...")
                        report_md = evaluate_submission(body_text.strip())

                        is_doubt = any(q in body_text.lower() for q in ["what", "why", "how", "doubt", "explain", "clarify", "?", "difference"])
                        email_subject = "💡 [UPSC IFS Mentor Resolution] Your Doubt / Question Explained" if is_doubt else "🏆 [UPSC IFS Mentor Scorecard] Your Test Evaluation & Feedback"

                        plan = {
                            "phase_title": "💡 Mentor Resolution & Academic Support" if is_doubt else "🏆 UPSC IFS Test Evaluation & Scorecard",
                            "cycle_day": 3
                        }
                        drive_info = {
                            "book_name": "UPSC IFS Reference Library",
                            "chapter": "Concept Clarification & Deep Dive",
                            "drive_link": "https://drive.google.com/drive/folders/1dVp6n_6Zgu3cY9ZPQRBcujRYp46aQIhp"
                        }

                        email_svc.send_daily_email(
                            subject=email_subject,
                            content_markdown=report_md,
                            plan=plan,
                            drive_info=drive_info,
                            progress=progress
                        )
                        logger.info(f"Successfully emailed response back to {candidate_email}!")

            # Mark message as read
            mail.store(mid, "+FLAGS", "\\Seen")

        mail.close()
        mail.logout()
        return True
    except Exception as e:
        logger.error(f"Error checking email replies: {e}")
        return False

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    check_and_evaluate_replies()
