# -*- coding: utf-8 -*-
"""
Scraper quesiti Addetti Antincendio FOR2/FOR3 (DM 2 settembre 2021)
Fonte: tastoeffeuno.it — contenuti pubblici e gratuiti, nessuna autenticazione.

Strategia:
  1. Discovery: gruppi.asp?ID=1|2 -> elenco link gruppi_test.asp (fallback deterministico)
  2. Per ogni gruppo: GET gruppi_test.asp (domande + opzioni + campi form)
     poi POST a gruppi_test_correttore.asp -> ogni opzione marcata V/F
  3. Le opzioni vengono riportate in ordine canonico (ID interno del sito)
  4. Output: data/questions.json + data/questions.csv + data/img/*.jpg
"""

import csv
import json
import re
import sys
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import requests
from bs4 import BeautifulSoup

BASE = "https://www.tastoeffeuno.it/QUIZ/AddettiAntincendioFOR2FOR3/"
RATE_SECONDS = 2.0
RETRIES = 3
BACKOFFS = [5, 10, 20]

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IMG_DIR = DATA / "img"
LOG_FILE = DATA / "scrape_log.txt"

LEVELS = {
    1: {"name": "FOR2", "expected": 294, "abs_offset": 0},
    2: {"name": "FOR3", "expected": 345, "abs_offset": 294},
}

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Accept-Language": "it-IT,it;q=0.9",
})

_last_request = [0.0]
_log_lines = []


def log(msg):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    _log_lines.append(line)


def throttle():
    elapsed = time.time() - _last_request[0]
    if elapsed < RATE_SECONDS:
        time.sleep(RATE_SECONDS - elapsed)
    _last_request[0] = time.time()


def fetch(url, method="GET", data=None):
    """GET/POST con rate limiting e retry con backoff. Ritorna testo decodificato cp1252."""
    for attempt in range(RETRIES):
        throttle()
        try:
            if method == "POST":
                r = session.post(url, data=data, timeout=30)
            else:
                r = session.get(url, timeout=30)
            r.raise_for_status()
            # le pagine dichiarano windows-1252; fallback utf-8 se il decode produce mojibake
            text = r.content.decode("cp1252", errors="replace")
            if "TastoEffeUno" not in text:
                raise ValueError("pagina senza marker atteso (possibile anti-scraping)")
            return text
        except Exception as e:
            if attempt < RETRIES - 1:
                wait = BACKOFFS[attempt]
                log(f"  RETRY {attempt + 1}/{RETRIES} tra {wait}s — {url} — {e}")
                time.sleep(wait)
            else:
                log(f"  FALLITO dopo {RETRIES} tentativi: {url} — {e}")
                raise


def fetch_binary(url):
    for attempt in range(RETRIES):
        throttle()
        try:
            r = session.get(url, timeout=30)
            r.raise_for_status()
            return r.content
        except Exception as e:
            if attempt < RETRIES - 1:
                time.sleep(BACKOFFS[attempt])
            else:
                log(f"  Immagine fallita: {url} — {e}")
                return None


def norm_text(s):
    """Normalizza per il matching testuale tra pagina domande e correttore."""
    s = unicodedata.normalize("NFKC", s)
    s = s.replace(" ", " ")
    s = re.sub(r"\s+", " ", s).strip().lower()
    return s


def clean(s):
    s = s.replace(" ", " ")
    return re.sub(r"\s+", " ", s).strip()


def discover_groups(level_id):
    """Fase 1: estrae i link dei gruppi dalla pagina indice, con fallback deterministico."""
    url = f"{BASE}gruppi.asp?ID={level_id}"
    html = fetch(url)
    links = re.findall(r"href='(gruppi_test\.asp[^']+)'", html)
    links = [l.replace("&amp;", "&") for l in links]
    if links:
        log(f"{LEVELS[level_id]['name']}: {len(links)} gruppi trovati nell'indice")
        return [BASE + l for l in links]
    # fallback: generazione deterministica
    log(f"{LEVELS[level_id]['name']}: indice vuoto, uso URL deterministici")
    total = LEVELS[level_id]["expected"]
    offset = LEVELS[level_id]["abs_offset"]
    out = []
    for start in range(1, total + 1, 10):
        end = min(start + 9, total)
        out.append(
            f"{BASE}gruppi_test.asp?ID={level_id}&VIS={start}-{end}"
            f"&DA={start + offset}&A={end + offset}&G=10&GT=10"
        )
    return out


