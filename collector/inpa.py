"""Collegamento a inPA (portale.inpa.gov.it): API pubblica di ricerca dei concorsi aperti + dettaglio."""
import json, re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo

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


def raccogli(workers=8):
    """Restituisce {chiave: dict-bando-grezzo} con testo da analizzare."""
    elenco = lista_aperti()
    def det(it):
        return it, _req(f"{API}/{it['id']}")
    res = {}
    with ThreadPoolExecutor(workers) as ex:
        for it, d in ex.map(det, elenco):
            d = d or {}
            testo = " ".join(filter(None, [it.get("titolo"), it.get("figuraRicercata"), _strip(d.get("descrizione")),
                                           _strip(d.get("requisitiSpecifici"))]))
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
                "testo": testo, "urls": links,
            }
    return res
