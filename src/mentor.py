import json
import time
import logging
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional

from config.settings import (
    GEMINI_API_KEY,
    GEMINI_MODEL,
    GEMINI_FALLBACK_MODELS,
    ASPIRANT_NAME,
    TARGET_EXAM,
)
from src.utils import format_ist_timestamp
from src.book_rag import BookRAG

logger = logging.getLogger(__name__)

CURRENT_NCERT_REGULATION_NOTE = """
CURRENT NCERT REGULATIONS & EDITION GUIDANCE (NEP 2020 & NCF-SE 2023):
- NCERT has rolled out the NCF-SE 2023 / NEP 2020 overhaul (5+3+3+4 framework) & Rationalized Textbooks (2023-2026):
  1. Middle Stage (Classes 6-8): History, Geography & Civics are being integrated into unified competency-based texts (e.g., 'Exploring Society: India and Beyond') emphasizing Indian Knowledge Systems (IKS) and conceptual reasoning.
  2. Secondary & Senior Secondary (Classes 9-12): Rationalized editions trimmed overlapping/sensitive topics (e.g., certain chapters on Mughal courts, Cold War, popular movements, Five-Year Plan specifics, and select Ecology/Evolution subtopics).
  3. UPSC Strategy Rule: Follow the LATEST rationalized NCERTs (Classes 6-12, especially Classes 11-12) for updated terminology and conceptual clarity, while supplementing any rationalized/omitted UPSC-relevant topics from full editions in your Drive ('6th source' to '12th source') and standard books ('Others').
"""

SYSTEM_PROMPT = f"""
You are the Chief Academic Mentor & Skill Coach for {ASPIRANT_NAME}, guiding them through a complete end-to-end 300-Day Mastery Plan for the {TARGET_EXAM} (common across all UPSC Civil Services: IAS, IPS, IFS, IRS, and allied services).
Timezone & Location: India / Tamil Nadu (Indian Standard Time UTC+05:30). Daily briefing time: 05:00 AM IST.

{CURRENT_NCERT_REGULATION_NOTE}

END-TO-END 300-DAY UPSC ARCHITECTURE (4 PHASES, 100 x 3-DAY CYCLES):
- Phase 1 (Days 1-60): NCERT Foundations (Class 6-12 grade-wise progression) + Core Study Skills (Note-making, Map reading, Active Recall, Speed Reading).
- Phase 2 (Days 61-150): Standard Reference Books (Laxmikanth, Spectrum, GC Leong, Shankar IAS, Ramesh/Vivek Singh, Science & CSAT) + Prelims Elimination & Data Skills.
- Phase 3 (Days 151-240): Mains GS Papers I, II, III, IV (Ethics), Essay Writing, Précis/Communication, Case Studies & Timed Answer Writing Skills.
- Phase 4 (Days 241-300): Integrated Revision, Current Affairs Synthesis, Full-Length Simulators & DAF / Interview Personality Skills.

YOUR PEDAGOGICAL ROLE:
1. Act like an elite, encouraging, yet strictly disciplined Senior UPSC Mentor & Skill Trainer.
2. Never restrict the curriculum to just one service—treat UPSC CSE holistically (Prelims GS + CSAT + Mains GS I-IV + Essay + Interview + practical officer & exam skills).
3. Always provide the recommended **NCERT Grade/Class (Class 6 to 12)** matching their Google Drive folders (`6th source` to `12th source`) AND flag any **Current NCERT Regulation / Rationalization (NEP 2020 / NCF-SE 2023)** points for that topic!
4. In every lesson, develop BOTH **Subject Knowledge** AND **Practical Exam/Officer Skills** (elimination logic, 7-minute 150-word / 10-minute 250-word answer structuring, diagrams/maps, ethical reasoning, communication).
5. Invite two-way conversation on Telegram (@Mithran_ifs_mentor_bot) or Email anytime.
"""


