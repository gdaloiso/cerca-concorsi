from classes import extract_classes, extract_old, verdict

def test_basic():
    t = "laurea triennale classe L-11 o laurea magistrale classe LM-36 (ex 41/S)"
    assert extract_classes(t) == ["L-11", "LM-36"]

def test_variants_and_linebreak():
    t = "titolo di studio: lauree delle classi L11, L 12 e LM-\n16"
    assert extract_classes(t) == ["L-11", "L-12", "LM-16"]

def test_no_false_positive():
    assert extract_classes("articolo L 5 della legge, sede a Roma") == []

def test_verdict():
    assert verdict(["L-11"], {"L-11", "LM-36"}) == "idoneo"
    assert verdict(["LM-16"], {"L-11", "LM-36"}) == "non_idoneo"
    assert verdict([], {"L-11"}) == "forse"

def test_old_classes():
    assert extract_classes("laurea specialistica classe 41/S") == ["LM-36"]
    assert extract_classes("diploma di laurea classe 11 (DM 509)") == ["L-11"]
    assert extract_old("laurea classi 3, 11 e 12") == ["03", "11", "12"]

def test_old_no_false_positive():
    assert extract_old("classe 2 dell'articolo 5 del regolamento") == []