def parse_group_page(html):
    """Estrae domande, opzioni (con ID canonico) e campi del form da gruppi_test.asp."""
    soup = BeautifulSoup(html, "html.parser")
    form = soup.find("form")
    if not form:
        raise ValueError("form non trovato")
    action = form.get("action", "").replace("&amp;", "&")

    questions = []
    post_data = {}
    for fs in form.find_all("fieldset"):
        legend = fs.find("legend")
        hidden_dom = legend.find("input", {"type": "hidden"})
        # il campo nascosto DOMANDA è il numero assoluto nel DB combinato;
        # il numero visibile nella legend (e nel correttore) è relativo al livello
        abs_num = int(hidden_dom["value"])
        post_data[hidden_dom["name"]] = hidden_dom["value"]
        raw_text = clean(legend.get_text())
        m = re.match(r"^(\d+)\.\s*(.*)$", raw_text, re.S)
        q_num = int(m.group(1)) if m else abs_num
        q_text = m.group(2) if m else raw_text

        img = fs.find("img")
        image = img["src"] if img else None

        options = []  # (option_id, text)
        for lab in fs.find_all("label"):
            radio = lab.find("input", {"type": "radio"})
            options.append({"id": int(radio["value"]), "text": clean(lab.get_text()),
                            "radio_name": radio["name"]})
        for hid in fs.find_all("input", {"type": "hidden"}):
            if hid["name"].startswith("ORDINE"):
                post_data[hid["name"]] = hid["value"]
        if options:
            post_data[options[0]["radio_name"]] = str(options[0]["id"])
        questions.append({"number": q_num, "abs_number": abs_num, "text": q_text,
                          "image": image, "options": options})
    return action, post_data, questions


def parse_corrector(html):
    """Estrae da gruppi_test_correttore.asp la mappa numero domanda -> opzioni con flag V/F."""
    soup = BeautifulSoup(html, "html.parser")
    result = {}
    for box in soup.find_all("div", class_="boxquesito"):
        dom = box.find("div", class_="domanda")
        m = re.match(r"(\d+)\.\s*(.*)", clean(dom.get_text()), re.S)
        q_num = int(m.group(1))
        opts = []
        for div in box.find_all("div", class_=re.compile(r"^rispost")):
            raw = clean(div.get_text())
            fm = re.match(r"^([VF])\s*\|\s*(.*)$", raw, re.S)
            if not fm:
                continue
            opts.append({"correct": fm.group(1) == "V", "text": clean(fm.group(2))})
        result[q_num] = opts
    return result


def scrape_level(level_id):
    info = LEVELS[level_id]
    level = info["name"]
    group_urls = discover_groups(level_id)
    all_questions = []
    failed_groups = []

    for gi, url in enumerate(group_urls, 1):
        try:
            html = fetch(url)
            action, post_data, questions = parse_group_page(html)
            corr_html = fetch(BASE + action, method="POST", data=post_data)
            corrections = parse_corrector(corr_html)
        except Exception as e:
            log(f"{level} gruppo {gi}: ERRORE {e}")
            failed_groups.append(url)
            continue

        for q in questions:
            corr = corrections.get(q["number"])
            if not corr:
                log(f"{level} Q{q['number']}: assente nel correttore")
                failed_groups.append(url)
                continue
            # match testuale correttore -> opzioni con ID canonico
            by_text = {norm_text(o["text"]): o["id"] for o in q["options"]}
            merged = []
            match_ok = True
            for c in corr:
                oid = by_text.get(norm_text(c["text"]))
                if oid is None:
                    match_ok = False
                merged.append({"id": oid, "text": c["text"], "correct": c["correct"]})
            if match_ok and all(o["id"] for o in merged):
                merged.sort(key=lambda o: o["id"])  # ordine canonico del sito
            n_correct = sum(o["correct"] for o in merged)
            if n_correct != 1:
                log(f"{level} Q{q['number']}: ATTENZIONE {n_correct} risposte corrette")

            letters = "ABCDEF"
            options = {letters[i]: o["text"] for i, o in enumerate(merged)}
            correct_letter = next(
                (letters[i] for i, o in enumerate(merged) if o["correct"]), None)

            group_num = (q["number"] - 1) // 10 + 1
            all_questions.append({
                "id": f"{level}_{q['number']}",
                "level": level,
                "question_number": q["number"],
                "absolute_number": q["abs_number"],
                "question_text": q["text"],
                "image": q["image"],
                "options": options,
                "correct_answer": correct_letter,
                "group": group_num,
                "source_url": url,
            })
        done = len([x for x in all_questions])
        log(f"{level} gruppo {gi}/{len(group_urls)} ok — totale {done} quesiti")

    return all_questions, failed_groups


