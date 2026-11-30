import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Any, Dict

IST = timezone(timedelta(hours=5, minutes=30))

def get_ist_now() -> datetime:
    """Returns the current datetime in Indian Standard Time (IST)."""
    return datetime.now(IST)

def format_ist_date(dt: datetime = None) -> str:
    """Returns formatted date string like 'Monday, 01 Dec 2025'."""
    if dt is None:
        dt = get_ist_now()
    return dt.strftime("%A, %d %b %Y")

def load_json(file_path: Path, default: Any = None) -> Any:
    """Safely loads a JSON file or returns default."""
    if not file_path.exists():
        return default
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def save_json(file_path: Path, data: Any) -> None:
    """Safely writes formatted JSON to file."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
