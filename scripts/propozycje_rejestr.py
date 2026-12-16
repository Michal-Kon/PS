#!/usr/bin/env python3
"""Rejestr odrzuconych propozycji nowych punktów: dodaje lub cofa odrzucenie.

Uruchamiany przez .github/workflows/propozycje-rejestr.yml, gdy właściciel repozytorium
utworzy zgłoszenie (issue) „Propozycje: …” przyciskiem w zakładce Zasięgi lub w raporcie gminy.
Treść zgłoszenia zawiera blok ```json z danymi:
  {"akcja": "odrzuc", "uwaga": "…", "pozycje": [{"id": "…", "g": "2405011", "fs": "…", "kat": "…",
                                                "ulica": "…", "lat": 50.1, "lon": 18.6}]}
  {"akcja": "cofnij", "nr": [3, 5]}

Zapisuje data/propozycje_odrzucone.json. Gminy do przeliczenia propozycji wypisuje do
pliku z argumentu --gminy (TERYT oddzielone spacjami), a treść komentarza do zgłoszenia
do pliku z argumentu --out (Markdown).

Użycie lokalne:  ISSUE_BODY="$(cat tresc.md)" ISSUE_NUMBER=12 python scripts/propozycje_rejestr.py
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

PLIK = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "propozycje_odrzucone.json")
POLA = ("id", "g", "fs", "kat", "ulica", "lat", "lon")


def fail(out, msg):
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"❌ Nie udało się zapisać zmiany w rejestrze propozycji: {msg}\n")
    sys.exit(msg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="wynik.md")
    ap.add_argument("--gminy", default="gminy.txt")
    args = ap.parse_args()
    body = os.environ.get("ISSUE_BODY", "")
    nr_zgl = int(os.environ.get("ISSUE_NUMBER") or 0)
    m = re.search(r"```json\s*(\{.*?\})\s*```", body, re.S)
    if not m:
        fail(args.out, "w treści zgłoszenia brakuje bloku z danymi (```json … ```).")
    try:
        req = json.loads(m.group(1))
    except ValueError as e:
        fail(args.out, f"błędny format danych ({e}).")

    rej = json.load(open(PLIK, encoding="utf-8")) if os.path.exists(PLIK) else []
    today = dt.date.today().isoformat()
    lines, gminy = [], set()
    if req.get("akcja") == "odrzuc":
        uwaga = (req.get("uwaga") or "").strip()
        if not uwaga:
            fail(args.out, "uzasadnienie jest wymagane.")
        poz = [p for p in (req.get("pozycje") or []) if isinstance(p, dict) and p.get("id") and re.fullmatch(r"\d{7}", str(p.get("g", "")))]
        if not poz:
            fail(args.out, "brak propozycji do odrzucenia.")
        juz = {e["id"] for e in rej}
        nr = max([e["nr"] for e in rej] + [0])
        for p in poz:
            if p["id"] in juz:
                lines.append(f"- pominięto (już odrzucona): {p.get('fs') or p['id']}, {p.get('ulica') or 'bez ulicy'}")
                continue
            nr += 1
            rej.append({"nr": nr, **{k: p.get(k) for k in POLA}, "uwaga": uwaga[:300], "data": today, "zgloszenie": nr_zgl})
            juz.add(p["id"]); gminy.add(p["g"])
            lines.append(f"- nr {nr}: {p.get('fs') or p['id']}, {p.get('ulica') or 'bez ulicy'} (gmina {p['g']})")
        head = "✅ Odrzucone propozycje zapisane w rejestrze." if gminy else "ℹ️ Te propozycje były już odrzucone."
    elif req.get("akcja") == "cofnij":
        nry = {int(n) for n in req.get("nr") or []}
        if not nry:
            fail(args.out, "brak numerów do cofnięcia.")
        cof = [e for e in rej if e["nr"] in nry]
        if not cof:
            fail(args.out, f"w rejestrze nie ma pozycji nr {', '.join(map(str, sorted(nry)))}.")
        rej = [e for e in rej if e["nr"] not in nry]
        for e in cof:
            gminy.add(e["g"])
            lines.append(f"- nr {e['nr']}: {e.get('fs') or e['id']}, {e.get('ulica') or 'bez ulicy'} (gmina {e['g']})")
        head = "✅ Cofnięto odrzucenie. Budynki wracają do kandydatów."
    else:
        fail(args.out, "nieznana akcja (dozwolone: odrzuc, cofnij).")

    with open(PLIK, "w", encoding="utf-8") as fh:
        json.dump(rej, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    with open(args.gminy, "w") as fh:
        fh.write(" ".join(sorted(gminy)))
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(head + "\n\n" + "\n".join(lines) + "\n\n"
                 + ("Propozycje tych gmin przeliczą się teraz od nowa. Po kilkunastu minutach odśwież stronę."
                    if gminy else "Nic się nie zmieniło.") + "\n")


if __name__ == "__main__":
    main()