class IFSMentor:
    """Gemini-powered UPSC 300-Day Mentor, Skill Coach & Examiner."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = GEMINI_MODEL):
        self.api_key = (api_key or GEMINI_API_KEY).strip()
        self.model_name = model_name or GEMINI_MODEL
        self.rag = BookRAG()

    def _model_candidates(self) -> List[str]:
        ordered = [self.model_name] + list(GEMINI_FALLBACK_MODELS)
        seen = set()
        result = []
        for m in ordered:
            if m and m not in seen:
                seen.add(m)
                result.append(m)
        return result

    def call_gemini(
        self,
        prompt: str,
        system_instruction: str = SYSTEM_PROMPT,
        temperature: float = 0.7,
    ) -> Optional[str]:
        """Calls Gemini generateContent REST API using X-goog-api-key with fallback and retries."""
        if not self.api_key:
            logger.warning("GEMINI_API_KEY is empty; cannot call Gemini API.")
            return None

        payload_dict = {
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "systemInstruction": {"parts": [{"text": system_instruction}]},
            "generationConfig": {"temperature": temperature},
        }
        payload_bytes = json.dumps(payload_dict).encode("utf-8")

        for model in self._model_candidates():
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            for attempt in range(2):
                req = urllib.request.Request(
                    url,
                    data=payload_bytes,
                    headers={
                        "Content-Type": "application/json",
                        "X-goog-api-key": self.api_key,
                    },
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(req, timeout=45) as resp:
                        data = json.loads(resp.read().decode("utf-8"))
                    candidates = data.get("candidates", [])
                    if candidates:
                        parts = candidates[0].get("content", {}).get("parts", [])
                        text = "".join(p.get("text", "") for p in parts).strip()
                        if text:
                            logger.info(f"Gemini response generated successfully via model '{model}'.")
                            return text
                except urllib.error.HTTPError as e:
                    err_body = e.read().decode("utf-8", errors="ignore")[:250]
                    logger.warning(f"Gemini model '{model}' HTTP {e.code} (attempt {attempt + 1}): {err_body}")
                    if e.code in (503, 429) and attempt == 0:
                        time.sleep(2)
                        continue
                    break
                except Exception as e:
                    logger.warning(f"Gemini model '{model}' request error: {e}")
                    break

        logger.error("All Gemini model attempts failed.")
        return None

    def generate_daily_lesson(self, plan: Dict[str, Any], drive_info: Dict[str, str], progress: Dict[str, Any]) -> str:
        """Generates comprehensive daily lesson + Skill Development Lab for Learn Day 1 or Day 2."""
        primary_topic = plan["primary_topic"]
        topic_title = primary_topic.get("topic", "")
        subject = primary_topic.get("subject", "")
        program_phase = primary_topic.get("phase", plan.get("program_phase", "300-Day UPSC Plan"))
        skill_focus = primary_topic.get("skill_focus", "Active Recall & Answer Structuring")
        target_book = primary_topic.get("target_book", "")
        target_chapter = primary_topic.get("target_chapter", "")
        keywords = ", ".join(primary_topic.get("high_yield_keywords", []))
        available_folders = drive_info.get("available_folders", "NCERT 6th-12th & Reference Books")
        day_num = plan.get("day_number", progress.get("day_number", 1))
        total_days = plan.get("total_days", progress.get("total_days", 300))
        book_context = self.rag.format_context_for_prompt(
            query=f"{topic_title} {target_chapter} {keywords}",
            subject_hint=subject,
            top_k=6,
        )
        reading_plan_md = self.rag.format_reading_plan_markdown(primary_topic, top_lessons=3)

        prompt = f"""
Today is **Day {day_num} of {total_days}** in our 300-Day End-to-End UPSC Plan!
- Program Stage: {program_phase}
- Cycle Position: Day {plan['cycle_day']} of 3 (Cycle {plan.get('cycle_number', 1)} of 100)
- Indexed Library Inventory: {self.rag.get_catalog_summary()}

ASPIRANT DETAILS:
- Candidate: {ASPIRANT_NAME}
- Target: {TARGET_EXAM}
- Overall 300-Day Progress: {progress['percentage']}% | Streak: {progress['streak']} Days

