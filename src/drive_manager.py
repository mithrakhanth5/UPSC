import re
import urllib.request
from typing import Dict, List, Optional


class DriveManager:
    """Manages Google Drive references and links for UPSC IFS textbooks."""

    def __init__(self, drive_folder_url: str = ""):
        self.raw_url = drive_folder_url.strip()
        self.folder_id = self._extract_folder_id(self.raw_url)
        self._cached_items: Optional[List[str]] = None

    def _extract_folder_id(self, url_or_id: str) -> Optional[str]:
        if not url_or_id:
            return None
        match = re.search(r"folders/([a-zA-Z0-9_-]+)", url_or_id)
        if match:
            return match.group(1)
        match_id = re.search(r"id=([a-zA-Z0-9_-]+)", url_or_id)
        if match_id:
            return match_id.group(1)
        if "/" not in url_or_id and len(url_or_id) > 10:
            return url_or_id
        return None

    def get_accessible_folder_url(self) -> str:
        """Returns direct link to open the Drive folder."""
        if self.folder_id:
            return f"https://drive.google.com/drive/folders/{self.folder_id}"
        if self.raw_url:
            return self.raw_url
        return "https://drive.google.com"

    def list_available_items(self) -> List[str]:
        """Fetches visible subfolders/files from the public shared Drive folder."""
        if self._cached_items is not None:
            return self._cached_items

        folder_url = self.get_accessible_folder_url()
        if not self.folder_id:
            self._cached_items = []
            return self._cached_items

        try:
            req = urllib.request.Request(
                folder_url,
                headers={"User-Agent": "Mozilla/5.0"}
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                html = resp.read().decode("utf-8", errors="ignore")
            tooltips = re.findall(r'data-tooltip="([^"]+)"', html)
            ignored = {"Sort Z to A", "Sort New to old", "Sort Old to new", "Sort A to Z"}
            items = []
            for t in tooltips:
                clean = t.replace("Shared folder", "").strip()
                if t in ignored or re.match(r"^\d{1,2}\s+[A-Za-z]{3}(\s+\d{4})?$", clean):
                    continue
                if clean and clean not in items:
                    items.append(clean)
            self._cached_items = items
        except Exception:
            self._cached_items = []
        return self._cached_items

    def format_book_reference(self, target_book: str, target_chapter: str) -> Dict[str, str]:
        """Formats the reading reference card for daily lesson."""
        folder_url = self.get_accessible_folder_url()
        available_items = self.list_available_items()
        available_str = ", ".join(available_items) if available_items else "NCERT 6th-12th & Reference Books"
        return {
            "book_name": target_book,
            "chapter": target_chapter,
            "drive_link": folder_url,
            "available_folders": available_str,
            "instructions": (
                f"Open your Google Drive UPSC Books folder ({available_str}), "
                f"locate '{target_book}', and study '{target_chapter}' thoroughly."
            ),
        }
