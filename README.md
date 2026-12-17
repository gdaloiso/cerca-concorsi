# Cerca Concorsi

Elenca i concorsi pubblici (Gazzetta Ufficiale, 4ª Serie Speciale) e li etichetta come
**Idoneo / Forse / Non idoneo** in base alle classi di laurea del tuo profilo (es. L-11, LM-36).
Tutto gratuito: nessun modello, solo regole a codice.

- `collector/` — raccolta giornaliera (Python): scarica indice + PDF di ogni uscita, estrae le classi di laurea con regex.
- `docs/` — web app statica (GitHub Pages: Settings → Pages → branch main, cartella /docs). Il profilo resta nel browser.
- `.github/workflows/collect.yml` — esegue la raccolta ogni giorno e committa `docs/data/bandi.json`.

Provare in locale: `pip install -r requirements.txt && python collector/collect.py`, poi `python -m http.server -d docs`.

Classi vecchie: `collector/equivalenze.py` (tabelle MUR e D.M. 9 luglio 2009) converte lauree specialistiche (es. 41/S) e classi DM 509 nelle classi nuove.
Siti degli enti: `collector/enti.py` legge pagine e PDF degli indirizzi citati nel bando, una volta sola per bando.

Limiti noti: inPA non è collegato; le lauree del vecchio ordinamento (per nome) non sono mappate;
i bandi senza classi indicate risultano "Forse".