def download_images(questions):
    todo = sorted({q["image"] for q in questions if q["image"]})
    log(f"Download {len(todo)} immagini...")
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    ok = 0
    for src in todo:
        name = src.split("/")[-1]
        dest = IMG_DIR / name
        if dest.exists():
            ok += 1
            continue
        content = fetch_binary(BASE + src)
        if content:
            dest.write_bytes(content)
            ok += 1
    log(f"Immagini scaricate: {ok}/{len(todo)}")
    # normalizza il campo image al solo filename
    for q in questions:
        if q["image"]:
            q["image"] = q["image"].split("/")[-1]


def main():
    DATA.mkdir(parents=True, exist_ok=True)
    started = datetime.now(timezone.utc)
    # opzionale: elenco di livelli da (ri)scaricare, es. "python scrape_tastoeffeuno.py 2"
    requested = [int(a) for a in sys.argv[1:]] or list(LEVELS)
    all_q = []
    json_file = DATA / "questions.json"
    if json_file.exists():
        prev = json.loads(json_file.read_text(encoding="utf-8"))
        keep = {info["name"] for lid, info in LEVELS.items() if lid not in requested}
        all_q = [q for q in prev["questions"] if q["level"] in keep]
        if all_q:
            log(f"Conservati {len(all_q)} quesiti da run precedente ({', '.join(sorted(keep))})")
    failures = {}
    for level_id in requested:
        qs, failed = scrape_level(level_id)
        all_q.extend(qs)
        if failed:
            failures[LEVELS[level_id]["name"]] = sorted(set(failed))

    # verifica completezza
    for level_id, info in LEVELS.items():
        got = len([q for q in all_q if q["level"] == info["name"]])
        status = "OK" if got == info["expected"] else "INCOMPLETO"
        log(f"COMPLETEZZA {info['name']}: {got}/{info['expected']} {status}")
    no_answer = [q["id"] for q in all_q if not q["correct_answer"]]
    if no_answer:
        log(f"ATTENZIONE senza risposta corretta: {no_answer}")

    download_images(all_q)

    all_q.sort(key=lambda q: q["absolute_number"])
    payload = {
        "metadata": {
            "source": "tastoeffeuno.it",
            "scraped_at": started.isoformat(),
            "decree_reference": "DM 2 settembre 2021",
            "total_questions": len(all_q),
            "levels": {info["name"]: len([q for q in all_q if q["level"] == info["name"]])
                       for info in LEVELS.values()},
        },
        "questions": all_q,
    }
    (DATA / "questions.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    with open(DATA / "questions.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "level", "question_number", "question_text",
                    "option_a", "option_b", "option_c", "option_d",
                    "correct_answer", "image", "group", "source_url"])
        for q in all_q:
            o = q["options"]
            w.writerow([q["id"], q["level"], q["question_number"], q["question_text"],
                        o.get("A", ""), o.get("B", ""), o.get("C", ""), o.get("D", ""),
                        q["correct_answer"], q["image"] or "", q["group"], q["source_url"]])

    if failures:
        log(f"GRUPPI FALLITI: {json.dumps(failures, indent=2)}")
    LOG_FILE.write_text("\n".join(_log_lines), encoding="utf-8")
    log(f"FINITO: {len(all_q)} quesiti -> {DATA}")
    return 0 if not failures and not no_answer else 1


if __name__ == "__main__":
    sys.exit(main())
