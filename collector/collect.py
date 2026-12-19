"""Raccolta giornaliera dei concorsi dalla Gazzetta Ufficiale, 4a Serie Speciale (ultimi 30 giorni).

Per ogni uscita: scarica l'indice (titolo, ente, scadenza) e il PDF completo, divide il testo per
codice redazionale (es. 26E06298) ed estrae le classi di laurea con regole a codice.
Output: docs/data/bandi.json (letto dalla pagina web). Solo libreria standard + pypdf.
"""
import io, json, logging, re, sys, time, urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

from pypdf import PdfReader
from classes import clean, extract_classes, extract_old, has_degree_requirement
from enti import find_urls, read_many
import inpa

BASE = "https://www.gazzettaufficiale.it"
UA = {"User-Agent": "CercaConcorsi/0.1 (progetto personale)"}
OUT = Path(__file__).resolve().parent.parent / "docs" / "data" / "bandi.json"
logging.getLogger("pypdf").setLevel(logging.ERROR)


def get(url: str, binary=False):
    for i in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                data = r.read()
                return data if binary else data.decode("utf-8", "replace")
        except Exception as e:
            print(f"  retry {i+1} {url}: {e}", file=sys.stderr)
            time.sleep(2 * (i + 1))
    return None


def strip(html: str) -> str:
    html = re.sub(r"(?s)<[^>]+>", " ", html)
    html = html.replace("&nbsp;", " ").replace("&#176;", "°")
    return re.sub(r"\s+", " ", html).strip()


def list_issues():
    html = get(f"{BASE}/30giorni/concorsi") or ""
    return sorted(set(re.findall(
        r"caricaDettaglio\?dataPubblicazioneGazzetta=(\d{4}-\d{2}-\d{2})&(?:amp;)?numeroGazzetta=(\d+)", html)))


def parse_issue_index(day: str, num: str):
    html = get(f"{BASE}/gazzetta/concorsi/caricaDettaglio?dataPubblicazioneGazzetta={day}&numeroGazzetta={num}&elenco30giorni=true") or ""
    items, ente = {}, ""
    for m in re.finditer(r'<span class="emettitore">(.*?)</span>|<a href="(/atto/concorsi/caricaDettaglioAtto/originario\?[^"]*?codiceRedazionale=(\w+))">(.*?)</a>', html, re.S):
        if m.group(1) is not None:
            ente = strip(m.group(1))
        else:
            code, inner = m.group(3), strip(m.group(4))
            d = items.setdefault(code, {"ente": ente, "url": BASE + m.group(2).replace("&amp;", "&"), "txt": ""})
            d["txt"] += " " + inner
    out = {}
    for code, d in items.items():
        scad = re.search(r"scad\.\s*([^)]+)\)", d["txt"])
        title = re.sub(r"CONCORSO.*?\)\s*", "", d["txt"], count=1) if scad else d["txt"]
        title = re.sub(r"\(\d{2}E\d{5}\)|\(GU n\.[^)]*\)", "", title)
        title = re.sub(r"Pag\.\s*\d+|-->", "", title).strip()
        out[code] = {"ente": d["ente"], "url": d["url"], "scadenza": scad.group(1).strip() if scad else None,
                     "titolo": re.sub(r"\s+", " ", title)}
    return out


def split_pdf(day: str, num: str):
    y, m, d = day.split("-")
    raw = get(f"{BASE}/eli/gu/{y}/{m}/{d}/{int(num)}/s4/pdf", binary=True)
    if not raw:
        return {}
    reader = PdfReader(io.BytesIO(raw))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    # nel corpo ogni bando termina con il codice redazionale su una riga a sé (es. "  26E06298 ")
    blocks, last = {}, 0
    for m_ in re.finditer(r"^[ \t]*(\d{2}E\d{5})[ \t]*$", text, re.M):
        blocks[m_.group(1)] = text[last:m_.start()]
        last = m_.end()
    return blocks


