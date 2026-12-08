"""Runtime retrieval of official PNU documents (webpages and PDFs)."""

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader

from src.config import LOCAL_DATA_DIR, OFFICIAL_SOURCES

HEADERS = {"User-Agent": "Mozilla/5.0 (PNU-academic-assistant; student project)"}


def fetch_webpage(url):
    """Download a webpage and return its readable text."""
    response = requests.get(url, timeout=15, headers=HEADERS)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer"]):
        tag.decompose()
    return soup.get_text(separator=" ", strip=True)


def _read_pdf_bytes(data):
    """Return a list of page texts (page boundaries are preserved)."""
    reader = PdfReader(BytesIO(data))
    return [(page.extract_text() or "") for page in reader.pages]


def extract_pdf_pages(pdf_url, local_file=None, offline=False):
    """Return (pages, origin, retrieved_at).

    Downloads the PDF at runtime. If `offline` is True, or the download fails and a
    local copy exists in ./data, the local copy is used instead. `origin` records
    which one was used, so every evaluation run is traceable.
    """
    retrieved_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    local_path = Path(LOCAL_DATA_DIR, local_file) if local_file else None

    if not offline:
        try:
            response = requests.get(pdf_url, timeout=30, headers=HEADERS)
            response.raise_for_status()
            return _read_pdf_bytes(response.content), "download", retrieved_at
        except requests.RequestException as error:
            if not (local_path and local_path.exists()):
                raise
            print(f"[warn] Download failed ({error}); using local copy {local_path.name}")

    if local_path and local_path.exists():
        return _read_pdf_bytes(local_path.read_bytes()), "local_copy", retrieved_at
    raise FileNotFoundError(f"No local copy at {local_path}")


def load_official_documents(offline=False):
    """Load every official source as a list of page texts with metadata."""
    documents = []
    for source in OFFICIAL_SOURCES:
        pages, origin, retrieved_at = extract_pdf_pages(
            source["url"], source.get("local_file"), offline=offline
        )
        documents.append({**source, "pages": pages, "origin": origin, "retrieved_at": retrieved_at})
    return documents
