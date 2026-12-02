@echo off
cd /d "%~dp0"
echo Starting UPSC IFS Telegram AI Mentor (Live 2-second auto-reply)...
python -m src.telegram_mentor --watch
pause
