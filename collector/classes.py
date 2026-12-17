"""Estrazione a regole delle classi di laurea citate in un bando (nessun modello a pagamento)."""
import re
from equivalenze import LS_TO_LM, L509_TO_L270

# L-11, L 11, L11, L-1, LM-36, LM36, LM-SC/GIUR, LMG/01, anche con a capo/trattini strani
_CODE = re.compile(
    r"\b(LMG\s*/\s*0?1|LM\s*[-\u2010-\u2015]?\s*(?:SC\s*[-/]\s*GIUR|SC\s*[-/]\s*ECO|\d{1,2})|L\s*[-\u2010-\u2015]\s*\d{1,2}(?!\d)|L\s*\d{1,2}(?!\d))\b",
    re.IGNORECASE,
)
_CONTEXT = re.compile(r"class[ei]|lauree?|diploma|titolo di studio|ordinamento", re.IGNORECASE)


def normalize(raw: str) -> str:
    s = re.sub(r"[\s\-\u2010-\u2015]+", "", raw.upper())
    if s.startswith("LMG"):
        return "LMG/01"
    m = re.match(r"^(LM|L)(.*)$", s)
    pref, rest = m.group(1), m.group(2)
    if rest.isdigit():
        rest = str(int(rest))
    return f"{pref}-{rest}"


def clean(text: str) -> str:
    text = text.replace("\u00ad", "")
    text = re.sub(r"-\s*\n\s*", "-", text)      # "LM-\n16" -> "LM-16"
    return re.sub(r"\s+", " ", text)


_LS = re.compile(r"(?<![\w/])(\d{1,3})\s*/\s*S\b")
_C509 = re.compile(
    r"class[ei](?:\s+di\s+laurea)?(?:\s+nn?\.?)?\s*((?:\d{1,2}(?!\d|\s*/\s*S)(?:\s*(?:,|;|e|o|ed|oppure)\s*)?)+)", re.IGNORECASE)
_DEGREE = re.compile(r"laure|specialistic|diploma", re.IGNORECASE)


def extract_old(text: str) -> list[str]:
    """Vecchie classi citate: lauree specialistiche (NN/S) e classi DM 509 (solo con 'laurea' nei dintorni)."""
    text = clean(text)
    found = set()
    for m in _LS.finditer(text):
        if f"{int(m.group(1))}/S" in LS_TO_LM:
            found.add(f"{int(m.group(1))}/S")
    for m in _C509.finditer(text):
        if not _DEGREE.search(text[max(0, m.start() - 80): m.end() + 40]):
            continue
        for n in re.findall(r"\d{1,2}", m.group(1)):
            key = f"{int(n):02d}"
            if key in L509_TO_L270:
                found.add(key)
    return sorted(found)


def old_to_new(old: list[str]) -> set[str]:
    out = set()
    for o in old:
        out.update(LS_TO_LM.get(o) or L509_TO_L270.get(o) or [])
    return out


def extract_classes(text: str) -> list[str]:
    """Classi nuove (L-xx / LM-xx) citate vicino a 'classe', 'laurea', 'titolo di studio',
    più gli equivalenti delle vecchie classi citate (es. 41/S -> LM-36)."""
    text = clean(text)
    found = set()
    for m in _CODE.finditer(text):
        window = text[max(0, m.start() - 200): m.end() + 40]
        if _CONTEXT.search(window):
            found.add(normalize(m.group(0)))
    found |= old_to_new(extract_old(text))
    return sorted(found, key=lambda c: (c.startswith("LM"), c))


def has_degree_requirement(text: str) -> bool:
    return bool(re.search(r"\blaurea\b|\blauree\b|diploma di laurea", clean(text), re.IGNORECASE))


def verdict(bando_classes: list[str], profile: set[str], has_degree: bool = True) -> str:
    """idoneo / non_idoneo / forse (stessa logica della pagina web)."""
    if bando_classes:
        return "idoneo" if profile & set(bando_classes) else "non_idoneo"
    return "forse" if has_degree else "forse"