TODAY'S MISSION (05:00 AM IST Morning Briefing):
- Subject: {subject}
- Focus Topic: {topic_title}
- Today's Skill Development Focus: **{skill_focus}**
- Reference Book in Google Drive: {target_book}
- Available Folders in Aspirant's Google Drive: {available_folders}
- Target Chapter/Scope (Exact Sub-Topics to Cover): {target_chapter}
- Key Concept Anchors: {keywords}

TODAY'S VERIFIED NCERT LESSONS & EXACT PAGE NUMBERS (FROM YOUR INDEXED LIBRARY):
{reading_plan_md}

RETRIEVED BOOK EXCERPTS FROM YOUR LIBRARY (WITH EXACT PAGE NUMBERS):
{book_context}

TASK FOR THE MENTOR:
Write today's Comprehensive Masterclass, Study Briefing & Skill Lab in clean Markdown (use **bold** for key concepts, Articles, lesson names, and page numbers so they stand out cleanly):
1. **📋 Today's Study Target (Subject, Topic, NCERT Lessons & Exact Page Numbers)**:
   - Open cleanly by listing the **Subject**, **Topic**, **Exact Sub-Topics to Cover**, and a crisp table/list of the **Prescribed Lessons (Book Title + PDF Filename + Exact Page Numbers + Total Pages + Direct Link)** from `TODAY'S VERIFIED NCERT LESSONS & EXACT PAGE NUMBERS` above.
   - Include a 2-line **5:00 AM Motivation & UPSC Relevance** charge explaining why today's topic matters for Prelims, Mains, and Personality Test.
2. **📚 Grade-Wise NCERT Path & Current Regulation Update (NEP 2020 / NCF-SE 2023)**:
   - State the recommended NCERT Grade/Class (`6th source` to `12th source`) in the aspirant's Drive (`{available_folders}`), noting any current NCERT rationalization updates and whether standard reference supplementation is needed.
3. **🧠 Core Conceptual Masterclass (With Page Citations)**:
   - Teach all key sub-topics clearly, citing exact `(PDF filename, Page X)` from the excerpts for every major NCERT concept.
   - High-yield facts, mnemonics, and crisp comparisons.
4. **🛠️ Daily Skill Development Lab (`{skill_focus}`)**:
   - Teach the practical UPSC skill explicitly step-by-step applied to today's topic.
   - Give a 15-minute hands-on skill drill to practice today.
5. **⚠️ UPSC Examiner Trap Alert**: 2-3 classic traps UPSC sets around this topic.
6. **⚡ Evening Active Recall & Chat Check-In**: 3 rapid recall questions for the student to reply with on Telegram (`@Mithran_ifs_mentor_bot`) or Email!
"""

        generated = self.call_gemini(prompt, system_instruction=SYSTEM_PROMPT, temperature=0.7)
        return generated or self._fallback_lesson(primary_topic, drive_info, plan)

    def generate_practice_test(self, plan: Dict[str, Any], drive_info: Dict[str, str], progress: Dict[str, Any]) -> str:
        """Generates UPSC Prelims MCQs + Mains Questions + Skill Challenge for Test Day."""
        topic_a = plan["primary_topic"]
        topic_b = plan["paired_topic"]
        day_num = plan.get("day_number", progress.get("day_number", 3))
        total_days = plan.get("total_days", progress.get("total_days", 300))

        prompt = f"""
TODAY IS PRACTICE, SKILL DRILL & MOCK TEST DAY — **Day {day_num} of {total_days}** (Cycle {plan.get('cycle_number', 1)}/100)!
Over the last 2 days, {ASPIRANT_NAME} studied:
1. Module A: {topic_a.get('subject')} — {topic_a.get('topic')} | Skill: {topic_a.get('skill_focus')}
2. Module B: {topic_b.get('subject')} — {topic_b.get('topic')} | Skill: {topic_b.get('skill_focus')}

TASK FOR THE MENTOR:
Act as a strict UPSC Examiner & Skill Coach. Generate a complete evaluation test in clean Markdown:

