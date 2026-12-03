import os
import re
import gzip
import json
import html
import shutil
import tempfile
import argparse
import logging
import subprocess
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
import fitz  # PyMuPDF

from config.settings import DATA_DIR, BASE_DIR, GOOGLE_DRIVE_FOLDER_URL
from src.drive_manager import DriveManager
from src.book_rag import BOOK_INDEX_PATH, DRIVE_CATALOG_PATH, infer_book_title

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("BOOK_INDEXER")

UPLOAD_READY_DIR = BASE_DIR / "drive_upload_ready"

# Official public NCERT textbook chapter codes needed for UPSC that may be missing from Drive
OFFICIAL_NCERT_SUPPLEMENTS = [
    # Class 12 Biology Unit X (Ecology & Environment - critical for UPSC Prelims & Mains)
    ("12th", "12th Biology (Ecology)", "Class 12 Biology — Ecology & Environment (NCERT)",
     [f"lebo1{i:02d}.pdf" for i in range(11, 14)]),
    # Class 11 Indian Constitution at Work (keps2)
    ("11th", "11th Polity (Indian Constitution at Work)", "Class 11 Polity — Indian Constitution at Work (NCERT)",
     [f"keps2{i:02d}.pdf" for i in range(1, 11)]),
    # Class 11 India: Physical Environment (kegy1)
    ("11th", "11th Geography (India Physical Environment)", "Class 11 Geography — India: Physical Environment (NCERT)",
     [f"kegy1{i:02d}.pdf" for i in range(1, 7)]),
    # Class 11 Indian Economic Development (keec1)
    ("11th", "11th Economics (Indian Economic Development)", "Class 11 Economics — Indian Economic Development (NCERT)",
     [f"keec1{i:02d}.pdf" for i in range(1, 9)]),
    # Class 11 Fine Arts (An Introduction to Indian Art)
    ("11th", "11th Fine Arts (Indian Art)", "Class 11 Fine Arts — An Introduction to Indian Art (NCERT)",
     [f"kefa1{i:02d}.pdf" for i in range(1, 9)]),
]


def fetch_drive_items(fid: str):
    url = f"https://drive.google.com/drive/folders/{fid}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        raw = resp.read().decode("utf-8", errors="ignore")
    entries = re.findall(r'data-id="([a-zA-Z0-9_-]{15,})"[^>]*>.*?data-tooltip="([^"]+)"', raw, re.DOTALL)
    items, seen = [], set()
    for eid, tip in entries:
        clean = html.unescape(tip).strip()
        if eid != fid and eid not in seen:
            seen.add(eid)
            items.append((eid, clean))
    return items


def extract_grade(folder_name: str) -> str:
    m = re.search(r"\b(\d{1,2}(?:st|nd|rd|th))\b", folder_name, re.IGNORECASE)
    if m:
        return m.group(1).lower()
    if "others" in folder_name.lower():
        return "Others"
    return "Reference"


def download_pdf_bytes(task):
    grade, folder_name, file_id, file_name, official_url, save_local_path = task
    url = official_url or f"https://drive.google.com/uc?export=download&id={file_id}"
    pdf_bytes = None
    last_err = None

    for attempt in range(2):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=35) as r:
                pdf_bytes = r.read()
            if pdf_bytes[:4] == b"%PDF":
                break
            last_err = "not_pdf"
            pdf_bytes = None
        except Exception as e:
            last_err = f"error:{e}"
            # Fall back to OS curl (SChannel TLS on Windows handles ncert.nic.in AIA chains cleanly)
            # Supports HTTP range resume (-C -) for large 25-60 MB Fine Arts PDFs when server resets stream
            curl_bin = shutil.which("curl.exe") or shutil.which("curl")
            if curl_bin:
                tmp_path = None
                try:
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tf:
                        tmp_path = Path(tf.name)
                    rc = -1
                    for _ in range(25):
                        cmd = [curl_bin, "-4", "--http1.1", "-sfL", "--max-time", "60", "-A", "Mozilla/5.0"]
                        if tmp_path.stat().st_size > 0:
                            cmd += ["-C", "-"]
                        cmd += ["-o", str(tmp_path), url]
                        proc = subprocess.run(cmd, capture_output=True, timeout=65)
                        rc = proc.returncode
                        if rc == 0:
                            break
                        if rc not in (18, 28, 56):
                            break
                    data = tmp_path.read_bytes() if tmp_path.exists() else b""
                    if rc == 0 and data[:4] == b"%PDF":
                        pdf_bytes = data
                        last_err = None
                        break
                    last_err = f"curl_rc_{rc}"
                except Exception as ce:
                    last_err = f"curl_error:{ce}"
                finally:
                    if tmp_path and tmp_path.exists():
                        tmp_path.unlink(missing_ok=True)

    if not pdf_bytes or pdf_bytes[:4] != b"%PDF":
        return file_name, None, last_err or "download_failed"

    if save_local_path is not None:
        save_local_path.parent.mkdir(parents=True, exist_ok=True)
        save_local_path.write_bytes(pdf_bytes)
    return file_name, pdf_bytes, "ok"


