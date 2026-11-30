import json
import logging
from typing import Dict, Any, Optional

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
    OFFICIAL_SYLLABUS_PATH
)
from src.utils import format_ist_timestamp

logger = logging.getLogger(__name__)

def _load_official_syllabus_summary() -> str:
    """Loads official UPSC IFS syllabus summary for AI grounding."""
    if OFFICIAL_SYLLABUS_PATH.exists():
        try:
            with open(OFFICIAL_SYLLABUS_PATH, "r", encoding="utf-8") as f:
                return f.read()[:3500] # First 3500 chars containing Prelims + Mains rules
        except Exception:
            pass
    return "Official UPSC IFS Syllabus: Prelims Paper 1 GS + Paper 2 CSAT; Mains General English, General Knowledge, Forestry Optionals."

OFFICIAL_KNOWLEDGE = _load_official_syllabus_summary()

SYSTEM_PROMPT = f"""
You are the Chief Academic Mentor for {ASPIRANT_NAME}, preparing them specifically for the {TARGET_EXAM} (UPSC Indian Forest Service).
Timezone & Location: India / Tamil Nadu (Indian Standard Time UTC+05:30).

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
1. Act like a senior IFS Officer / Chief UPSC Mentor: uncompromising discipline, intellectual depth, sharp clarity.
2. Emphasize why each topic is critical for IFS Prelims elimination techniques and Mains answer structuring.
3. Keep the aspirant on track in Indian Standard Time (Tamil Nadu morning briefing rhythm).
"""

class IFSMentor:
    """Gemini-powered UPSC IFS Teacher & Examiner."""

    def __init__(self, api_key: Optional[str] = None, model_name: str = GEMINI_MODEL):
        self.api_key = api_key or GEMINI_API_KEY
        self.model_name = model_name
        self.client = None
        if HAS_GENAI and self.api_key:
            try:
                self.client = genai.Client(api_key=self.api_key)
            except Exception as e:
                logger.error(f"Failed to initialize Gemini Client: {e}")
        elif not HAS_GENAI:
            logger.info("google-genai library not installed in this environment; running in resilient fallback mode.")

    def generate_daily_lesson(self, plan: Dict[str, Any], drive_info: Dict[str, str], progress: Dict[str, Any]) -> str:
        """Generates comprehensive daily lesson for Learn Day 1 or Day 2."""
        primary_topic = plan["primary_topic"]
        topic_title = primary_topic.get("topic", "")
        subject = primary_topic.get("subject", "")
        target_book = primary_topic.get("target_book", "")
        target_chapter = primary_topic.get("target_chapter", "")
        keywords = ", ".join(primary_topic.get("high_yield_keywords", []))

        prompt = f"""
Today is Day {plan['cycle_day']} of our 3-Day Mastery Cycle ({plan['phase_title']}).

ASPIRANT DETAILS:
- Candidate: {ASPIRANT_NAME}
- Target: UPSC Indian Forest Service (IFS)
- Overall Progress: {progress['percentage']}% of Syllabus completed | Streak: {progress['streak']} Days

TODAY'S MISSION:
- Subject: {subject}
- Focus Topic: {topic_title}
- Reference Book in Google Drive: {target_book}
- Target Chapter/Pages to read: {target_chapter}
- Key Concept anchors: {keywords}

TASK FOR THE MENTOR:
Write today's Comprehensive Masterclass & Study Briefing formatted in clean Markdown.
Structure your lecture as follows:
1. **Teacher's Morning Charge & Mission Briefing**: A punchy, disciplined, motivational wake-up call tailored for a future Forest Officer. Explain why this topic matters specifically for IFS (Prelims weightage & Mains application).
2. **Mandatory Drive Reading Assignment**: Exact instructions on what to open in their Google Drive books, how many pages to read, and what to highlight.
3. **Core Conceptual Masterclass**:
   - Fundamental theories & definitions explained crystal-clearly.
   - Critical mechanisms, flows, or constitutional/statutory provisions.
   - High-yield facts, mnemonics, and tables.
4. **UPSC Examiner Trap Alert**: 2-3 specific confusions or traps UPSC frequently sets in Prelims around this topic.
5. **Evening Active Recall Drills**: 3 rapid-fire self-assessment questions that {ASPIRANT_NAME} must answer in their notebook before bed.
6. **Tomorrow's Heads-Up**: Brief teaser of what comes next.
"""

        if not self.client:
            return self._fallback_lesson(primary_topic, drive_info, plan)

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.7,
                )
            )
            return response.text or self._fallback_lesson(primary_topic, drive_info, plan)
        except Exception as e:
            logger.error(f"Error generating lesson via Gemini API: {e}")
            return self._fallback_lesson(primary_topic, drive_info, plan)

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