MESI = {m: i + 1 for i, m in enumerate("gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}


def scaduto(b) -> bool:
    m = re.search(r"(\d{1,2})\s+([a-zà]+)\s+(\d{4})", b.get("scadenza") or "", re.I)
    if not m or m.group(2).lower() not in MESI:
        return False
    return date(int(m.group(3)), MESI[m.group(2).lower()], int(m.group(1))) < date.today()


def arricchisci(bandi: dict):
    """Per i bandi aperti senza classi nel testo della GU, legge i siti degli enti citati nel testo (una sola volta)."""
    jobs = {k: b["urls"] for k, b in bandi.items()
            if not b["classi"] and b.get("urls") and not b.get("ente_letto") and not scaduto(b)}
    if not jobs:
        return
    print(f"Leggo i siti degli enti per {len(jobs)} bandi…")
    for k, (text, ok) in read_many(jobs).items():
        b = bandi[k]
        b["ente_letto"] = True
        if text:
            b["classi"] = extract_classes(text)
            b["vecchie"] = extract_old(text)
            b["laurea"] = has_degree_requirement(text) or b["laurea"]
            b["fonte"] = "ente"
            b["urls"] = ok
    print("  trovate classi per", sum(1 for k in jobs if bandi[k]["classi"]), "bandi")


def main():
    old = {}
    if OUT.exists():
        old = {b["id"]: b for b in json.loads(OUT.read_text(encoding="utf-8")).get("bandi", [])}
    bandi = dict(old)
    for day, num in list_issues():
        if any(b["gu"] == f"{day}#{num}" for b in old.values()):
            continue
        print(f"GU {num} del {day}")
        index, blocks = parse_issue_index(day, num), split_pdf(day, num)
        for code, meta in index.items():
            text = blocks.get(code, "")
            bandi[code] = {
                "id": code, "gu": f"{day}#{num}", "pubblicato": day, **meta,
                "classi": extract_classes(text) if text else [],
                "vecchie": extract_old(text) if text else [],
                "laurea": has_degree_requirement(text) if text else None,
                "testo_ok": bool(text),
                "urls": find_urls(text) if text else [],
                "fonte": "gazzetta",
            }
    print("inPA: scarico i concorsi aperti…")
    nuovi = 0
    for k, b in inpa.raccogli(noti=bandi).items():
        if k in bandi:
            continue
        testo = b.pop("testo")
        bandi[k] = {**b, "gu": "inpa", "classi": extract_classes(testo), "vecchie": extract_old(testo),
                    "laurea": has_degree_requirement(testo), "testo_ok": True, "fonte": "inpa"}
        nuovi += 1
    print(f"  {nuovi} nuovi da inPA")
    # bandi inPA già salvati senza classi: l'allegato PDF (il bando vero) non era mai stato letto
    da_rileggere = [k for k, b in bandi.items()
                    if b.get("fonte") in ("inpa", "ente") and k.startswith("inpa:")
                    and not b["classi"] and not b.get("pdf_letto") and not scaduto(b)]
    if da_rileggere:
        print(f"inPA: leggo gli allegati PDF di {len(da_rileggere)} bandi senza classi…")
        trovati = 0
        for k, (testo, ids) in inpa.rileggi_allegati(da_rileggere).items():
            b = bandi[k]
            b["pdf_letto"] = True
            if testo:
                b["classi"] = extract_classes(testo)
                b["vecchie"] = extract_old(testo)
                b["laurea"] = has_degree_requirement(testo) or b["laurea"]
                b["fonte"] = "inpa"
                b["ente_letto"] = bool(b["classi"]) or b.get("ente_letto", False)
                trovati += bool(b["classi"])
        print(f"  classi trovate per {trovati} bandi")
    arricchisci(bandi)
    kept = list(bandi.values())  # la pagina nasconde le scadute
    kept.sort(key=lambda b: b["pubblicato"], reverse=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"aggiornato": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                               "bandi": kept}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(kept)} bandi salvati in {OUT}")


if __name__ == "__main__":
    main()
