import os
import argparse
import sys
import logging
from datetime import datetime

from config.settings import (
    GOOGLE_DRIVE_FOLDER_URL,
    GEMINI_API_KEY,
    GEMINI_MODEL,
    ASPIRANT_NAME,
    TARGET_EXAM,
    HISTORY_FILE_PATH,
    STATE_FILE_PATH,
    DATA_DIR
)
from src.utils import load_json, save_json, get_ist_now, format_ist_date
from src.scheduler import CycleScheduler
from src.drive_manager import DriveManager
from src.mentor import IFSMentor
from src.email_service import EmailService
from src.telegram_mentor import TelegramMentorBot

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("UPSC_IFS_MENTOR")

def log_diag(msg: str):
    logger.info(msg)
    try:
        diag_file = DATA_DIR / "run_diagnostics.txt"
        with open(diag_file, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now().isoformat()}] {msg}\n")
    except Exception:
        pass

def _set_gh_output(key: str, value: str) -> None:
    github_output = os.getenv("GITHUB_OUTPUT")
    if github_output:
        try:
            with open(github_output, "a", encoding="utf-8") as gh_out:
                gh_out.write(f"{key}={value}\n")
        except Exception:
            pass


def run_mentor_flow(dry_run: bool = False, force_test: bool = False, respect_schedule_guard: bool = False):
    diag_file = DATA_DIR / "run_diagnostics.txt"
    try:
        diag_file.write_text("", encoding="utf-8")
    except Exception:
        pass

    scheduler = CycleScheduler()
    today_ist = get_ist_now().strftime("%Y-%m-%d")
    if (
        respect_schedule_guard
        and not dry_run
        and not force_test
        and scheduler.state.get("last_run_date") == today_ist
        and scheduler.state.get("last_email_sent_date") == today_ist
    ):
        log_diag(f"Schedule guard: Daily briefing already sent today ({today_ist} IST). Skipping duplicate.")
        _set_gh_output("skipped", "true")
        _set_gh_output("email_sent", "true")
        return

    _set_gh_output("skipped", "false")

    log_diag("=" * 60)
    log_diag(f"Starting UPSC IFS AI Mentor Flow for {ASPIRANT_NAME} ({TARGET_EXAM})")
    log_diag(f"Time (IST): {format_ist_date(get_ist_now())}")
    log_diag("=" * 60)

    if force_test:
        scheduler.state["cycle_day"] = 3

    plan = scheduler.get_current_plan()
    progress = scheduler.get_progress_summary()
    drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)

    primary_topic = plan["primary_topic"]
    drive_info = drive_mgr.format_book_reference(
        target_book=primary_topic.get("target_book", "UPSC IFS Reference Library"),
        target_chapter=primary_topic.get("target_chapter", "Assigned Reading")
    )

    mentor = IFSMentor(api_key=GEMINI_API_KEY, model_name=GEMINI_MODEL)
    email_service = EmailService()

    log_diag(f"Credentials Status: GMAIL_USER='{email_service.user}', GMAIL_APP_PASSWORD length={len(email_service.password)}, GEMINI_API_KEY length={len(mentor.api_key)}")

    is_test_day = plan.get("is_test_day", False)
    cycle_day = plan.get("cycle_day", 1)

    day_num = progress.get("day_number", 1)
    total_days = progress.get("total_days", 300)

    if is_test_day:
        subject = f"🎯 [UPSC Day {day_num}/{total_days} TEST] {primary_topic.get('topic')} & {plan['paired_topic'].get('topic')}"
        log_diag(f"Generating UPSC Practice & Skill Test for Day {day_num}/{total_days}...")
        content_markdown = mentor.generate_practice_test(plan, drive_info, progress)
    else:
        subject = f"🏛️ [UPSC Day {day_num}/{total_days}] {primary_topic.get('topic')} + Skill: {primary_topic.get('skill_focus', 'Mastery')}"
        log_diag(f"Generating Daily Masterclass & Skill Lab for Day {day_num}/{total_days}: {primary_topic.get('topic')}...")
        content_markdown = mentor.generate_daily_lesson(plan, drive_info, progress)

    log_diag(f"Subject: {subject}")
    _set_gh_output("subject", subject)

    # Dispatch email
    sent = email_service.send_daily_email(
        subject=subject,
        content_markdown=content_markdown,
        plan=plan,
        drive_info=drive_info,
        progress=progress
    )
    _set_gh_output("email_sent", "true" if sent else "false")

    if sent:
        log_diag(f"SUCCESS: Email successfully dispatched to {email_service.recipient}!")
    else:
        log_diag(f"FAILURE: Email could NOT be dispatched to {email_service.recipient}. Check diagnostics in log.")

    # Also dispatch 05:00 AM IST briefing to Telegram if bot is configured
    tg_bot = TelegramMentorBot()
    tg_sent = tg_bot.send_morning_briefing(
        subject=subject,
        content_markdown=content_markdown,
        plan=plan,
        drive_info=drive_info,
        progress=progress,
    )
    if tg_sent:
        log_diag("SUCCESS: Morning briefing also delivered via Telegram Mentor Bot!")

    # Record history
    history = load_json(HISTORY_FILE_PATH, default=[])
    history.append({
        "timestamp": get_ist_now().isoformat(),
        "date_formatted": format_ist_date(),
        "cycle_day": cycle_day,
        "is_test_day": is_test_day,
        "primary_topic_id": primary_topic.get("id"),
        "primary_topic_name": primary_topic.get("topic"),
        "subject": primary_topic.get("subject"),
        "email_sent": sent
    })
    save_json(HISTORY_FILE_PATH, history)

    # Advance state if not a dry-run
    if not dry_run:
        scheduler.advance_cycle(email_sent=sent)
        logger.info("Cycle advanced to next day in state.json.")
    else:
        logger.info("[Dry Run] State not advanced.")

    logger.info("=" * 60)
    logger.info("UPSC IFS Daily Flow completed successfully.")
    logger.info("=" * 60)

