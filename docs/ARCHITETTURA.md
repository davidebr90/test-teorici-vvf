# Architettura e dati

## Visione d'insieme

```
sorgenti                        pipeline                    piattaforma
─────────────                   ─────────────               ─────────────
tastoeffeuno.it  ──────────►  scrape_tastoeffeuno.py  ──►  data/questions.json
(FOR2/FOR3, DM 2/9/2021)                                        │
                                                                ▼
PDF "Test completo            parse_pdf_bank.py    ──►  data/pdf_bank.json
(con risposta)" 4ES 606                                         │
(DM 10/3/1998)                                                  ▼
                              build_web_data.py    ──►  web/data/banks.js
                                                          (usato dall'app)
```

L'app (`web/`) è una **SPA vanilla JavaScript senza dipendenze né build**:
tutto lo stato di navigazione è in memoria, i progressi dell'utente in
`localStorage`, i dati dei quesiti in un unico file JS caricato all'avvio.

## I due banchi quesiti

| | Banco nuovo | Banco storico |
|---|---|---|
| Fonte | tastoeffeuno.it (sezione FOR2/FOR3) | PDF «Test completo (con risposta)», sigla 4ES 606 |
| Normativa | DM 2 settembre 2021 | DM 10 marzo 1998 + Circ. 5301/6104 del 12/12/98 |
| Contenuto | 294 (FOR2) + 345 (FOR3) a risposta multipla, 37 con pittogramma | 60 a risposta multipla + 550 Vero/Falso con capitolo |
| File | `data/questions.json` / `.csv` | `data/pdf_bank.json` / `.csv` |

I due banchi sono quasi del tutto disgiunti (solo ~14 quesiti in comune) e
vengono mantenuti separati: il banco storico cita norme abrogate e viene
proposto nell'app con un avviso dedicato.

## Gli script (`scraper/`)

Richiedono Python 3 con `requests`, `beautifulsoup4`, `pymupdf`
(più `pillow` per rigenerare le icone).

### `scrape_tastoeffeuno.py`

Scarica i quesiti FOR2/FOR3 con rate limiting (1 richiesta/2 s) e retry con
backoff. Punti chiave del funzionamento:

- le pagine indice `gruppi.asp?ID=1|2` elencano i gruppi da 10 quesiti;
- per ogni gruppo, la pagina `gruppi_test.asp` fornisce testi e opzioni, e il
  **correttore** `gruppi_test_correttore.asp` (chiamato in POST col form
  compilato) restituisce ogni opzione marcata V/F: da lì si ricava la
  risposta corretta;
- in FOR3 la numerazione visibile è relativa al livello (1-345) mentre il
  campo nascosto `DOMANDA` è assoluto (295-639): lo script traccia entrambe;
- le opzioni vengono riportate all'ordine canonico del database del sito
  (a video sono mescolate a ogni caricamento);
- encoding delle pagine: `windows-1252`.

Uso: `python scraper/scrape_tastoeffeuno.py` (tutto) oppure
`python scraper/scrape_tastoeffeuno.py 2` (solo FOR3, mantiene il resto).

### `parse_pdf_bank.py`

Estrae il banco storico dal PDF. Particolarità gestite:

- la sezione Vero/Falso **riparte da 1** dopo i 60 quesiti a risposta
  multipla, con formato del numero misto (riga propria oppure «N testo»);
- refusi del PDF (es. colonne «V V» invece di «V F») gestiti da uno scanner
  sequenziale sui numeri crescenti anziché da una regex unica.

### `build_web_data.py`

Unifica i due banchi in `web/data/banks.js` (`window.QUIZ_DATA`), insieme ai
metadati dei quattro archivi mostrati in home (descrizioni, avvisi, conteggi).
Si usa un file JS anziché JSON+fetch così l'app funziona anche aperta da
`file://`.

## Formato di un quesito (in `banks.js`)

```js
{
  id: "FOR2_121",          // univoco: FOR2_n / FOR3_n / OLD_RM_n / OLD_VF_n
  n: 121,                   // numero nel banco
  text: "…testo della domanda…",
  opts: { A: "…", B: "…", C: "…" },   // oppure { V: "Vero", F: "Falso" }
  ans: "C",                 // chiave della risposta corretta
  img: "img/site/121.jpg", // opzionale: pittogramma
  cap: "La protezione antincendio",  // opzionale: capitolo (banco storico)
  exp: "…"                  // opzionale: spiegazione normativa (in arrivo)
}
```

Il campo `exp` è già supportato dall'interfaccia: quando presente viene
mostrato nel pannello che si apre dopo ogni risposta in modalità Allenamento.

## L'app (`web/`)

- `index.html` — shell statica (header, footer, contenitore `#app`)
- `js/app.js` — router a viste (home → modalità → quiz → risultato),
  motore del quiz, statistiche in `localStorage` (chiave `vvf-quiz-v1`),
  sezione Curiosità, gestione tema
- `css/style.css` — design system (variabili CSS, tema chiaro/scuro,
  animazioni ✓/✗, layout responsive)
- `sw.js` — service worker: precache dell'app shell, runtime network-first
  per i file dell'app (aggiornamenti immediati, offline come fallback) e
  cache-first per i font
- `manifest.webmanifest` + `img/icon-*.png` — installazione come PWA

## Aggiungere una curiosità

Le curiosità sono nell'array `CURIOSITA` in `web/js/app.js`: basta aggiungere
un oggetto `{ id, title, teaser, html }` e la card compare in home.
