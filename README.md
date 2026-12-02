# 🌲 UPSC Indian Forest Service (IFS) Autonomous AI Mentor & Test Engine

> **Autonomous Daily UPSC IFS Preparation Workflow hosted on GitHub Actions, powered by Google Gemini, Google Drive Books Library, and Gmail Automation.**

---

## 🎯 Target & Philosophy
Preparing for the **UPSC Indian Forest Service (IFS / IFoS)** demands a rigorous, disciplined approach:
1. **Higher Cutoff Reality:** Forest Service aspirants share the Civil Services Preliminary Examination with IAS/IPS aspirants, but the **IFS Prelims cutoff is routinely 15–20 marks higher** due to limited vacancies. Environment & Ecology, Physical Geography, Agriculture, and Science require near-flawless accuracy.
2. **Pedagogical Cadence (3-Day Cycle):**
   - **Day 1 (Learn Day 1):** In-depth conceptual masterclass on Topic A with Google Drive book references.
   - **Day 2 (Learn Day 2):** In-depth conceptual masterclass on Topic B with Google Drive book references.
   - **Day 3 (Practice & Test Day):** Active recall synthesis + **10 UPSC Prelims MCQs** (multi-statement traps, negative marking) + **2 IFS Mains Analytical Questions** (10-mark and 15-mark questions with model answer structures).
3. **Teacher Persona:** Gemini acts as a strict, knowledgeable, inspiring Chief Academic Mentor—demanding consistency, providing high-yield mnemonics, warning against UPSC examiner traps, and holding the aspirant accountable.

---

## 🏗️ System Architecture

```text
┌─────────────────────────────────────────────────────────────────────────────┐
│                             GITHUB ACTIONS CRON                             │
│                  (Daily at 05:00 AM IST / 23:30 UTC or Manual)             │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                            CYCLE SCHEDULER                                  │
│         Day 1: Learn Topic A  ──►  Day 2: Learn Topic B  ──►  Day 3: Test   │
│         (Tracks active streak, syllabus % completed, and test logs)         │
└───────────────────┬─────────────────────────────────────┬───────────────────┘
                    │                                     │
                    ▼                                     ▼
┌────────────────────────────────────────┐ ┌──────────────────────────────────┐
│          GOOGLE DRIVE MANAGER          │ │         GEMINI AI MENTOR         │
│  - Indexes assigned UPSC text books    │ │  - Chief IFS Academic Mentor     │
│  - Generates direct 1-click links to   │ │  - High-yield concept breakdowns │
│    Drive folder and chapters           │ │  - UPSC Prelims & Mains Tests    │
└───────────────────┬────────────────────┘ └──────────────┬───────────────────┘
                    │                                     │
                    └──────────────────┬──────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         RESPONSIVE HTML EMAIL DISPATCH                      │
│            Dispatches rich briefing with Dark Forest Theme to inbox         │
│            Includes: Streak badge, drive button, theory, test paper         │
└──────────────────────────────────────┬──────────────────────────────────────┘
                                       │
                                       ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                     AUTOMATIC STATE PERSISTENCE IN REPO                     │
│         Commits updated data/state.json & data/history.json to GitHub       │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 📁 Repository Structure

```
├── .github/
│   └── workflows/
│       ├── daily_mentor.yml       # Automated 05:00 AM IST daily study briefing & test
│       └── evaluate_test.yml      # Email chat mentor & automated test grading (runs every 15 mins)
├── config/
│   ├── syllabus_ifs.json         # Complete curated UPSC IFS syllabus (Environment, Polity, Geography, Forestry)
│   └── settings.py               # Environment variables and system configurations
├── data/
│   ├── state.json                # Progress state (cycle day, streak, syllabus tracker)
│   ├── history.json              # Historical log of all dispatched missions
│   ├── my_answers.txt            # Answer sheet template to submit test responses
│   └── latest_email.html         # Saved offline preview of the latest generated briefing
├── src/
│   ├── __init__.py
│   ├── mentor.py                 # Gemini AI Teacher & UPSC Examiner logic
│   ├── drive_manager.py          # Google Drive textbook resolver & link generator
│   ├── scheduler.py              # 2-day study + 1-day practice/test cycle state engine
│   ├── email_service.py          # Modern HTML email generator & SMTP dispatcher
│   └── utils.py                  # Date/time (IST) and file helpers
├── main.py                       # CLI entrypoint for daily briefing & tests
├── evaluate_answers.py           # CLI entrypoint to evaluate submitted test answers
├── requirements.txt              # Python dependencies
├── SETUP_GUIDE.md                # Step-by-step credentials & secrets setup guide
└── README.md                     # Documentation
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
