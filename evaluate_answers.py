import argparse
import sys
import logging

from config.settings import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    ASPIRANT_NAME,
    TARGET_EXAM,
    GOOGLE_DRIVE_FOLDER_URL,
    BASE_DIR,
)
from src.utils import get_ist_now, format_ist_date
from src.email_service import EmailService
from src.scheduler import CycleScheduler
from src.mentor import IFSMentor
from src.drive_manager import DriveManager
from src.book_rag import BookRAG

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("TEST_EVALUATOR")

EVALUATION_SYSTEM_PROMPT = f"""
You are the Chief Academic Mentor & Senior Evaluator for {ASPIRANT_NAME}, guiding them through the {TARGET_EXAM} (common across all UPSC Civil Services).

YOUR TWO ROLES:
1. IF THE STUDENT ASKS A QUESTION OR DOUBT:
   - Act as an inspiring, intellectually rigorous UPSC Mentor & Skill Coach.
   - Demystify the concept thoroughly with razor-sharp clarity.
   - Highlight:
     * Core Concept & Scientific / Constitutional / Economic mechanism
     * UPSC Prelims Traps & Elimination tricks related to this doubt
     * High-Yield keywords, statutory/constitutional provisions, and exam skills
     * Exact reference reading in their Google Drive UPSC library
   - Conclude with a quick 1-minute recall question to verify they understood.

2. IF THE STUDENT SUBMITS TEST ANSWERS:
   - Objectively grade Prelims MCQs (+2 for correct, -0.66 for wrong, 0 for blank).
   - Grade UPSC Mains / Ethics answers with UPSC rubric (Intro, Body with headings/diagrams, Conclusion with data/constitutional backing).
   - Provide an encouraging yet strict Teacher's assessment and actionable skill improvement items.
"""


def evaluate_submission(student_text: str, test_context: str = "") -> str:
    """Uses IFSMentor Gemini REST client to evaluate test answers OR answer candidate questions/doubts."""
    if not GEMINI_API_KEY:
        return "GEMINI_API_KEY is not set. Please configure it in your environment or repository secrets."

    mentor = IFSMentor(api_key=GEMINI_API_KEY, model_name=GEMINI_MODEL)
    rag = BookRAG()
    book_context = rag.format_context_for_prompt(query=student_text, top_k=5)

    prompt = f"""
CANDIDATE: {ASPIRANT_NAME}
TARGET EXAM: {TARGET_EXAM}
TIME: {format_ist_date(get_ist_now())}
{f"CONTEXT: {test_context}" if test_context else ""}

RETRIEVED BOOK EXCERPTS (WITH EXACT PDF & PAGE NUMBERS):
{book_context}

STUDENT MESSAGE / INPUT:
\"\"\"
{student_text}
\"\"\"

TASK FOR THE MENTOR:
Analyze the student's message:
- If this is a question, doubt, or request for explanation: Provide a world-class, deep, conceptual masterclass resolution citing exact Book Title, PDF Filename, and Page Number from the excerpts above.
- If this is a test answer submission: Provide a rigorous UPSC Scorecard, question-by-question breakdown, and Mains critique with page references where relevant.
- If it contains both: Address the doubt first, then grade the test.

Format your response in clean, beautiful Markdown with clear headings and bullet points.
"""

    result = mentor.call_gemini(prompt, system_instruction=EVALUATION_SYSTEM_PROMPT, temperature=0.5)
    return result or "Temporary Gemini API capacity limit reached. Please retry in a few moments."


def main():
    parser = argparse.ArgumentParser(description="Evaluate submitted UPSC IFS test answers")
    parser.add_argument("--file", type=str, default="data/my_answers.txt", help="Path to answers text file")
    parser.add_argument("--send-email", action="store_true", help="Send evaluation report to candidate email")
    args = parser.parse_args()

    answers_path = BASE_DIR / args.file
    if not answers_path.exists():
        print(f"Error: Answer file not found at {answers_path}")
        sys.exit(1)

    with open(answers_path, "r", encoding="utf-8") as f:
        answers_content = f.read().strip()

    if not answers_content:
        print("Error: Answer file is empty!")
        sys.exit(1)

    logger.info("Evaluating your submission with Gemini IFS Evaluator...")
    report_markdown = evaluate_submission(answers_content)
    print("\n" + "=" * 60)
    print("UPSC IFS EVALUATION REPORT & SCORECARD")
    print("=" * 60 + "\n")
    print(report_markdown)

    report_file = BASE_DIR / "data" / "latest_evaluation_report.md"
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_markdown)
    logger.info(f"Evaluation report saved to {report_file}")

    if args.send_email:
        email_svc = EmailService()
        drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)
        plan = {
            "phase_title": "🎯 UPSC IFS Test Evaluation & Scorecard",
            "cycle_day": 3,
        }
        drive_info = drive_mgr.format_book_reference("Test Evaluation", "Scorecard & Analysis")
        scheduler = CycleScheduler()
        progress = scheduler.get_progress_summary()
        email_svc.send_daily_email(
            subject=f"🏆 [UPSC IFS Test Scorecard] Your Performance Evaluation - {format_ist_date()}",
            content_markdown=report_markdown,
            plan=plan,
            drive_info=drive_info,
            progress=progress,
            save_preview=False,
        )


if __name__ == "__main__":
    main()
