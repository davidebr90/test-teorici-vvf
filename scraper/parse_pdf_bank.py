# -*- coding: utf-8 -*-
"""
Parser del questionario PDF "Test completo (con risposta)" — 4ES 606
Banco quesiti per accertamento idoneità tecnica (DM 10 marzo 1998,
Circolare 5301/6104 del 12/12/98).

Struttura del testo per quesito a risposta multipla:
    N / testo domanda / A) ... / B) ... / C) ... / A / B / C / <lettera esatta> / <capitolo>
Struttura per quesito Vero/Falso:
    N testo affermazione / V / F / <V|F> / <capitolo>

Output: data/pdf_bank.json + data/pdf_bank.csv
Estrae anche le immagini (pittogrammi) associandole ai quesiti per posizione
verticale nella pagina -> web/img/pdf/
"""

import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import fitz  # PyMuPDF

PDF = Path(r"C:\Users\david\Downloads\4LG 632 Formazione Antincendio\Test completo(con risposta).pdf")
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
IMG_OUT = ROOT / "web" / "img" / "pdf"

CHAPTERS = {
    "1": "L'incendio e la prevenzione",
    "2": "Protezione antincendio e procedure da adottare in caso di incendio",
    "3": "Procedure da adottare in caso di incendio",
    "4": "Esercitazioni pratiche / attrezzature",
}


def clean(s):
    return re.sub(r"\s+", " ", s).strip()


# quesito a risposta multipla: numero su riga propria, corpo con opzioni A) B) C),
# poi la colonna caselle "A / B / C", la lettera esatta e il capitolo
MC_RE = re.compile(
    r"^(?P<num>\d+)[ \t]*\n"
    r"(?P<body>.+?)"
    r"\nA[ \t]*\nB[ \t]*\nC[ \t]*\n"
    r"(?P<answer>[ABC])[ \t]*\n"
    r"(?P<chapter>\d+)[ \t]*$",
    re.M | re.S)

# I Vero/Falso sono una sezione separata che RIPARTE da 1 dopo i 60 quesiti RM.
# Formato misto (numero su riga propria o "N testo") e refusi nelle colonne
# ("V V" al posto di "V F"): si usa uno scanner sequenziale sui numeri
# crescenti anziché una regex unica.


def parse_mc(m):
    parts = re.split(r"\n\s*([ABC])\)\s*", m.group("body"))
    # parts = [domanda, 'A', testoA, 'B', testoB, 'C', testoC]
    if len(parts) < 7:
        return None
    options = {parts[i]: clean(parts[i + 1]) for i in range(1, len(parts) - 1, 2)}
    if set(options) != {"A", "B", "C"}:
        return None
    return {
        "number": int(m.group("num")),
        "type": "multiple_choice",
        "question_text": clean(parts[0]),
        "options": options,
        "correct_answer": m.group("answer"),
        "chapter": int(m.group("chapter")),
    }


def parse_vf_block(number, block):
    """Analizza un blocco V/F dal fondo: capitolo, risposta, colonne V/F, corpo."""
    lines = [l.rstrip() for l in block.strip().split("\n") if l.strip()]
    if not lines:
        return None
    # rimuove il numero iniziale (riga propria o attaccato al testo)
    if lines[0].strip() == str(number):
        lines = lines[1:]
    elif lines[0].startswith(f"{number} "):
        lines[0] = lines[0][len(str(number)) + 1:]
    # dal fondo: capitolo (cifra), poi risposta ([VF]), poi fino a 2 righe-colonna [VF]
    if not lines or not re.fullmatch(r"[1-9]", lines[-1].strip()):
        return None
    chapter = int(lines.pop().strip())
    single = lambda l: re.fullmatch(r"[VF]", l.strip())
    letters = []
    while lines and single(lines[-1]) and len(letters) < 3:
        letters.append(lines.pop().strip())
    if not letters:
        return None
    answer = letters[0]  # l'ultima lettera prima del capitolo è la risposta
    body = clean(" ".join(lines))
    if not body:
        return None
    return {
        "number": number,
        "type": "true_false",
        "question_text": body,
        "options": {"V": "Vero", "F": "Falso"},
        "correct_answer": answer,
        "chapter": chapter,
    }


def scan_vf(vf_text):
    """Trova gli inizi dei quesiti V/F per numero crescente e ne analizza i blocchi."""
    starts = []  # (numero, offset)
    pos = 0
    misses = 0
    n = 1
    while misses < 10:
        m = re.search(rf"^{n}(?=[ \t]|\n)", vf_text[pos:], re.M)
        if m:
            starts.append((n, pos + m.start()))
            pos += m.end()
            misses = 0
        else:
            misses += 1
        n += 1
    questions = []
    for i, (num, off) in enumerate(starts):
        end = starts[i + 1][1] if i + 1 < len(starts) else len(vf_text)
        q = parse_vf_block(num, vf_text[off:end])
        if q:
            q["_offset"] = off
            questions.append(q)
        else:
            print(f"  VF {num}: blocco non interpretabile")
    return questions


