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
You are the Senior UPSC Indian Forest Service (IFS) Evaluator and Academic Mentor.
Your role:
1. Objectively evaluate the student's submitted answers for the UPSC IFS Practice Test.
2. For Prelims MCQs:
   - Grade each question (+2 for correct, -0.66 for incorrect, 0 for unattempted).
   - Compute total Prelims score out of 20 marks.
   - Explain why wrong choices were picked and the conceptual fix.
3. For IFS Mains Questions:
   - Evaluate according to UPSC Mains criteria: Content relevance, conceptual depth, structure (Intro, Body with sub-headings/diagram points, Conclusion with policy/statutory backing), and word limit adherence.
   - Award realistic marks (e.g. 5/10, 8.5/15).
4. Provide an encouraging yet uncompromising Teacher's Assessment and 3 concrete action items for revision.
"""

def evaluate_submission(answers_text: str, test_context: str = "") -> str:
    """Uses Gemini API to evaluate candidate's submitted test answers."""
    if not HAS_GENAI:
        return "google-genai package is required for automated evaluation. Install via 'pip install -r requirements.txt'."
    if not GEMINI_API_KEY:
        return "GEMINI_API_KEY is not set. Please configure it in your environment or repository secrets."

    client = genai.Client(api_key=GEMINI_API_KEY)

    prompt = f"""
CANDIDATE NAME: {ASPIRANT_NAME}
TARGET EXAM: {TARGET_EXAM}
DATE: {format_ist_date(get_ist_now())}

TEST CONTEXT / QUESTIONS:
{test_context if test_context else "Latest cycle test covering recent two modules (Ecology, Biomes, Geography, or Polity)."}

CANDIDATE'S SUBMITTED ANSWERS:
\"\"\"
{answers_text}
\"\"\"

TASK:
Provide a rigorous, detailed UPSC IFS Test Scorecard and Evaluation Report formatted in clean Markdown.
Include:
1. Executive Score Summary (Prelims Score / 20, Mains Score / 25, Overall Percentage)
2. Question-by-Question Prelims Breakdown (Correct/Incorrect, Key Traps missed)
3. Mains Answer Critique (Strengths, Weaknesses, Missing Keywords / Cases / Articles)
4. Mentor's Prescriptive Action Plan for the candidate before the next cycle begins.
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
