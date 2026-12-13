from pathlib import Path
import hashlib, requests

def download_pdf(url: str, destination: Path, timeout=30, user_agent="A-Share-Finance-Collector/0.1"):
    destination.parent.mkdir(parents=True, exist_ok=True)
    response = requests.get(url, timeout=timeout, headers={"User-Agent": user_agent})
    response.raise_for_status()
    payload = response.content
    if not payload.startswith(b"%PDF-") and "pdf" not in response.headers.get("Content-Type", "").lower():
        raise ValueError(f"Document is not a PDF: {url}")
    destination.write_bytes(payload)
    return hashlib.sha256(payload).hexdigest(), len(payload)

def extract_pdf_text(path: Path):
    try:
        import fitz
    except ImportError as exc:
        raise RuntimeError("PyMuPDF is required for PDF text extraction") from exc
    with fitz.open(path) as document:
        return "\n".join(page.get_text("text") for page in document).strip()