def main():
    parser = argparse.ArgumentParser(description="Index Google Drive + missing official NCERT PDFs page-by-page.")
    parser.add_argument("--resume", action="store_true", help="Skip already-indexed files in data/drive_catalog.json and fetch only missing/failed ones.")
    args = parser.parse_args()

    drive_mgr = DriveManager(GOOGLE_DRIVE_FOLDER_URL)
    root_id = drive_mgr.folder_id
    if not root_id:
        raise ValueError("Invalid GOOGLE_DRIVE_FOLDER_URL")

    logger.info(f"Scanning Google Drive root folder {root_id}...")
    root_items = fetch_drive_items(root_id)

    tasks = []
    seen_filenames = set()

    for rid, rtip in root_items:
        grade = extract_grade(rtip)
        sub_items = fetch_drive_items(rid)
        for sid, stip in sub_items:
            clean_stip = re.sub(r"\bShared folder\b", "", stip, flags=re.IGNORECASE).strip()
            if "folder" in stip.lower():
                # Skip pure English storybooks to keep UPSC GS/Science index lean and accurate
                if "english" in clean_stip.lower() or "englisg" in clean_stip.lower():
                    logger.info(f"Skipping school English reader folder: {clean_stip}")
                    continue
                files = fetch_drive_items(sid)
                for fid, ftip in files:
                    if "pdf" in ftip.lower():
                        fname = re.sub(r"\s+PDF$", "", ftip, flags=re.IGNORECASE).strip()
                        seen_filenames.add(fname.lower())
                        tasks.append((grade, clean_stip, fid, fname, None, None))
            elif "pdf" in stip.lower():
                fname = re.sub(r"\s+PDF$", "", stip, flags=re.IGNORECASE).strip()
                seen_filenames.add(fname.lower())
                tasks.append((grade, re.sub(r"\bShared folder\b", "", rtip, flags=re.IGNORECASE).strip(), sid, fname, None, None))

    logger.info(f"Found {len(tasks)} UPSC-relevant PDFs in Google Drive. Checking missing official NCERTs...")

    # Download & index any missing official public NCERT books from ncert.nic.in
    for grade, folder_label, book_title, file_list in OFFICIAL_NCERT_SUPPLEMENTS:
        for fname in file_list:
            if fname.lower() in seen_filenames:
                continue
            official_url = f"https://ncert.nic.in/textbook/pdf/{fname}"
            save_path = UPLOAD_READY_DIR / f"{grade} source" / folder_label / fname
            tasks.append((grade, folder_label, f"ncert:{fname}", fname, official_url, save_path))

    logger.info(f"Indexing total {len(tasks)} PDFs (Drive + official missing NCERTs) in parallel...")

    all_pages = []
    catalog_files = []
    ok_count = 0
    err_count = 0

    if args.resume and BOOK_INDEX_PATH.exists() and DRIVE_CATALOG_PATH.exists():
        with gzip.open(BOOK_INDEX_PATH, "rt", encoding="utf-8") as gz:
            all_pages = json.load(gz)
        with open(DRIVE_CATALOG_PATH, "r", encoding="utf-8") as cf:
            prev_cat = json.load(cf)
            catalog_files = prev_cat.get("files", [])
        done_keys = {(str(c.get("file_id", "")), str(c.get("file_name", "")).lower()) for c in catalog_files}
        pending = [t for t in tasks if (str(t[2]), str(t[3]).lower()) not in done_keys]
        ok_count = len(catalog_files)
        logger.info(f"Resume mode: keeping {ok_count} already-indexed PDFs, fetching {len(pending)} remaining PDFs...")
        tasks = pending

    if tasks:
        with ThreadPoolExecutor(max_workers=6) as executor:
            futures = {executor.submit(download_pdf_bytes, t): t for t in tasks}
            for i, fut in enumerate(as_completed(futures), 1):
                t = futures[fut]
                fname, pdf_bytes, status = fut.result()
                if status == "ok" and pdf_bytes:
                    try:
                        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
                        book_title = infer_book_title(fname, t[1])
                        pages = []
                        for pno in range(len(doc)):
                            txt = doc[pno].get_text() or ""
                            txt = re.sub(r"\s+", " ", txt).strip()
                            if len(txt) < 30:
                                continue
                            pages.append({
                                "g": t[0],
                                "f": t[1],
                                "b": book_title,
                                "fn": fname,
                                "id": t[2],
                                "u": t[4] or "",
                                "p": pno + 1,
                                "t": txt,
                            })
                        doc.close()
                        ok_count += 1
                        all_pages.extend(pages)
                        catalog_files.append({
                            "grade": t[0],
                            "folder": t[1],
                            "file_name": fname,
                            "book_title": book_title,
                            "file_id": t[2],
                            "pages": len(pages),
                            "source": "ncert.nic.in" if str(t[2]).startswith("ncert:") else "google_drive",
                        })
                    except Exception as e:
                        err_count += 1
                        logger.warning(f"PDF parse error {fname}: {e}")
                else:
                    err_count += 1
                    logger.warning(f"Skipped {fname}: {status}")
                if i % 15 == 0 or i == len(tasks):
                    logger.info(f"Progress: {i}/{len(tasks)} remaining PDFs processed ({len(all_pages)} total pages)")

    # Sort deterministically by grade, folder, file_name, page
    all_pages.sort(key=lambda x: (x["g"], x["f"], x["fn"], x["p"]))
    catalog_files.sort(key=lambda x: (x["grade"], x["folder"], x["file_name"]))

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    with gzip.open(BOOK_INDEX_PATH, "wt", encoding="utf-8") as gz:
        json.dump(all_pages, gz, ensure_ascii=False)

    grades_present = sorted(list({c["grade"] for c in catalog_files}))
    catalog = {
        "total_files": ok_count,
        "failed_or_skipped": err_count,
        "total_pages": len(all_pages),
        "grades": grades_present,
        "files": catalog_files,
    }
    with open(DRIVE_CATALOG_PATH, "w", encoding="utf-8") as cf:
        json.dump(catalog, cf, indent=2, ensure_ascii=False)

    size_mb = round(BOOK_INDEX_PATH.stat().st_size / (1024 * 1024), 2)
    logger.info(f"DONE! Indexed {ok_count} PDFs / {len(all_pages)} pages -> {BOOK_INDEX_PATH} ({size_mb} MB gzipped)")


if __name__ == "__main__":
    main()
