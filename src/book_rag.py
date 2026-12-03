import gzip
import json
import html
import re
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

from config.settings import DATA_DIR

logger = logging.getLogger(__name__)

BOOK_INDEX_PATH = DATA_DIR / "book_index.json.gz"
DRIVE_CATALOG_PATH = DATA_DIR / "drive_catalog.json"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "what", "why", "how", "when", "where",
    "which", "who", "whom", "can", "could", "should", "would", "will", "shall",
    "explain", "tell", "about", "into", "between", "under", "over", "above",
    "below", "their", "there", "these", "those", "your", "please", "give",
    "upsc", "ifs", "ias", "question", "doubt", "answer", "book", "page",
    "chapter", "topic", "ncert", "difference", "define", "discuss", "analyze",
}

NCERT_PREFIX_TITLES = {
    "fees1": "Class 6 Social Science — Exploring Society: India and Beyond (2024)",
    "fecu1": "Class 6 Science — Curiosity (2024)",
    "fepw1": "Class 6 English — Poorvi (2024)",
    "gess1": "Class 7 History — Our Pasts II",
    "gess2": "Class 7 Geography — Our Environment",
    "gess3": "Class 7 Polity — Social and Political Life II",
    "gesc1": "Class 7 Science",
    "hess1": "Class 8 History — Our Pasts III",
    "hess2": "Class 8 Geography — Resources and Development",
    "hess3": "Class 8 Polity — Social and Political Life III",
    "hesc1": "Class 8 Science",
    "iess1": "Class 9 Geography — Contemporary India I",
    "iess2": "Class 9 Economics",
    "iess3": "Class 9 History — India and the Contemporary World I",
    "iess4": "Class 9 Polity — Democratic Politics I",
    "iesc1": "Class 9 Science",
    "jess1": "Class 10 History — India and the Contemporary World II",
    "jess2": "Class 10 Polity — Democratic Politics II",
    "jess3": "Class 10 Geography — Contemporary India II",
    "jess4": "Class 10 Economics — Understanding Economic Development",
    "jesc1": "Class 10 Science",
    "kegy1": "Class 11 Geography — India: Physical Environment",
    "kegy2": "Class 11 Geography — Fundamentals of Physical Geography",
    "kehs1": "Class 11 History — Themes in World History",
    "keps1": "Class 11 Polity — Political Theory",
    "keps2": "Class 11 Polity — Indian Constitution at Work",
    "keec1": "Class 11 Economics — Indian Economic Development",
    "kesy1": "Class 11 Sociology — Introducing Sociology",
    "kesy2": "Class 11 Sociology — Understanding Society",
    "keks1": "Class 11 Knowledge Traditions and Practices of India",
    "kefa1": "Class 11 Fine Arts — An Introduction to Indian Art",
    "lehs1": "Class 12 History — Themes in Indian History I",
    "lehs2": "Class 12 History — Themes in Indian History II",
    "lehs3": "Class 12 History — Themes in Indian History III",
    "legy1": "Class 12 Geography — Fundamentals of Human Geography",
    "legy2": "Class 12 Geography — India: People and Economy",
    "leps1": "Class 12 Political Science — Contemporary World Politics",
    "leps2": "Class 12 Political Science — Politics in India Since Independence",
    "leec1": "Class 12 Economics — Introductory Macroeconomics",
    "leec2": "Class 12 Economics — Introductory Microeconomics",
    "lesy1": "Class 12 Sociology — Indian Society",
    "lesy2": "Class 12 Sociology — Social Change and Development in India",
    "lebo1": "Class 12 Biology (Unit X: Ecology & Environment)",
}

_MEMORY_PAGES: Optional[List[Dict[str, Any]]] = None
_MEMORY_CATALOG: Optional[Dict[str, Any]] = None


def infer_book_title(file_name: str, folder_name: str) -> str:
    stem = file_name.lower().replace(".pdf", "")
    for prefix, title in NCERT_PREFIX_TITLES.items():
        if stem.startswith(prefix):
            return title
    clean_folder = re.sub(r"\bShared folder\b", "", folder_name, flags=re.IGNORECASE).strip()
    return clean_folder or file_name


def _load_pages() -> List[Dict[str, Any]]:
    global _MEMORY_PAGES
    if _MEMORY_PAGES is not None:
        return _MEMORY_PAGES
    if not BOOK_INDEX_PATH.exists():
        _MEMORY_PAGES = []
        return _MEMORY_PAGES
    try:
        with gzip.open(BOOK_INDEX_PATH, "rt", encoding="utf-8") as f:
            _MEMORY_PAGES = json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load book_index.json.gz: {e}")
        _MEMORY_PAGES = []
    return _MEMORY_PAGES


def _load_catalog() -> Dict[str, Any]:
    global _MEMORY_CATALOG
    if _MEMORY_CATALOG is not None:
        return _MEMORY_CATALOG
    if not DRIVE_CATALOG_PATH.exists():
        _MEMORY_CATALOG = {}
        return _MEMORY_CATALOG
    try:
        with open(DRIVE_CATALOG_PATH, "r", encoding="utf-8") as f:
            _MEMORY_CATALOG = json.load(f)
    except Exception:
        _MEMORY_CATALOG = {}
    return _MEMORY_CATALOG


