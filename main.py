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
    STATE_FILE_PATH
)
from src.utils import load_json, save_json, get_ist_now, format_ist_date
from src.scheduler import CycleScheduler
from src.drive_manager import DriveManager
from src.mentor import IFSMentor
from src.email_service import EmailService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger("UPSC_IFS_MENTOR")

def run_mentor_flow(dry_run: bool = False, force_test: bool = False):
    logger.info("=" * 60)
    logger.info(f"Starting UPSC IFS AI Mentor Flow for {ASPIRANT_NAME} ({TARGET_EXAM})")
    logger.info(f"Time (IST): {format_ist_date(get_ist_now())}")
    logger.info("=" * 60)

    scheduler = CycleScheduler()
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

    logger.info(f"Credentials Status: GMAIL_USER={'[SET]' if email_service.user else '[EMPTY]'}, GMAIL_APP_PASSWORD={'[SET - len ' + str(len(email_service.password)) + ']' if email_service.password else '[EMPTY]'}, GEMINI_API_KEY={'[SET]' if mentor.api_key else '[EMPTY]'}")

    is_test_day = plan.get("is_test_day", False)
    cycle_day = plan.get("cycle_day", 1)

    if is_test_day:
        subject = f"🎯 [UPSC IFS MOCK TEST DAY] Cycle Test: {primary_topic.get('topic')} & {plan['paired_topic'].get('topic')}"
        logger.info(f"Generating UPSC IFS Practice & Mock Test for Day {cycle_day}...")
        content_markdown = mentor.generate_practice_test(plan, drive_info, progress)
    else:
        subject = f"🌲 [UPSC IFS Day {cycle_day}] Mission: {primary_topic.get('topic')} ({primary_topic.get('subject')})"
        logger.info(f"Generating Daily Masterclass Lesson for Day {cycle_day}: {primary_topic.get('topic')}...")
        content_markdown = mentor.generate_daily_lesson(plan, drive_info, progress)

    logger.info(f"Subject: {subject}")

    # Dispatch email
    sent = email_service.send_daily_email(
        subject=subject,
        content_markdown=content_markdown,
        plan=plan,
        drive_info=drive_info,
        progress=progress
    )

    if sent:
        logger.info(f"SUCCESS: Email successfully dispatched to {email_service.recipient}!")
    else:
        logger.error(f"FAILURE: Email could NOT be dispatched to {email_service.recipient}. Ensure GMAIL_APP_PASSWORD is set in GitHub Secrets.")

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
        scheduler.advance_cycle()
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
    print("\n--- UPSC IFS PREPARATION STATUS ---")
    print(f"Target: {TARGET_EXAM}")
    print(f"Candidate: {ASPIRANT_NAME}")
    print(f"Current Phase: {plan['phase_title']}")
    print(f"Cycle Day: {summary['cycle_day']} of 3")
    print(f"Active Study Streak: {summary['streak']} Days")
    print(f"Syllabus Mastered: {summary['completed_topics']}/{summary['total_topics']} ({summary['percentage']}%)")
    print(f"Total Tests Taken: {summary['total_tests']}")
    print(f"Next Topic: {plan['primary_topic']['topic']} ({plan['primary_topic']['subject']})")
    print(f"Target Book: {plan['primary_topic']['target_book']}")
    print("------------------------------------\n")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="UPSC IFS Autonomous AI Mentor")
    parser.add_argument("--dry-run", action="store_true", help="Generate content without advancing cycle or modifying state")
    parser.add_argument("--force-test", action="store_true", help="Force run the Practice & Mock Test day")
    parser.add_argument("--status", action="store_true", help="Display current progress and cycle status")
    args = parser.parse_args()

    if args.status:
        print_status()
    else:
        run_mentor_flow(dry_run=args.dry_run, force_test=args.force_test)
