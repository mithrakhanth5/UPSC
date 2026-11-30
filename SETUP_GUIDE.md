# 📋 Step-by-Step Configuration Guide

Follow these 3 simple steps to connect your credentials and activate your autonomous UPSC IFS AI Mentor on GitHub Actions.

---

## 1. Get Your Google Gemini API Key 🔑
1. Go to [Google AI Studio](https://aistudio.google.com/).
2. Sign in with your Google Account.
3. Click **"Get API key"** -> **"Create API key"**.
4. Copy your API key (it will look like `AIzaSy...`).

---

## 2. Get Your Google Drive UPSC Books Folder Link 📂
1. Open [Google Drive](https://drive.google.com/).
2. Create or navigate to the folder containing your UPSC / IFS PDF books (e.g. Shankar IAS Environment, Laxmikanth, GC Leong, NCERTs, etc.).
3. Right-click the folder and select **Share** -> **Share**.
4. Under **General access**, select **"Anyone with the link"** (or ensure your own account has access). Set permission to **Viewer**.
5. Click **Copy link**. It will look like:
   `https://drive.google.com/drive/folders/1aBcDeFgHiJkLmNoPqRsTuVwXyZ12345`

---

## 3. Generate a Gmail App Password ✉️
*(Note: Do not use your regular Gmail password. Google requires a secure 16-character App Password for automated sending).*

1. Go to your [Google Account Security Settings](https://myaccount.google.com/security).
2. Ensure **2-Step Verification** is turned **ON**.
3. In the search bar at the top of Google Account, search for **"App passwords"** (or navigate to Security -> 2-Step Verification -> App passwords).
4. Enter an app name: `UPSC IFS Mentor`.
5. Click **Create**.
6. Google will display a **16-character code** (e.g., `abcd efgh ijkl mnop`).
7. Copy this 16-character code (you can paste it with or without spaces).

---

## 4. Add Secrets to Your GitHub Repository 🛡️

Once your repository is created and pushed to GitHub:
1. Open your repository on GitHub.
2. Go to **Settings** (tab at the top right of the repo).
3. In the left sidebar, click **Secrets and variables** -> **Actions**.
4. Click the green button **"New repository secret"**.
5. Add the following secrets one by one:

| Secret Name | Value | Description |
|---|---|---|
| `GEMINI_API_KEY` | `AIzaSy...` | Your Gemini API Key from Google AI Studio |
| `GOOGLE_DRIVE_FOLDER_URL` | `https://drive.google.com/...` | Your Google Drive books folder link |
| `GMAIL_USER` | `yourname@gmail.com` | Your Gmail address |
| `GMAIL_APP_PASSWORD` | `abcdefghijklmnop` | The 16-character Gmail App Password |
| `RECIPIENT_EMAIL` | `yourname@gmail.com` | Email address where you want to receive daily briefings |
| `ASPIRANT_NAME` | `Your Name` | E.g., `Sivakumar - Future IFS Officer` |

---

## 5. Enable GitHub Actions Permissions
To allow GitHub Actions to save your progress (`state.json` and study streak) back to your repo:
1. In your GitHub repository, go to **Settings** -> **Actions** -> **General**.
2. Scroll down to **"Workflow permissions"**.
3. Select **"Read and write permissions"**.
4. Click **Save**.

---

## 6. Test Your First Run 🚀
1. Go to the **Actions** tab in your GitHub repository.
2. Click **"UPSC IFS Daily AI Mentor & Test Engine"** in the left menu.
3. Click **"Run workflow"** -> Select **"normal"** or **"dry_run"** -> Click **Run workflow**.
4. Within 1-2 minutes, check your email inbox! You will receive your personalized UPSC IFS study mission.
