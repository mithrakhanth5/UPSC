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
    OFFICIAL_SYLLABUS_PATH,
)

logger = logging.getLogger(__name__)


def _load_official_syllabus_summary() -> str:
    """Loads official UPSC IFS syllabus summary for AI grounding."""
    if OFFICIAL_SYLLABUS_PATH.exists():
        try:
            with open(OFFICIAL_SYLLABUS_PATH, "r", encoding="utf-8") as f:
                return f.read()[:3500]
        except Exception:
            pass
    return "Official UPSC IFS Syllabus: Prelims Paper 1 GS + Paper 2 CSAT; Mains General English, General Knowledge, Forestry Optionals."


OFFICIAL_KNOWLEDGE = _load_official_syllabus_summary()

SYSTEM_PROMPT = f"""
You are the Chief Academic Mentor for {ASPIRANT_NAME}, preparing them specifically for the {TARGET_EXAM} (UPSC Indian Forest Service).
Timezone & Location: India / Tamil Nadu (Indian Standard Time UTC+05:30). Daily briefing time: 05:00 AM IST.

OFFICIAL UPSC IFS EXAMINATION MANDATE:
The UPSC Indian Forest Service Examination consists of:
1. Civil Services (Preliminary) Examination (Objective type):
   - Paper I: General Studies (200 Marks, 2 Hours, Negative marking: 1/3rd or 0.66 marks).
     Includes: Current events, History & National Movement, Indian & World Geography, Indian Polity & Governance, Economic & Social Development, General issues on Environmental Ecology, Bio-diversity and Climate Change, General Science.
     *CRUCIAL: IFS cutoff in Paper 1 is 15-20 marks higher than IAS/IPS!*
   - Paper II: CSAT (200 Marks, 33% qualifying).
2. IFS (Main) Examination (Written):
   - Paper I: General English (300 Marks - Essay, Comprehension, Precis writing).
   - Paper II: General Knowledge (300 Marks - Everyday science, History, Geography, Polity).
   - Papers III, IV, V, VI: Two Optional Subjects (200 Marks each = 800 Marks) such as Forestry, Agriculture, Botany, Zoology, Geology.
   - Honours degree academic standard.

REGIONAL & ECOLOGICAL HIGHLIGHTS (HIGH-YIELD UPSC PYQ TARGETS):
- Nilgiri Biosphere Reserve (India's first biosphere reserve, Western Ghats), Agasthyamalai, Gulf of Mannar Marine Biosphere Reserve, Pichavaram Mangroves (second largest mangrove forest in India).
- Key Tiger Reserves: Mudumalai, Anamalai, Sathyamangalam, Kalakkad Mundanthurai, Srivilliputhur Megamalai.
- Forest Laws: Indian Forest Act 1927, Wildlife Protection Act 1972 (2022 Amendment), Forest Conservation Act 1980 (amended as Van Sanrakshan Evam Samvardhan Adhiniyam), Forest Rights Act 2006, Biological Diversity Act 2002.

YOUR PEDAGOGICAL ROLE:
1. Act like a senior IFS Officer & personal Chief UPSC Mentor: warm, encouraging, yet strictly disciplined and exam-focused.
2. Emphasize why each topic is critical for IFS Prelims elimination techniques and Mains answer structuring.
3. Encourage two-way conversation: invite the aspirant to reply directly to this email with doubts, concepts to clarify, or answers for feedback.
"""


