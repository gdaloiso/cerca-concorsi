"""Collegamento a inPA (portale.inpa.gov.it): API pubblica di ricerca dei concorsi aperti + dettaglio."""
import io, json, logging, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)
MEDIA = "https://portale.inpa.gov.it/api/media"
MAX_PDF = 20_000_000   # byte
MAX_ALLEGATI = 4       # per bando (il bando vero è di solito il primo)

API = "https://portale.inpa.gov.it/concorsi-smart/api/concorso-public-area"
UA = {"User-Agent": "CercaConcorsi/0.1 (progetto personale)", "Accept": "application/json",
      "Content-Type": "application/json"}
MESI = "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split()


def _req(url, body=None):
    for _ in range(3):
        try:
            req = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read())
        except Exception:
            continue
    return None


def _strip(html):
    html = re.sub(r"(?s)<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", html.replace("&nbsp;", " ")).strip()


def _data_it(iso):
    if not iso:
        return None
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZoneInfo("Europe/Rome"))
    return f"{d.day} {MESI[d.month - 1]} {d.year}"


def _allegati_ids(d):
    """mediaId degli allegati, con il BANDO_CONCORSO per primo."""
    al = sorted(d.get("allegati") or [], key=lambda a: a.get("tipo") != "BANDO_CONCORSO")
    return [a["mediaId"] for a in al if a.get("mediaId")]


def _pdf_text(media_id):
    """Testo di un allegato PDF di inPA ('' se non è un PDF, è troppo grande o non si legge)."""
    try:
        req = urllib.request.Request(f"{MEDIA}/{media_id}", headers={"User-Agent": UA["User-Agent"]})
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read(MAX_PDF + 1)
        if len(raw) > MAX_PDF or not raw.startswith(b"%PDF"):
            return ""
        return "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(raw)).pages)
    except Exception:
        return ""


def testo_allegati(ids):
    return "\n".join(filter(None, (_pdf_text(i) for i in ids[:MAX_ALLEGATI])))


def rileggi_allegati(bandi, workers=8):
    """Backfill: per i bandi inPA già salvati e senza classi, scarica gli allegati PDF e restituisce {id: (testo, n_allegati)}."""
    def job(k):
        d = _req(f"{API}/{k.split(':', 1)[1]}") or {}
        ids = _allegati_ids(d)
        return k, ids, testo_allegati(ids)
    with ThreadPoolExecutor(workers) as ex:
        return {k: (t, ids) for k, ids, t in ex.map(job, bandi)}


def lista_aperti(size=200):
    out, page = [], 0
    while True:
        r = _req(f"{API}/search-better?page={page}&size={size}", {"text": "", "status": ["OPEN"]})
        if not r:
            break
        out += r.get("content", [])
        page += 1
        if r.get("last") or page >= r.get("totalPages", 0):
            break
    return out


def raccogli(workers=8, noti=()):
    """Restituisce {chiave: dict-bando-grezzo} con testo da analizzare (PDF allegati letti solo per i bandi non in `noti`)."""
    elenco = lista_aperti()
    def det(it):
        return it, _req(f"{API}/{it['id']}")
    res = {}
    with ThreadPoolExecutor(workers) as ex:
        for it, d in ex.map(det, elenco):
            d = d or {}
            ids = _allegati_ids(d)
            pdf = "" if f"inpa:{it['id']}" in noti else testo_allegati(ids)
            testo = " ".join(filter(None, [it.get("titolo"), it.get("figuraRicercata"), _strip(d.get("descrizione")),
                                           _strip(d.get("requisitiSpecifici")), pdf]))
            links = [u for u in (d.get("linkSitoPA"), d.get("linkReindirizzamento")) if u and u.startswith("http")]
            res[f"inpa:{it['id']}"] = {
                "id": f"inpa:{it['id']}",
                "pubblicato": (it.get("dataPubblicazione") or "")[:10],
                "ente": ", ".join(it.get("entiRiferimento") or []) or "n/d",
                "url": f"https://www.inpa.gov.it/bandi-e-avvisi/dettaglio-bando-avviso/?concorso_id={it['id']}",
                "scadenza": _data_it(it.get("dataScadenza")),
                "titolo": re.sub(r"\s+", " ", it.get("titolo") or "").strip(),
                "sedi": it.get("sedi") or [],
                "categoria": ", ".join(it.get("categorie") or []),
                "testo": testo, "urls": links, "pdf_letto": True,
            }
    return res
