import argparse
import sys
import logging
from pathlib import Path

try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False

from config.settings import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    ASPIRANT_NAME,
    TARGET_EXAM,
    STATE_FILE_PATH,
    BASE_DIR
)
from src.utils import load_json, save_json, get_ist_now, format_ist_date
from src.email_service import EmailService
from src.scheduler import CycleScheduler

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("TEST_EVALUATOR")

EVALUATION_SYSTEM_PROMPT = f"""
You are the Chief Academic Mentor & Senior IFS Evaluator for {ASPIRANT_NAME}, preparing them specifically for the {TARGET_EXAM} (UPSC Indian Forest Service).

YOUR TWO ROLES:
1. IF THE STUDENT ASKS A QUESTION OR DOUBT:
   - Act as an inspiring, intellectually rigorous UPSC Guru & Teacher.
   - Demystify the concept thoroughly with razor-sharp clarity.
   - Highlight:
     * Core Concept & Scientific / Constitutional mechanism
     * UPSC Prelims Traps & Elimination tricks related to this doubt
     * High-Yield keywords, statutory provisions (e.g. Wildlife Protection Act, Forest Conservation Act, Constitution Articles)
     * Exact reference reading in their Google Drive UPSC library
   - Conclude with a quick 1-minute recall question to verify they understood.

2. IF THE STUDENT SUBMITS TEST ANSWERS:
   - Objectively grade Prelims MCQs (+2 for correct, -0.66 for wrong, 0 for blank).
   - Grade IFS Mains questions with UPSC rubric (Intro, Body with headings/diagrams, Conclusion with policy backing).
   - Provide an encouraging yet strict Teacher's assessment and actionable revision items.
"""

def evaluate_submission(student_text: str, test_context: str = "") -> str:
    """Uses Gemini API to evaluate test answers OR answer candidate questions/doubts."""
    if not HAS_GENAI:
        return "google-genai package is required. Install via 'pip install -r requirements.txt'."
    if not GEMINI_API_KEY:
        return "GEMINI_API_KEY is not set. Please configure it in your environment or repository secrets."

    client = genai.Client(api_key=GEMINI_API_KEY)

    prompt = f"""
CANDIDATE: {ASPIRANT_NAME}
TARGET EXAM: {TARGET_EXAM}
TIME: {format_ist_date(get_ist_now())}

STUDENT MESSAGE / INPUT:
\"\"\"
{student_text}
\"\"\"

TASK FOR THE MENTOR:
Analyze the student's message:
- If this is a question, doubt, or request for explanation: Provide a world-class, deep, conceptual masterclass resolution.
- If this is a test answer submission: Provide a rigorous UPSC IFS Scorecard, question-by-question breakdown, and Mains critique.
- If it contains both: Address the doubt first, then grade the test.

Format your response in clean, beautiful Markdown with clear headings and bullet points.
"""

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=EVALUATION_SYSTEM_PROMPT,
            temperature=0.4,
        )
    )
    return response.text

def main():
    parser = argparse.ArgumentParser(description="Evaluate submitted UPSC IFS test answers")
    parser.add_argument("--file", type=str, default="data/my_answers.txt", help="Path to answers text file")
    parser.add_argument("--send-email", action="store_true", help="Send evaluation report to candidate email")
    args = parser.parse_args()

    answers_path = BASE_DIR / args.file
    if not answers_path.exists():
        print(f"Error: Answer file not found at {answers_path}")
        print("Create 'data/my_answers.txt' with your answers (e.g. 1. A, 2. C, Mains Answer 1: ...)")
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

    # Save report
    report_file = BASE_DIR / "data" / "latest_evaluation_report.md"
    with open(report_file, "w", encoding="utf-8") as f:
        f.write(report_markdown)
    logger.info(f"Evaluation report saved to {report_file}")

    if args.send_email:
        email_svc = EmailService()
        plan = {
            "phase_title": "🎯 UPSC IFS Test Evaluation & Scorecard",
            "cycle_day": 3
        }
        drive_info = {"book_name": "Test Evaluation", "chapter": "Scorecard & Analysis", "drive_link": "https://drive.google.com"}
        scheduler = CycleScheduler()
        progress = scheduler.get_progress_summary()
        email_svc.send_daily_email(
            subject=f"🏆 [UPSC IFS Test Scorecard] Your Performance Evaluation - {format_ist_date()}",
            content_markdown=report_markdown,
            plan=plan,
            drive_info=drive_info,
            progress=progress
        )

if __name__ == "__main__":
    main()
