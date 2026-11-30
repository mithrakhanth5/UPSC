import re
from typing import Dict, Any, Optional

class DriveManager:
    """Manages Google Drive references and links for UPSC IFS textbooks."""

    def __init__(self, drive_folder_url: str = ""):
        self.raw_url = drive_folder_url.strip()
        self.folder_id = self._extract_folder_id(self.raw_url)

    def _extract_folder_id(self, url_or_id: str) -> Optional[str]:
        if not url_or_id:
            return None
        # Match google drive folder patterns
        match = re.search(r"folders/([a-zA-Z0-9_-]+)", url_or_id)
        if match:
            return match.group(1)
        match_id = re.search(r"id=([a-zA-Z0-9_-]+)", url_or_id)
        if match_id:
            return match_id.group(1)
        # If it's already just an ID string without slashes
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

    def format_book_reference(self, target_book: str, target_chapter: str) -> Dict[str, str]:
        """Formats the reading reference card for daily lesson."""
        folder_url = self.get_accessible_folder_url()
        return {
            "book_name": target_book,
            "chapter": target_chapter,
            "drive_link": folder_url,
            "instructions": f"Open your Google Drive UPSC Books folder, locate '{target_book}', and study '{target_chapter}' thoroughly."
        }
