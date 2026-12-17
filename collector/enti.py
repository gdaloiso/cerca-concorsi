"""Legge i testi dei bandi dai siti degli enti: URL citati nel testo della Gazzetta, pagina + PDF collegati."""
import io, logging, re, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser

from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)
UA = {"User-Agent": "CercaConcorsi/0.1 (progetto personale, lettura bandi pubblici)"}
URL_RE = re.compile(r"(?:https?://|www\.)[^\s<>\")\]]+", re.I)
KEYWORDS = re.compile(r"bando|avviso|concors|selezione|allegat|requisit|domanda|ammission", re.I)
SKIP_HOSTS = ("gazzettaufficiale.it", "inpa.gov.it", "facebook.com", "twitter.com", "linkedin.com", "youtube.com")
MAX_BYTES = 6_000_000


def find_urls(text: str) -> list[str]:
    text = re.sub(r"-\s*\n\s*", "-", text.replace("\u00ad", ""))
    text = re.sub(r"(?<=[/\w.-])\s*\n\s*(?=[\w/.-]+\.[a-z]{2,}|[\w-]+/)", "", text)  # URL spezzati a capo
    out = []
    for u in URL_RE.findall(text):
        u = u.rstrip(".,;:)")
        if u.lower().startswith("www."):
            u = "https://" + u
        host = urllib.parse.urlparse(u).netloc.lower()
        if host and not any(h in host for h in SKIP_HOSTS) and u not in out:
            out.append(u)
    return out[:3]


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links, self.text, self._href, self._skip = [], [], None, 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1
        if tag == "a":
            self._href = dict(attrs).get("href")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript"):
            self._skip -= 1
        if tag == "a":
            self._href = None

    def handle_data(self, data):
        if self._skip:
            return
        self.text.append(data)
        if self._href:
            self.links.append((self._href, data))


def _fetch(url: str):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
            ctype = r.headers.get("Content-Type", "").lower()
            data = r.read(MAX_BYTES)
            return ctype, data, r.geturl()
    except Exception:
        return None, None, url


def _pdf_text(data: bytes) -> str:
    try:
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    except Exception:
        return ""


def read_url(url: str, follow=True, depth_budget=4) -> str:
    """Testo della pagina/PDF; se è una pagina HTML segue i link più promettenti (bando, avviso, allegato…)."""
    ctype, data, final = _fetch(url)
    if not data:
        return ""
    if "pdf" in ctype or data[:4] == b"%PDF":
        return _pdf_text(data)
    parser = _Links()
    try:
        parser.feed(data.decode("utf-8", "replace"))
    except Exception:
        return ""
    text = " ".join(parser.text)
    if follow:
        host = urllib.parse.urlparse(final).netloc
        seen = []
        for href, label in parser.links:
            full = urllib.parse.urljoin(final, href or "")
            if (not full.startswith("http") or full in seen or urllib.parse.urlparse(full).netloc != host
                    or not (KEYWORDS.search(label) or KEYWORDS.search(full)) or full.rstrip("/") == final.rstrip("/")):
                continue
            seen.append(full)
            if len(seen) >= depth_budget:
                break
        for full in seen:
            text += "\n" + read_url(full, follow=False)
    return text


def read_bando(urls: list[str]) -> tuple[str, list[str]]:
    texts, ok = [], []
    for u in urls:
        t = read_url(u)
        if t.strip():
            texts.append(t)
            ok.append(u)
    return "\n".join(texts)[:600_000], ok


def read_many(jobs: dict[str, list[str]], workers=8) -> dict[str, tuple[str, list[str]]]:
    with ThreadPoolExecutor(workers) as ex:
        futs = {k: ex.submit(read_bando, v) for k, v in jobs.items()}
        return {k: f.result() for k, f in futs.items()}