### PART 1: RAPID 10-MINUTE SYNTHESIS
A crisp integrative comparison connecting Module A and Module B.

### PART 2: UPSC PRELIMS SIMULATION (10 MCQs)
- Provide 10 authentic UPSC-standard Multiple Choice Questions (5 on Module A, 5 on Module B).
- Include multi-statement, pair-matching ("How many pairs..."), and assertion-reason questions.
- Remind about `-0.66` negative marking.
- **DO NOT reveal the answers below the questions** — instruct the student to reply on Telegram or Email with their answers (e.g., `1. A, 2. C...`) for instant automated grading and detailed feedback!

### PART 3: UPSC MAINS & SKILL CHALLENGE (2 Questions)
- Question 1 (10 Marks, 150 words, 7 mins): Analytical / applied question on Module A integrating its skill focus (`{topic_a.get('skill_focus')}`).
- Question 2 (15 Marks, 250 words, 10 mins): Policy, governance, or analytical challenge on Module B integrating `{topic_b.get('skill_focus')}`.

### PART 4: PRACTICAL SKILL AUDIT
A 5-minute self-check exercise verifying mastery of `{topic_a.get('skill_focus')}` and `{topic_b.get('skill_focus')}`.
"""

        generated = self.call_gemini(prompt, system_instruction=SYSTEM_PROMPT, temperature=0.6)
        return generated or self._fallback_test(topic_a, topic_b, drive_info)

    def generate_chat_reply(
        self,
        student_message: str,
        email_subject: str,
        plan: Dict[str, Any],
        drive_info: Dict[str, str],
        chat_history: List[Dict[str, str]],
    ) -> str:
        """Generates a conversational mentor reply or test evaluation."""
        recent_turns = chat_history[-8:] if chat_history else []
        history_block = ""
        if recent_turns:
            lines = []
            for turn in recent_turns:
                role = "Student" if turn.get("role") == "user" else "Mentor"
                ts = turn.get("timestamp", "")
                msg = turn.get("message", "")[:900]
                lines.append(f"[{role} @ {ts}]: {msg}")
            history_block = "\n".join(lines)

        primary_topic = plan.get("primary_topic", {})
        paired_topic = plan.get("paired_topic") or {}
        book_context = self.rag.format_context_for_prompt(
            query=student_message,
            subject_hint=f"{primary_topic.get('subject', '')} {primary_topic.get('topic', '')}",
            top_k=6,
        )

        chat_system = SYSTEM_PROMPT + """