class BookRAG:
    """Fast page-level search across all indexed Google Drive & NCERT books."""

    def __init__(self):
        self.pages = _load_pages()
        self.catalog = _load_catalog()

    @property
    def has_index(self) -> bool:
        return len(self.pages) > 0

    def get_catalog_summary(self) -> str:
        if not self.catalog:
            return "Book index not built yet."
        total_files = self.catalog.get("total_files", 0)
        total_pages = self.catalog.get("total_pages", len(self.pages))
        grades = ", ".join(self.catalog.get("grades", []))
        return f"{total_files} PDFs ({total_pages} pages) indexed across: {grades}"

    def _tokenize(self, text: str) -> List[str]:
        tokens = re.findall(r"[a-z0-9]+", text.lower())
        return [t for t in tokens if len(t) >= 2 and t not in STOPWORDS]

    def _extract_excerpt(self, full_text: str, tokens: List[str], max_len: int = 680) -> str:
        if len(full_text) <= max_len:
            return full_text.strip()
        lower = full_text.lower()
        first_pos = len(full_text)
        for tok in tokens:
            pos = lower.find(tok)
            if pos != -1 and pos < first_pos:
                first_pos = pos
        start = max(0, first_pos - 120) if first_pos < len(full_text) else 0
        snippet = full_text[start : start + max_len].strip()
        if start > 0:
            snippet = "..." + snippet
        if start + max_len < len(full_text):
            snippet = snippet + "..."
        return snippet

    def search(self, query: str, subject_hint: str = "", top_k: int = 5) -> List[Dict[str, Any]]:
        if not self.pages:
            return []

        q_tokens = self._tokenize(query)
        if not q_tokens:
            q_tokens = self._tokenize(subject_hint)
        if not q_tokens:
            return []

        unique_tokens = list(dict.fromkeys(q_tokens))
        hint_tokens = set(self._tokenize(subject_hint))

        # Bigrams for phrase match boost
        phrases = []
        for i in range(len(q_tokens) - 1):
            phrases.append(f"{q_tokens[i]} {q_tokens[i+1]}")

        scored = []
        for entry in self.pages:
            text_lower = entry.get("t", "").lower()
            if not text_lower:
                continue
            meta_lower = (
                f"{entry.get('b', '')} {entry.get('f', '')} {entry.get('g', '')}"
            ).lower()

            matched_count = 0
            score = 0.0
            for tok in unique_tokens:
                cnt = text_lower.count(tok)
                if cnt > 0:
                    matched_count += 1
                    score += 2.0 + min(cnt, 4) * 0.6
                if tok in meta_lower:
                    score += 1.5

            if matched_count == 0:
                continue

            # Coverage bonus so pages matching multiple query terms win
            score += (matched_count / len(unique_tokens)) * 5.0

            # Exact 2-word phrase bonus
            for ph in phrases:
                if ph in text_lower:
                    score += 4.5

            # Subject hint boost
            if hint_tokens:
                hint_hits = sum(1 for ht in hint_tokens if ht in meta_lower or ht in text_lower)
                score += min(hint_hits, 3) * 0.8

            # Slight de-prioritization for prelims/glossary/answers pages vs body chapters
            fname_l = entry.get("fn", "").lower()
            if fname_l.endswith(("ps.pdf", "gl.pdf", "an.pdf")):
                score *= 0.6

            scored.append((score, entry))

        scored.sort(key=lambda x: x[0], reverse=True)

        results = []
        seen_pages = set()
        for sc, entry in scored:
            key = (entry.get("fn"), entry.get("p"))
            if key in seen_pages:
                continue
            seen_pages.add(key)
            fid = entry.get("id", "")
            drive_url = (
                f"https://drive.google.com/file/d/{fid}/view"
                if fid and not fid.startswith("ncert:")
                else entry.get("u", "https://drive.google.com")
            )
            results.append({
                "grade": entry.get("g", ""),
                "folder": entry.get("f", ""),
                "book_title": entry.get("b", ""),
                "file_name": entry.get("fn", ""),
                "page": entry.get("p", 1),
                "drive_url": drive_url,
                "score": round(sc, 2),
                "excerpt": self._extract_excerpt(entry.get("t", ""), unique_tokens),
            })
            if len(results) >= top_k:
                break

        return results

    def format_context_for_prompt(self, query: str, subject_hint: str = "", top_k: int = 5) -> str:
        results = self.search(query=query, subject_hint=subject_hint, top_k=top_k)
        if not results:
            return "(No direct excerpt found in indexed books for this query; answer from official UPSC syllabus knowledge.)"
        blocks = []
        for i, r in enumerate(results, 1):
            blocks.append(
                f"[Book Excerpt {i}]\n"
                f"- Book: {r['book_title']} (Grade/Folder: {r['grade']} / {r['folder']})\n"
                f"- PDF File: {r['file_name']} | Exact Page Number: Page {r['page']}\n"
                f"- Direct Link: {r['drive_url']}\n"
                f"- Content: {r['excerpt']}"
            )
        return "\n\n".join(blocks)

    def _get_pdf_meta(self, file_name: str) -> Dict[str, Any]:
        pages_in_pdf = [p for p in self.pages if p.get("fn") == file_name]
        if not pages_in_pdf:
            return {"total_pages": 0, "chapter_hint": ""}
        max_page = max(int(p.get("p", 1)) for p in pages_in_pdf)
        first_page_txt = ""
        for p in sorted(pages_in_pdf, key=lambda x: int(x.get("p", 1))):
            if p.get("t"):
                first_page_txt = p["t"]
                break
        # Pull concise opening heading from page 1 (avoid noisy NCERT boilerplate)
        cleaned = re.sub(r"Reprint\s+20\d{2}-\d{2}|Rationalised\s+20\d{2}-\d{2}", "", first_page_txt, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        chapter_hint = cleaned[:95].rstrip(" ,;:-")
        return {"total_pages": max_page, "chapter_hint": chapter_hint}

    def get_reading_plan(self, topic_dict: Dict[str, Any], top_lessons: int = 3) -> List[Dict[str, Any]]:
        """Builds an ordered lesson + exact page number reading plan for a syllabus module."""
        topic_name = topic_dict.get("topic", "")
        subject = topic_dict.get("subject", "")
        target_chapter = topic_dict.get("target_chapter", "")
        keywords = " ".join(topic_dict.get("high_yield_keywords", []))
        query = f"{topic_name} {target_chapter} {keywords}".strip()
        hits = self.search(query=query, subject_hint=subject, top_k=14)
        if not hits:
            return []

        grouped: Dict[str, Dict[str, Any]] = {}
        order: List[str] = []
        for h in hits:
            fn = h["file_name"]
            if fn not in grouped:
                meta = self._get_pdf_meta(fn)
                grouped[fn] = {
                    "grade": h["grade"],
                    "folder": h["folder"],
                    "book_title": h["book_title"],
                    "file_name": fn,
                    "drive_url": h["drive_url"],
                    "focus_pages": [],
                    "total_pages": meta["total_pages"],
                    "chapter_hint": meta["chapter_hint"],
                }
                order.append(fn)
            if h["page"] not in grouped[fn]["focus_pages"]:
                grouped[fn]["focus_pages"].append(h["page"])

        plan_items: List[Dict[str, Any]] = []
        for fn in order[:top_lessons]:
            item = grouped[fn]
            item["focus_pages"].sort()
            plan_items.append(item)
        return plan_items

    def format_reading_plan_markdown(self, topic_dict: Dict[str, Any], top_lessons: int = 3) -> str:
        lessons = self.get_reading_plan(topic_dict, top_lessons=top_lessons)
        if not lessons:
            return f"- Reference: {topic_dict.get('target_book', 'NCERT & Standard Books')} ({topic_dict.get('target_chapter', '')})"
        lines = []
        for idx, ls in enumerate(lessons, 1):
            pages_str = ", ".join(f"Page {p}" for p in ls["focus_pages"])
            span = f"1–{ls['total_pages']}" if ls["total_pages"] else "All pages"
            lines.append(
                f"{idx}. **{ls['book_title']}** (`{ls['grade']} source` / `{ls['file_name']}` • {span} pages)\n"
                f"   - **Priority Pages to Read:** {pages_str}\n"
                f"   - **Lesson Preview:** {ls['chapter_hint']}...\n"
                f"   - **Direct PDF Link:** {ls['drive_url']}"
            )
        return "\n".join(lines)

    def format_reading_plan_html(self, topic_dict: Dict[str, Any], top_lessons: int = 3) -> str:
        lessons = self.get_reading_plan(topic_dict, top_lessons=top_lessons)
        if not lessons:
            return (
                f"📚 <b>Lesson / Book:</b> {html.escape(topic_dict.get('target_book', 'NCERT & Standard Books'))}\n"
                f"📝 <b>Topics to Cover:</b> {html.escape(topic_dict.get('target_chapter', ''))}"
            )
        lines = [
            f"📝 <b>Topics to Cover:</b> {html.escape(topic_dict.get('target_chapter', ''))}",
            "📖 <b>Prescribed Lessons &amp; Exact Page Numbers:</b>",
        ]
        for idx, ls in enumerate(lessons, 1):
            pages_str = ", ".join(f"p.{p}" for p in ls["focus_pages"])
            total_p = f" (Total {ls['total_pages']} pages)" if ls["total_pages"] else ""
            lines.append(
                f"  {idx}. <b>{html.escape(ls['book_title'])}</b> — "
                f"<code>{html.escape(ls['file_name'])}</code>{html.escape(total_p)} | "
                f"<b>Focus Pages: {html.escape(pages_str)}</b>\n"
                f"     🔗 {html.escape(ls['drive_url'])}"
            )
        return "\n".join(lines)
