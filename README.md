# Deal Finder – app iPhone (MVP)

App iPhone che trova il miglior prezzo **finale** (spedizione e costi d'importazione inclusi) per un prodotto in Svizzera, cercando per testo, codice a barre o **foto** (stile Google Lens). Le regole vengono dal plugin `deal-finder` (find-deal / price-watch).

## Come funziona

1. **Cerca** – testo o EAN → backend → Google Shopping (via SerpApi, `gl=ch`) → offerte ordinate per prezzo finale in CHF.
2. **Codice a barre** – scanner live (VisionKit) → ricerca per EAN = variante esatta.
3. **Foto** – prima cerca un codice a barre nella foto *sul telefono* (gratis, nessun upload); se non c'è, invia la foto al backend → Google Lens (via SerpApi, `country=ch`) → nome prodotto suggerito (modificabile) → confronto prezzi.
4. **Prezzo finale (CH)** – prezzo + spedizione; per negozi esteri senza IVA svizzera: + IVA import 8,1 % (non riscossa se ≤ CHF 5) + tassa Posta (CHF 13 UE / 16 altri + 3 %). Dazi industriali aboliti dal 1.1.2024. Le offerte estere sono marcate **"stima"**.
5. **Verdetto affare** – lo storico prezzi lo costruisce il backend dalle ricerche fatte (SQLite). Con meno di 7 giorni osservati dice "storico insufficiente": nessun verdetto inventato.
6. **Osservati** – lista prodotti con prezzo obiettivo; aggiornando, notifica se: obiettivo raggiunto, minimo reale a 90 gg, o calo ≥ 5 %.

Grounding: solo prezzi letti dai risultati, con orario e fonte; un solo prezzo per offerta (totale se la spedizione è nota, altrimenti prezzo di listino con "+ spedizione"); il dettaglio con IVA e dogana è nel foglio ⓘ.

## Struttura

```
backend/   FastAPI (Python 3.11+): /search, /lens, /img/{token}, test pytest
ios/       SwiftUI (iOS 17+), progetto XcodeGen (project.yml)
```

## Avvio

**Backend**
```bash
cd backend
pip install -r requirements.txt
export SERPAPI_KEY=...            # serpapi.com (piano free: 250 ricerche/mese)
export PUBLIC_BASE_URL=https://tuo-server   # raggiungibile da internet: Google Lens legge la foto da qui
export APP_TOKEN=una-stringa-segreta        # opzionale
uvicorn app.main:app --host 0.0.0.0 --port 8000
pytest -q                          # 13 test
```
Per la ricerca con foto il backend deve essere pubblico (es. Render, Fly.io, Railway). Testo/EAN funziona anche in locale.

**App iPhone** (serve un Mac con Xcode)
```bash
brew install xcodegen
cd ios && xcodegen generate && open DealFinder.xcodeproj
```
Imposta il tuo Team in *Signing*, avvia sull'iPhone, poi in **Impostazioni** inserisci URL del backend (e token).

## Limiti noti

- Il codice Swift **non è stato compilato** (nessun toolchain Swift qui): al primo build in Xcode potrebbero servire piccole correzioni. Il backend è testato (13/13).
- Google Shopping mostra solo i negozi che pubblicano lì: può mancare qualche negozio presente su Toppreise.
- Il formato del campo `delivery` non è garantito: se non leggibile, spedizione "non verificata".
- Il paese del negozio non è noto: offerte in EUR trattate come "UE, IVA non riscossa" (stima prudente).
- Cambio →CHF da Frankfurter (tassi di riferimento BCE).
- Gli "Osservati" si aggiornano trascinando giù la lista (niente controlli in background per ora).