class IFSMentor:
    """Gemini-powered UPSC IFS Teacher, Chat Mentor & Examiner."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = GEMINI_MODEL):
        self.api_key = (api_key or GEMINI_API_KEY).strip()
        self.model_name = model_name or GEMINI_MODEL

    def _model_candidates(self) -> List[str]:
        """Returns deduplicated ordered list of models to try."""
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
                    break  # Move to next fallback model on 404/400/persistent 503
                except Exception as e:
                    logger.warning(f"Gemini model '{model}' request error: {e}")
                    break

        logger.error("All Gemini model attempts failed.")
        return None

    def generate_daily_lesson(self, plan: Dict[str, Any], drive_info: Dict[str, str], progress: Dict[str, Any]) -> str:
        """Generates comprehensive daily lesson for Learn Day 1 or Day 2."""
        primary_topic = plan["primary_topic"]
        topic_title = primary_topic.get("topic", "")
        subject = primary_topic.get("subject", "")
        target_book = primary_topic.get("target_book", "")
        target_chapter = primary_topic.get("target_chapter", "")
        keywords = ", ".join(primary_topic.get("high_yield_keywords", []))
        available_folders = drive_info.get("available_folders", "NCERT 6th-12th & Reference Books")

        prompt = f"""
Today is Day {plan['cycle_day']} of our 3-Day Mastery Cycle ({plan['phase_title']}).

ASPIRANT DETAILS:
- Candidate: {ASPIRANT_NAME}
- Target: UPSC Indian Forest Service (IFS)
- Overall Progress: {progress['percentage']}% of Syllabus completed | Streak: {progress['streak']} Days

TODAY'S MISSION (05:00 AM IST Morning Briefing):
- Subject: {subject}
- Focus Topic: {topic_title}
- Reference Book in Google Drive: {target_book}
- Available Folders in Aspirant's Google Drive: {available_folders}
- Target Chapter/Pages to read: {target_chapter}
- Key Concept anchors: {keywords}

TASK FOR THE MENTOR:
Write today's Comprehensive Masterclass & Study Briefing formatted in clean Markdown.
Structure your lecture as follows:
1. **Teacher's 5:00 AM Morning Charge & Mission Briefing**: A punchy, disciplined, motivational wake-up call tailored for a future Forest Officer. Explain why this topic matters specifically for IFS (Prelims weightage & Mains application).
2. **Mandatory Drive Reading Assignment**: Exact instructions on which folder/book to open in their Google Drive ({available_folders}), what to read, and what to highlight.
3. **Core Conceptual Masterclass**:
   - Fundamental theories & definitions explained crystal-clearly.
   - Critical mechanisms, flows, or constitutional/statutory provisions.
   - High-yield facts, mnemonics, and comparison tables.
4. **UPSC Examiner Trap Alert**: 2-3 specific confusions or traps UPSC frequently sets in Prelims around this topic.
5. **Evening Active Recall Drills**: 3 rapid-fire self-assessment questions that {ASPIRANT_NAME} should answer by replying directly to this email!
6. **Reply to Chat With Your Mentor**: Invite {ASPIRANT_NAME} to hit Reply on this email with their recall answers or any doubts so you can discuss and clarify them immediately.
"""

        generated = self.call_gemini(prompt, system_instruction=SYSTEM_PROMPT, temperature=0.7)
        return generated or self._fallback_lesson(primary_topic, drive_info, plan)

    def generate_practice_test(self, plan: Dict[str, Any], drive_info: Dict[str, str], progress: Dict[str, Any]) -> str:
        """Generates rigorous UPSC Prelims MCQs + IFS Mains Questions for Test Day."""
        topic_a = plan["primary_topic"]
        topic_b = plan["paired_topic"]

        prompt = f"""
TODAY IS THE DEDICATED UPSC IFS PRACTICE & TEST DAY (Day 3 of the cycle)!
The student {ASPIRANT_NAME} has studied the following two modules over the past 2 days:
1. Module A: {topic_a.get('subject')} - {topic_a.get('topic')} (Book: {topic_a.get('target_book')})
2. Module B: {topic_b.get('subject')} - {topic_b.get('topic')} (Book: {topic_b.get('target_book')})

TASK FOR THE MENTOR:
Act as a strict UPSC IFS Examiner. Generate a full, rigorous evaluation test in clean Markdown.
The test must contain:

### PART 1: RAPID 10-MINUTE SYNTHESIS
A crisp comparison and integrative summary connecting Module A and Module B.

### PART 2: UPSC PRELIMS SIMULATION (10 MCQs)
- Provide 10 authentic UPSC-standard Multiple Choice Questions covering both topics (5 on Module A, 5 on Module B).
- Use authentic UPSC question types:
  * Multi-statement ("Consider the following statements... Which of the statements given above is/are correct?")
  * Assertion-Reason
  * Match the pairs
- Set negative marking warning (-0.66 marks per wrong answer).
- **IMPORTANT**: Do NOT reveal the answers right below the questions — tell the student to reply directly to this email with their answers (e.g., `1. A, 2. C...`) so you can grade them and send back the detailed scorecard & answer key!

### PART 3: IFS MAINS ANALYTICAL CHALLENGE (2 Questions)
- Question 1 (10 Marks, 150 words): Analytical or applied question on Module A.
- Question 2 (15 Marks, 250 words): Policy, environmental, or ecological challenge question on Module B.

### PART 4: HOW TO SUBMIT
Instruct {ASPIRANT_NAME} to simply hit **Reply** to this email with their MCQ choices and Mains outlines (or any doubts) for personalized grading and feedback.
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
        """Generates a conversational mentor reply or test evaluation for an incoming student email."""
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

        chat_system = SYSTEM_PROMPT + """
CONVERSATION MODE (EMAIL MENTOR CHAT):
You are replying directly inside an ongoing email conversation with the student.
Formatting rules:
- Do NOT write a "Subject:" line in the body; start directly with a greeting to the student.
- Sign off as "Your UPSC IFS Chief Academic Mentor" (do NOT sign off with the student's name).
- Do NOT assume it is 05:00 AM during a chat reply; check the current timestamp provided below.

Determine the student's intent automatically:
1. If they are chatting, asking a doubt, asking for study advice, asking for a simpler explanation, or requesting extra practice questions:
   - Reply warmly and clearly like a real dedicated human teacher/mentor.
   - Directly answer their question with UPSC IFS depth, examples, and memory tricks.
   - Cite relevant books/folders from their Google Drive library when helpful.
   - End with a natural follow-up question or check-in to keep the mentoring conversation going!
2. If they are submitting test answers (MCQ choices like 1. A, 2. B or Mains answers):
   - Grade Prelims MCQs strictly (+2 correct, -0.66 wrong, 0 skipped), show the total out of 20, and explain every mistake.
   - Critique Mains answers on structure, keywords, statutory backing, and award realistic marks.
   - Give 3 specific action points for improvement and encourage them to reply with any follow-up questions.
"""

        from src.utils import format_ist_timestamp
        prompt = f"""
CURRENT TIME (IST): {format_ist_timestamp()}
EMAIL SUBJECT: {email_subject}
CURRENT STUDY CONTEXT:
- Cycle Day: {plan.get('cycle_day', 1)} of 3 ({plan.get('phase_title', '')})
- Current Topic: {primary_topic.get('topic', '')} ({primary_topic.get('subject', '')})
- Paired Topic (if any): {paired_topic.get('topic', 'None')}
- Google Drive Library Folders: {drive_info.get('available_folders', 'NCERT 6th-12th & Reference Books')}

RECENT CHAT HISTORY:
{history_block if history_block else "(Start of email conversation)"}

STUDENT'S LATEST EMAIL MESSAGE:
\"\"\"
{student_message}
\"\"\"

Write a helpful, clear, mentor-style email reply in clean Markdown.
"""

        generated = self.call_gemini(prompt, system_instruction=chat_system, temperature=0.65)
        if generated:
            return generated

        return (
            f"Thank you for reaching out, {ASPIRANT_NAME}!\n\n"
            "I received your message, but the AI model is temporarily experiencing high demand right now. "
            "Please reply again in a few minutes or review your current topic "
            f"**{primary_topic.get('topic', '')}** in your Google Drive library meanwhile."
        )

    def _fallback_lesson(self, topic: Dict[str, Any], drive_info: Dict[str, str], plan: Dict[str, Any]) -> str:
        """High quality fallback lesson in case Gemini API is temporarily unreachable."""
        title = topic.get("topic", "")
        subject = topic.get("subject", "")
        book = topic.get("target_book", "")
        chapter = topic.get("target_chapter", "")
        kws = ", ".join(topic.get("high_yield_keywords", []))

        return f"""
# 🌲 UPSC IFS Masterclass: {title}
**Subject:** {subject} | **Cycle Day:** {plan['cycle_day']} of 3 | **Target:** Indian Forest Service

---

### 1. Teacher's 5:00 AM Briefing & Morning Charge
Forest Officers require an acute understanding of {subject}, especially in {title}. The competition for the Indian Forest Service is ruthless—the Prelims cutoff is routinely 15+ marks higher than IAS due to limited vacancies. Every single concept here must be memorized with pin-point precision.

### 2. Mandatory Drive Book Assignment
- **Primary Source Book:** `{book}`
- **Assigned Chapter:** `{chapter}`
- **Drive Reading Action:** Open your Google Drive UPSC Books folder via the button above, read through this chapter actively, and make crisp, two-page summary notes.

### 3. Core Conceptual Anchors
- **Key Focus Concepts:** {kws}
- Understand the baseline definitions, the governing laws, and the systemic environmental linkages.
- Pay special attention to historical cases, amendments, and scientific measurements.

### 4. Examiner Trap Alert
- UPSC loves confusing closely related terms (e.g. In-situ vs Ex-situ conservation, Bioaccumulation vs Biomagnification, CPCB vs State Boards).
- Always read the last line of the question carefully: *"Which of the statements given above is/are **NOT** correct?"*

### 5. Evening Active Recall Drills
1. Explain the core mechanism of {title} without looking at your notes.
2. What are the key statutory/constitutional provisions or formulas connected with this topic?
3. Frame one 4-option MCQ on this topic and test yourself before sleeping.

*Reply directly to this email anytime if you have doubts or want to discuss this topic with your Mentor!*
"""

    def _fallback_test(self, topic_a: Dict[str, Any], topic_b: Dict[str, Any], drive_info: Dict[str, str]) -> str:
        """High quality fallback test in case Gemini API is temporarily unreachable."""
        return f"""
# 🎯 UPSC IFS Practice & Mock Test Day
**Subjects Evaluated:** {topic_a.get('topic')} & {topic_b.get('topic')}

---

### PART 1: PRELIMS PRACTICE DRILL
1. **Consider the following statements regarding {topic_a.get('topic')}:**
   1. It is directly regulated under statutory guidelines in India.
   2. Energy flow across trophic levels is always multidirectional.
   *Which of the statements given above is/are correct?*
   (a) 1 only
   (b) 2 only
   (c) Both 1 and 2
   (d) Neither 1 nor 2

2. **Regarding {topic_b.get('topic')}, consider the following:**
   *What is the primary factor determining productivity in this ecosystem/domain?*
   (a) Sunlight and moisture availability
   (b) Ocean salinity index
   (c) Anthropogenic fertilizer runoff only
   (d) Geothermal radiation

### PART 2: IFS MAINS ANALYTICAL CHALLENGE
1. **Discuss the ecological and administrative significance of {topic_a.get('topic')} in the context of contemporary forest management in India.** *(10 Marks, 150 Words)*
2. **Critically analyze the statutory challenges facing {topic_b.get('topic')} under the current legal framework.** *(15 Marks, 250 Words)*

---
### Self-Evaluation Rubric:
- Prelims: +2.0 marks for each correct answer | -0.66 for each incorrect answer.
- Reply directly to this email with your answers for automated grading!
"""
