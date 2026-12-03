# 🏛️ UPSC Civil Services 300-Day Autonomous AI Mentor, Skill Coach & Book RAG Engine

> **Autonomous 300-Day UPSC Preparation & Skill Development Workflow hosted on Vercel Cloud & GitHub, powered by Google Gemini, Google Drive Page-Level Book RAG, Telegram Bot, and Gmail Automation.**

---

## 🎯 Target & Philosophy
Designed for the **complete UPSC Civil Services Examination (common across IAS, IPS, IFS, IRS & allied services)** over **300 Days (100 × 3-Day Cycles)**:
1. **4-Phase End-to-End Roadmap:**
   - **Phase 1 (Days 1–60):** NCERT Foundations (Classes 6–12, Current 2024–25 NEP 2020 / NCF-SE 2023 editions) + Core Study Skills.
   - **Phase 2 (Days 61–150):** Standard Reference Books + Prelims Depth, Elimination & Data Skills.
   - **Phase 3 (Days 151–240):** Mains GS I–IV, Ethics Case Studies, Essay, Précis & Timed Answer Writing Skills.
   - **Phase 4 (Days 241–300):** Integrated Revision, Current Affairs Synthesis, Full-Length Simulators & Interview / DAF Readiness.
2. **Pedagogical Cadence (3-Day Cycle):**
   - **Day 1 & Day 2:** Deep conceptual masterclass + **15-Minute Skill Lab** + exact **Book / PDF / Page Number** citations.
   - **Day 3 (Practice & Test Day):** Rapid synthesis + **10 UPSC Prelims MCQs** + **2 Timed Mains Questions** + Practical Skill Audit.
3. **Page-Level Book Knowledge (`src/book_rag.py`):**
   - Indexes your Google Drive books (`data/book_index.json.gz`) page-by-page so the AI Mentor grounds lessons and Telegram/Email replies in your actual books with **exact PDF filenames and page numbers**!

---

## 🏗️ System Architecture

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                        VERCEL CLOUD CRON (30 23 * * *)                      │
│               (Daily at 04:30–05:29 AM IST via /api/daily)                  │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                        300-DAY CYCLE SCHEDULER                              │
│   Day 1: Learn + Skill Lab  ──►  Day 2: Learn + Skill Lab  ──►  Day 3: Test │
│         (100 Cycles x 3 Days across 4 End-to-End UPSC Phases)               │
└───────────────────┬─────────────────────────────────────┬───────────────────┘
                    │                                     │
                    ▼                                     ▼
┌────────────────────────────────────────┐ ┌──────────────────────────────────┐
│     PAGE-LEVEL BOOK RAG & DRIVE        │ │         GEMINI AI MENTOR         │
│  - Indexes Drive & NCERT PDFs by page  │ │  - Chief UPSC Mentor & Coach     │
│  - Cites exact PDF filename & Page #   │ │  - Skill Labs, Traps & Tests     │
└───────────────────┬────────────────────┘ └──────────────┬───────────────────┘
                    │                                     │
                    └──────────────────┬──────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│             HTML EMAIL + ATTRACTIVE BOLD TELEGRAM BRIEFING                  │
│   Dispatches to Gmail + @Mithran_ifs_mentor_bot (24/7 Instant Chat!)        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 📁 Repository Structure

```
├── api/
│   ├── daily.py                   # Vercel 05:00 AM IST daily briefing endpoint
│   └── telegram.py                # Vercel 24/7 Telegram webhook & router
├── .github/
│   └── workflows/
│       ├── daily_mentor.yml       # Manual backup trigger for daily briefing
│       ├── evaluate_test.yml      # Email chat mentor & automated grading
│       └── telegram_mentor.yml    # Manual fallback Telegram poller
├── config/
│   ├── syllabus_upsc_300.json     # Complete 300-Day (200-Module) Common UPSC + Skill Plan
│   └── settings.py               # Environment variables and system configurations
├── data/
│   ├── book_index.json.gz         # Compressed page-by-page index of Drive & NCERT PDFs
│   ├── drive_catalog.json         # Catalog of indexed books and page counts
│   ├── state.json                 # Progress state (cycle day, streak, syllabus tracker)
│   ├── chat_history.json          # Conversational mentor memory
│   └── history.json               # Historical log of all dispatched missions
├── scripts/
│   └── index_books.py             # Parallel Google Drive + NCERT PDF page-level indexer
├── src/
│   ├── book_rag.py                # Page-level book search & citation engine
│   ├── mentor.py                  # Gemini AI Teacher, Skill Coach & Examiner
│   ├── telegram_mentor.py         # Attractive HTML Telegram bot & chat handler
│   ├── drive_manager.py           # Google Drive textbook resolver & link generator
│   ├── scheduler.py               # 300-Day / 3-day cycle state & calendar engine
│   ├── email_service.py           # Responsive HTML email generator & SMTP dispatcher
│   └── utils.py                   # IST (Tamil Nadu) date/time and file helpers
├── main.py                        # CLI entrypoint for daily briefing & tests
├── evaluate_answers.py            # CLI entrypoint to evaluate submitted test answers
├── vercel.json                    # Vercel functions & 05:00 AM IST cron config
├── pyproject.toml                 # Vercel Python entrypoint & dependencies
└── README.md                      # Documentation
```