def main():
    doc = fitz.open(PDF)
    questions = []
    q_positions = {}  # number -> (page_index, y_top)
    page_offsets = []  # offset carattere di inizio pagina nel testo completo
    full_text = ""

    for pno, page in enumerate(doc):
        # blocchi con coordinate per mappare le immagini ai quesiti
        for x0, y0, x1, y1, btext, *_ in page.get_text("blocks"):
            bm = re.match(r"^\s*(\d+)[ \t]*\n\S|^\s*(\d+)[ \t]+\S", btext)
            if bm:
                n = int(bm.group(1) or bm.group(2))
                if 1 <= n <= 600 and n not in q_positions:
                    q_positions[n] = (pno, y0)
        page_offsets.append(len(full_text))
        # rimuove header/footer che spezzerebbero i pattern
        ptext = re.sub(r"^(Pagina \d+|Quesito|Risposta esatta|Capitolo)[ \t]*$",
                       "", page.get_text(), flags=re.M)
        full_text += ptext + "\n"

    def page_of(pos):
        return sum(1 for off in page_offsets if off <= pos)

    # quesiti a risposta multipla (sezione 1, numerati 1-60)
    last_mc_end = 0
    seen = set()
    for m in MC_RE.finditer(full_text):
        q = parse_mc(m)
        if not q or ("multiple_choice", q["number"]) in seen:
            continue
        seen.add(("multiple_choice", q["number"]))
        q["page"] = page_of(m.start())
        questions.append(q)
        last_mc_end = max(last_mc_end, m.end())

    # sezione Vero/Falso: inizia dopo l'ultimo quesito RM, numerazione da 1
    for q in scan_vf(full_text[last_mc_end:]):
        q["page"] = page_of(last_mc_end + q.pop("_offset"))
        questions.append(q)

    mc = [q for q in questions if q["type"] == "multiple_choice"]
    vf = [q for q in questions if q["type"] == "true_false"]
    print(f"Risposta multipla: {len(mc)} (numeri {min(q['number'] for q in mc)}-{max(q['number'] for q in mc)})" if mc else "MC: 0")
    print(f"Vero/Falso: {len(vf)} (numeri {min(q['number'] for q in vf)}-{max(q['number'] for q in vf)})" if vf else "VF: 0")

    # gap check
    if mc:
        nums = {q["number"] for q in mc}
        gaps_mc = [n for n in range(min(nums), max(nums) + 1) if n not in nums]
        print(f"Gap MC: {gaps_mc}")
    if vf:
        nums = {q["number"] for q in vf}
        gaps_vf = [n for n in range(min(nums), max(nums) + 1) if n not in nums]
        print(f"Gap VF: {gaps_vf}")

    # --- estrazione immagini/pittogrammi, associati al quesito più vicino sopra ---
    IMG_OUT.mkdir(parents=True, exist_ok=True)
    img_count = 0
    for pno, page in enumerate(doc):
        for info in page.get_image_info(xrefs=True):
            xref = info["xref"]
            if not xref:
                continue
            w, h = info["width"], info["height"]
            if w < 40 or h < 40:  # scarta loghi/decorazioni minuscole
                continue
            y_img = info["bbox"][1]
            # quesito nella stessa pagina con y più vicina sopra/attorno all'immagine
            cands = [(n, py) for n, (pp, py) in q_positions.items()
                     if pp == pno and py <= y_img + 15]
            label = f"q{max(cands, key=lambda t: t[1])[0]}" if cands else "orfana"
            pix = fitz.Pixmap(doc, xref)
            if pix.n - pix.alpha > 3:
                pix = fitz.Pixmap(fitz.csRGB, pix)
            name = f"p{pno+1:02d}_{label}_x{xref}.png"
            pix.save(IMG_OUT / name)
            img_count += 1
    print(f"Immagini estratte: {img_count} -> {IMG_OUT}")

    DATA.mkdir(parents=True, exist_ok=True)
    payload = {
        "metadata": {
            "source": str(PDF.name),
            "code": "4ES 606",
            "decree_reference": "DM 10 marzo 1998 / Circolare 5301-6104 del 12/12/1998",
            "parsed_at": datetime.now(timezone.utc).isoformat(),
            "total_questions": len(questions),
            "multiple_choice": len(mc),
            "true_false": len(vf),
            "chapters": CHAPTERS,
        },
        "questions": sorted(questions, key=lambda q: (q["type"], q["number"])),
    }
    (DATA / "pdf_bank.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    with open(DATA / "pdf_bank.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["number", "type", "question_text", "option_a", "option_b",
                    "option_c", "correct_answer", "chapter", "page"])
        for q in payload["questions"]:
            o = q["options"]
            w.writerow([q["number"], q["type"], q["question_text"],
                        o.get("A", o.get("V", "")), o.get("B", o.get("F", "")),
                        o.get("C", ""), q["correct_answer"], q["chapter"], q["page"]])
    print(f"Salvati pdf_bank.json e pdf_bank.csv in {DATA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