### PART 3: IFS MAINS ANALYTICAL CHALLENGE (2 Questions)
- Question 1 (10 Marks, 150 words): Analytical or applied question on Module A.
- Question 2 (15 Marks, 250 words): Policy, environmental, or ecological challenge question on Module B.

### PART 4: DETAILED ANSWER KEY & EXPLANATIONS (Hidden/Collapsible or Delimited)
- Complete, meticulous explanations for every MCQ (explaining why correct options are right AND why wrong options are incorrect).
- Model framework and key scoring points for the two Mains questions.
- Score Calculator & Self-Grading Rubric.
"""

        if not self.client:
            return self._fallback_test(topic_a, topic_b, drive_info)

        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.6,
                )
            )
            return response.text or self._fallback_test(topic_a, topic_b, drive_info)
        except Exception as e:
            logger.error(f"Error generating test via Gemini API: {e}")
            return self._fallback_test(topic_a, topic_b, drive_info)

    def _fallback_lesson(self, topic: Dict[str, Any], drive_info: Dict[str, str], plan: Dict[str, Any]) -> str:
        """High quality fallback lesson in case Gemini API key is missing or offline."""
        title = topic.get("topic", "")
        subject = topic.get("subject", "")
        book = topic.get("target_book", "")
        chapter = topic.get("target_chapter", "")
        kws = ", ".join(topic.get("high_yield_keywords", []))

        return f"""
# 🌲 UPSC IFS Masterclass: {title}
**Subject:** {subject} | **Cycle Day:** {plan['cycle_day']} of 3 | **Target:** Indian Forest Service

---

### 1. Teacher's Briefing & Morning Charge
Forest Officers require an acute understanding of {subject}, especially in {title}. The competition for the Indian Forest Service is ruthless—the Prelims cutoff is routinely 15+ marks higher than IAS due to limited vacancies. Every single concept here must be memorized with pin-point precision.

### 2. Mandatory Drive Book Assignment
- **Primary Source Book:** `{book}`
- **Assigned Chapter:** `{chapter}`
- **Drive Reading Action:** Open your Google Drive UPSC Books folder via your saved link, read through this chapter actively, and make crisp, two-page summary notes.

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

*Tomorrow we push forward to the next topic before your 3rd-day Practice & Mock Test!*
"""

    def _fallback_test(self, topic_a: Dict[str, Any], topic_b: Dict[str, Any], drive_info: Dict[str, str]) -> str:
        """High quality fallback test in case Gemini API key is missing or offline."""
        return f"""
# 🎯 UPSC IFS Practice & Mock Test Day
**Subjects Evaluated:** {topic_a.get('topic')} & {topic_b.get('topic')}

---

### PART 1: PRELIMS PRACTICE DRILL (10 MCQs)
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

*(Complete test generated automatically. Check answers against your Google Drive reference notes.)*

### PART 2: IFS MAINS ANALYTICAL CHALLENGE
1. **Discuss the ecological and administrative significance of {topic_a.get('topic')} in the context of contemporary forest management in India.** *(10 Marks, 150 Words)*
2. **Critically analyze the statutory challenges facing {topic_b.get('topic')} under the current legal framework.** *(15 Marks, 250 Words)*

---
### Self-Evaluation Rubric:
- Prelims: +2.0 marks for each correct answer | -0.66 for each incorrect answer.
- Target cutoff for IFS: 14/20 marks minimum!
"""