def print_status():
    scheduler = CycleScheduler()
    plan = scheduler.get_current_plan()
    summary = scheduler.get_progress_summary()
    print("\n--- UPSC 300-DAY PREPARATION STATUS ---")
    print(f"Target: {TARGET_EXAM}")
    print(f"Candidate: {ASPIRANT_NAME}")
    print(f"Program Stage: {plan.get('program_phase', '300-Day Plan')}")
    print(f"Plan Day: Day {summary['day_number']} of {summary['total_days']} ({summary['percentage']}%)")
    print(f"Cycle: {summary['cycle_number']}/{summary['total_cycles']} (Day {summary['cycle_day']} of 3)")
    print(f"Active Study Streak: {summary['streak']} Days")
    print(f"Total Tests Taken: {summary['total_tests']}")
    print(f"Next Topic: {plan['primary_topic']['topic']} ({plan['primary_topic']['subject']})")
    print(f"Skill Focus: {plan['primary_topic'].get('skill_focus', 'Active Recall')}")
    print(f"Target Book: {plan['primary_topic']['target_book']}")
    print("----------------------------------------\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UPSC IFS Autonomous AI Mentor")
    parser.add_argument("--dry-run", action="store_true", help="Generate content without advancing cycle or modifying state")
    parser.add_argument("--force-test", action="store_true", help="Force run the Practice & Mock Test day")
    parser.add_argument("--respect-schedule-guard", action="store_true", help="Skip if today's IST briefing was already emailed")
    parser.add_argument("--status", action="store_true", help="Display current progress and cycle status")
    args = parser.parse_args()

    if args.status:
        print_status()
    else:
        run_mentor_flow(
            dry_run=args.dry_run,
            force_test=args.force_test,
            respect_schedule_guard=args.respect_schedule_guard,
        )
