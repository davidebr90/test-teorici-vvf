# -*- coding: utf-8 -*-
"""
Genera web/data/banks.js unificando i due banchi quesiti:
  - data/questions.json  (nuovo banco DM 2/9/2021, FOR2 + FOR3, dal sito)
  - data/pdf_bank.json   (vecchio banco DM 10/3/1998, RM + V/F, dal PDF 4ES 606)

Output come file JS (window.QUIZ_DATA) così l'app funziona anche da file://
senza problemi di CORS.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
OUT = ROOT / "web" / "data"

CHAPTERS = {
    1: "L'incendio e la prevenzione incendi",
    2: "La protezione antincendio",
    3: "Procedure da adottare in caso di incendio",
    4: "Estintori ed attrezzature antincendio",
}

BANKS_META = [
    {
        "id": "for2",
        "badge": "FOR2",
        "title": "FOR2 — Livello 2",
        "subtitle": "ex rischio medio · 294 quesiti",
        "law": "DM 2 settembre 2021",
        "current": True,
        "desc": ("Per addetti di attività di <b>livello 2</b> (ex rischio medio): "
                 "la maggior parte delle aziende — uffici, magazzini, attività "
                 "artigianali e commerciali senza i fattori di rischio dell'allegato IV. "
                 "Corso FOR2 di 8 ore. Scegli questo banco se il tuo attestato o il "
                 "corso che frequenti è di tipo 2-FOR/2-PRA."),
    },
    {
        "id": "for3",
        "badge": "FOR3",
        "title": "FOR3 — Livello 3",
        "subtitle": "ex rischio elevato · 345 quesiti",
        "law": "DM 2 settembre 2021",
        "current": True,
        "desc": ("Per addetti di attività di <b>livello 3</b> (ex rischio elevato), "
                 "elencate nell'allegato IV del DM 2/9/2021: ospedali e RSA, alberghi "
                 "oltre 200 posti letto, grandi stazioni e aerostazioni, industrie a "
                 "rischio di incidente rilevante, edifici oltre 54 m… Corso FOR3 di "
                 "16 ore. È il livello che richiede l'<b>esame di idoneità tecnica "
                 "presso i Vigili del Fuoco</b> (art. 5 DM 2/9/2021)."),
    },
    {
        "id": "storico_rm",
        "badge": "STORICO",
        "title": "Archivio storico — Risposta multipla",
        "subtitle": "DM 10/3/1998 · 60 quesiti",
        "law": "DM 10 marzo 1998 (abrogato)",
        "current": False,
        "desc": ("Il questionario del <b>vecchio corso</b> (DM 10 marzo 1998, "
                 "sostituito dal DM 2/9/2021 dal 4 ottobre 2022). I concetti di base "
                 "restano validi: usalo come ripasso in più, ma per l'esame fai "
                 "riferimento ai banchi FOR2/FOR3."),
        "warning": ("Alcuni quesiti citano norme superate (es. D.Lgs. 493/96, oggi "
                    "Titolo V del D.Lgs. 81/08). Riferimenti normativi non aggiornati."),
    },
    {
        "id": "storico_vf",
        "badge": "VERO/FALSO",
        "title": "Archivio storico — Vero o Falso",
        "subtitle": "DM 10/3/1998 · 550 quesiti",
        "law": "DM 10 marzo 1998 (abrogato)",
        "current": False,
        "desc": ("550 affermazioni Vero/Falso del vecchio questionario, divise per "
                 "capitolo. Perfette per il <b>ripasso veloce</b> dei concetti: "
                 "incendio e prevenzione, protezione, procedure, estintori."),
        "warning": ("Banco del corso abrogato: ottimo per allenare i concetti, "
                    "non per i riferimenti normativi."),
    },
]


def load_new_bank(level):
    src = json.loads((DATA / "questions.json").read_text(encoding="utf-8"))
    out = []
    for q in src["questions"]:
        if q["level"] != level:
            continue
        out.append({
            "id": q["id"],
            "n": q["question_number"],
            "text": q["question_text"],
            "opts": q["options"],
            "ans": q["correct_answer"],
            **({"img": "img/site/" + q["image"]} if q.get("image") else {}),
        })
    return out


def load_pdf_bank(qtype):
    src = json.loads((DATA / "pdf_bank.json").read_text(encoding="utf-8"))
    out = []
    for q in src["questions"]:
        if q["type"] != qtype:
            continue
        out.append({
            "id": f"OLD_{'RM' if qtype == 'multiple_choice' else 'VF'}_{q['number']}",
            "n": q["number"],
            "text": q["question_text"],
            "opts": q["options"],
            "ans": q["correct_answer"],
            "cap": CHAPTERS.get(q["chapter"], ""),
        })
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    banks = []
    loaders = {
        "for2": lambda: load_new_bank("FOR2"),
        "for3": lambda: load_new_bank("FOR3"),
        "storico_rm": lambda: load_pdf_bank("multiple_choice"),
        "storico_vf": lambda: load_pdf_bank("true_false"),
    }
    for meta in BANKS_META:
        bank = dict(meta)
        bank["questions"] = loaders[meta["id"]]()
        bank["count"] = len(bank["questions"])
        banks.append(bank)
        print(f"{meta['id']}: {bank['count']} quesiti")

    payload = json.dumps({"banks": banks}, ensure_ascii=False, separators=(",", ":"))
    (OUT / "banks.js").write_text("window.QUIZ_DATA=" + payload + ";",
                                  encoding="utf-8")
    size = (OUT / "banks.js").stat().st_size
    print(f"web/data/banks.js scritto ({size/1024:.0f} KB)")


if __name__ == "__main__":
    main()