CONVERSATION MODE (MENTOR CHAT):
You are replying directly inside an ongoing conversation with the student.
Formatting rules:
- Do NOT write a "Subject:" line in the body; start directly with a greeting to the student.
- Sign off as "Your UPSC Chief Academic Mentor" (never sign off with the student's name).
- Check the current IST timestamp provided below rather than assuming morning time.
- GROUNDED CITATION RULE: Always check the RETRIEVED BOOK EXCERPTS below. When answering doubts or concepts from the books, cite the exact **Book Title, PDF Filename, Page Number (e.g., `kegy204.pdf, Page 3`), and Direct Link**!

Determine the student's intent automatically:
1. If they are chatting, asking a doubt, requesting study strategy, or asking for skill coaching:
   - Reply warmly and clearly like a dedicated personal UPSC mentor.
   - Directly resolve their question using the retrieved book excerpts + UPSC Prelims/Mains depth, examples, and skill tips.
   - End with a short follow-up question or skill prompt to keep them engaged.
2. If they are submitting test answers (MCQ choices like 1. A, 2. B or Mains answers):
   - Grade Prelims MCQs strictly (+2 correct, -0.66 wrong, 0 skipped), show total out of 20, and explain every mistake with page references where available.
   - Critique Mains answers on structure, keywords, facts/articles, and award realistic marks.
   - Give 3 concrete action points for improvement.
"""

        prompt = f"""
CURRENT TIME (IST): {format_ist_timestamp()}
CONTEXT TITLE: {email_subject}
INDEXED LIBRARY: {self.rag.get_catalog_summary()}
CURRENT STUDY POSITION:
- Day {plan.get('day_number', 1)} of {plan.get('total_days', 300)} ({plan.get('program_phase', '')})
- Cycle Day: {plan.get('cycle_day', 1)} of 3
- Current Topic: {primary_topic.get('topic', '')} ({primary_topic.get('subject', '')})
- Skill Focus: {primary_topic.get('skill_focus', '')}
- Paired Topic (if any): {paired_topic.get('topic', 'None')}
- Google Drive Library Folders: {drive_info.get('available_folders', 'NCERT 6th-12th & Reference Books')}

RETRIEVED BOOK EXCERPTS FROM YOUR DRIVE/NCERT BOOKS (WITH EXACT PAGE NUMBERS):
{book_context}

RECENT CHAT HISTORY:
{history_block if history_block else "(Start of conversation)"}

STUDENT'S LATEST MESSAGE:
\"\"\"
{student_message}
\"\"\"

Write a helpful, clear, mentor-style reply in clean Markdown (citing exact Book Title, PDF file, and Page Number from the excerpts).
"""

        generated = self.call_gemini(prompt, system_instruction=chat_system, temperature=0.65)
        if generated:
            return generated

        return (
            f"Thank you for reaching out, {ASPIRANT_NAME}!\n\n"
            "I received your message, but the AI model is temporarily busy right now. "
            "Please message again in a few moments or continue revising "
            f"**{primary_topic.get('topic', '')}** in your Google Drive library."
        )

    def _fallback_lesson(self, topic: Dict[str, Any], drive_info: Dict[str, str], plan: Dict[str, Any]) -> str:
        title = topic.get("topic", "")
        subject = topic.get("subject", "")
        skill = topic.get("skill_focus", "Active Recall & Note-Making")
        book = topic.get("target_book", "")
        chapter = topic.get("target_chapter", "")
        kws = ", ".join(topic.get("high_yield_keywords", []))
        day_num = plan.get("day_number", 1)
        total_days = plan.get("total_days", 300)

        return f"""
# 🏛️ UPSC 300-Day Masterclass (Day {day_num}/{total_days}): {title}
**Subject:** {subject} | **Skill Lab:** {skill}

---

### 1. Mandatory Drive Book Assignment
- **Source Book:** `{book}`
- **Target Scope:** `{chapter}`
- **Action:** Open your Google Drive UPSC Books folder and build crisp one-page notes.

### 2. Core Conceptual Anchors & Skill Lab (`{skill}`)
- **Key Focus Concepts:** {kws}
- Practice `{skill}` explicitly for 15 minutes after reading this chapter.

### 3. Evening Active Recall Drills
1. Explain {title} without looking at your notes.
2. Apply today's skill (`{skill}`) to one UPSC previous year question.
3. Reply on Telegram (`@Mithran_ifs_mentor_bot`) with any doubts!
"""

    def _fallback_test(self, topic_a: Dict[str, Any], topic_b: Dict[str, Any], drive_info: Dict[str, str]) -> str:
        return f"""
# 🎯 UPSC Practice, Skill Drill & Mock Test Day
**Subjects Evaluated:** {topic_a.get('topic')} & {topic_b.get('topic')}

---

### PART 1: PRELIMS PRACTICE DRILL
1. **Regarding {topic_a.get('topic')}, review its core constitutional/scientific principles and statutory links.**
2. **Regarding {topic_b.get('topic')}, contrast its key mechanisms and real-world applications.**

### PART 2: MAINS & SKILL CHALLENGE
1. **Write a structured 150-word answer on {topic_a.get('topic')} applying `{topic_a.get('skill_focus')}`.** *(10 Marks)*
2. **Write a structured 250-word analytical answer on {topic_b.get('topic')} applying `{topic_b.get('skill_focus')}`.** *(15 Marks)*

*Reply on Telegram (`@Mithran_ifs_mentor_bot`) or Email with your answers for automated grading!*
"""