---

## 🚀 Quick Setup & Host to GitHub

### Step 1: Push This Code to Your GitHub Repository

If you haven't created the repository on GitHub yet:
1. Go to [GitHub](https://github.com/new) and create a **New Repository** (e.g. `upsc-ifs-ai-mentor`). You can make it **Private**.
2. Run these commands in your local project folder:

```bash
git add .
git commit -m "feat: complete UPSC IFS AI mentor & automated GitHub Actions workflow"
git branch -M main
git remote add origin https://github.com/<YOUR_GITHUB_USERNAME>/<YOUR_REPO_NAME>.git
git push -u origin main
```

### Step 2: Configure Your 3 Credentials in GitHub Secrets
Follow the instructions in [SETUP_GUIDE.md](SETUP_GUIDE.md):
1. Go to your GitHub repository -> **Settings** -> **Secrets and variables** -> **Actions**.
2. Click **New repository secret** and add:
   - `GEMINI_API_KEY`: Your key from [Google AI Studio](https://aistudio.google.com/)
   - `GOOGLE_DRIVE_FOLDER_URL`: Link to your UPSC PDF Books folder in Google Drive
   - `GMAIL_USER`: Your Gmail address (e.g. `yourname@gmail.com`)
   - `GMAIL_APP_PASSWORD`: 16-character App Password from Google Account Security
   - `RECIPIENT_EMAIL`: Email where you want to receive daily study briefings
   - `ASPIRANT_NAME`: Your name (e.g. `Sivakumar - Future IFS Officer`)

### Step 3: Grant Workflow Permissions
1. Go to **Settings** -> **Actions** -> **General**.
2. Under **Workflow permissions**, choose **Read and write permissions**.
3. Click **Save**.

---

## ⚡ Daily Routine & How to Interact

### 1. Daily Morning Briefing (Automated at 05:00 AM IST - Tamil Nadu Time)
- You don't have to touch anything! Every morning around **5:00 AM IST**, GitHub Actions runs automatically.
- Check your email inbox. You will find:
  - Day 1 / Day 2: Today's masterclass notes, key concepts, examiner traps, and Google Drive book chapter assignment.
  - Day 3: Full UPSC Prelims Practice Test (10 MCQs) + 2 IFS Mains analytical questions.

### 2. Chat With Your Mentor Through Email Anytime
- Simply hit **Reply** on any email from your Mentor (`smithrakhanth4@gmail.com`) to ask doubts, discuss concepts, request extra questions, or submit test answers.
- The Mentor checks for your replies automatically every 15 minutes and replies right back inside the same email thread!

### 2. Manual Trigger Anytime
- Go to the **Actions** tab on GitHub -> Click **UPSC IFS Daily AI Mentor & Test Engine** -> Click **Run workflow**.

### 3. Submitting Test Answers & Receiving Automated Grading
1. On Test Day (Day 3), solve the test questions.
2. Edit `data/my_answers.txt` or paste your answers into the GitHub Action **Evaluate UPSC IFS Test Submission**.
3. Run the workflow—the Gemini Evaluator will grade your submission, compute negative marks, critique your Mains answers, and email you a detailed Scorecard!

---

## 💻 Local Testing & Dry-Run (Optional)

```bash
# Check current syllabus & streak status
python main.py --status

# Dry-run generation without sending email or advancing state
python main.py --dry-run

# Preview the Practice & Mock Test Day format
python main.py --dry-run --force-test
```
You can view the resulting email preview by opening `data/latest_email.html` in any web browser!
