#!/usr/bin/env python3
"""Dodaje lub cofa pozycje „zweryfikowane jako prawidłowe” w raporcie błędów.

Uruchamiany przez .github/workflows/weryfikacja.yml, gdy właściciel repozytorium
utworzy zgłoszenie (issue) „Weryfikacja: …” przyciskiem w zakładce Raporty.
Treść zgłoszenia zawiera blok ```json z danymi:
  {"akcja": "dodaj", "uwaga": "…", "pozycje": [{"t": …, "k": …, "ids": […], "g": …}]}
  {"akcja": "cofnij", "nr": [3, 5]}

Zapisuje data/zweryfikowane.json i od razu przelicza data/bledy.json
(bez pobierania danych źródłowych). Wynik w pliku z argumentu --out (Markdown,
treść komentarza do zgłoszenia).

Użycie lokalne:  ISSUE_BODY="$(cat tresc.md)" ISSUE_NUMBER=12 python scripts/weryfikacja.py
"""
import argparse
import datetime as dt
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import update_data as U  # noqa: E402

NAMES = {"wspolrzedne": "te same współrzędne", "adres_dup": "powtórzony adres",
         "przesuniecie": "przesunięcie ponad 500 m", "gmina_bez": "gmina bez punktów",
         "poza": "współrzędne poza województwem", "adres_brak": "brak adresu lub numeru",
         "adres_niepelny": "adres w mieście bez ulicy", "gmina_csv": "niezgodna gmina"}


def fail(out, msg):
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"❌ Nie udało się zapisać weryfikacji: {msg}\n")
    sys.exit(msg)


def move_point(p, kod):
    """Przepisuje punkt do innej gminy we wszystkich liczbach bieżącego odczytu."""
    old, acc = p[3], p[2]
    p[3] = kod
    stats, hist = U.load("stats.json"), U.load("history.json")
    stan, ph, pg = (U.load(f"pl/{n}.json") for n in ("stan", "historia", "historia_gminy"))
    date = stats["date"]
    last = lambda lst: next((h for h in lst if h["date"] == date), {})

    def add(d, k, v):           # liczba albo lista wg dostępności; zero = brak klucza
        if d is None:
            return
        if isinstance(v, list):
            n = [a + b for a, b in zip(d.get(k, [0, 0, 0]), v)]
            d[k] = n
            if not sum(n):
                del d[k]
        else:
            d[k] = d.get(k, 0) + v
            if not d[k]:
                del d[k]

    for k, s in ((old, -1), (kod, 1)):
        one = [s if i == acc else 0 for i in range(3)]
        for uk in (k, k[:4]):
            u = stats["units"][uk]
            u["n"] += s
            u["acc"][acc] += s
            u["per10k"] = round(u["n"] / u["pop"] * 1e4, 2) if u["pop"] else None
        add(last(hist).get("gminy"), k, one)
        add(last(ph).get("pow"), k[:4], s)
        # w danych dla Polski gmina może mieć nowszy kod rodzaju – dopasuj po 6 cyfrach
        for d in (stan["gm"] if stan["date"] == date else None, last(pg).get("gm")):
            if d is not None:
                add(d, next((x for x in d if x[:6] == k[:6]), k), s)
        if stan["date"] == date:
            add(stan["pow"], k[:4], one)
    for n, o in (("stats", stats), ("history", hist), ("pl/stan", stan), ("pl/historia", ph), ("pl/historia_gminy", pg)):
        U.save(n + ".json", o)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="wynik.md")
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

    entries = U.load("zweryfikowane.json", [])
    b = U.load("bledy.json")
    # wszystkie problemy bieżącego odczytu, bez śladów wcześniejszych weryfikacji
    allx = []
    for x in b["items"] + b.get("zw", []):
        x = dict(x)
        x.pop("zw", None)
        x["d"] = re.sub(r" \(zweryfikowano .*?się zmieniły\)$", "", x["d"])
        allx.append(x)
    errors = {(x["t"], U.ver_key(x)): x for x in allx if x["t"] in U.POINT_ERRORS}
    today = dt.date.today().isoformat()
    lines = []
    if req.get("akcja") == "dodaj":
        uwaga = (req.get("uwaga") or "").strip()
        if not uwaga:
            fail(args.out, "uwaga jest wymagana.")
        poz = req.get("pozycje") or []
        if not poz:
            fail(args.out, "brak pozycji do oznaczenia.")
        nr = max([e["nr"] for e in entries] + [0])
        have = {(e["t"], e["k"]): e for e in entries}
        for p in poz:
            if p.get("t") not in U.VERIFIABLE or not p.get("k"):
                fail(args.out, f"tego rodzaju problemu nie można oznaczyć jako prawidłowy: {p.get('t')}.")
            err = errors.get((p["t"], p["k"]))
            if p["t"] in U.POINT_ERRORS and err is None:
                fail(args.out, f"tego błędu nie ma już w raporcie: {NAMES[p['t']]} – {p.get('opis') or p['k']}. "
                               "Odśwież stronę i zaznacz pozycje jeszcze raz.")
            old = have.get((p["t"], p["k"]))
            if old:
                entries.remove(old)   # ponowna weryfikacja zmienionej grupy zastępuje stary wpis
            nr += 1
            entries.append({"nr": nr, "t": p["t"], "k": p["k"], "ids": p.get("ids") or [],
                            "g": err.get("gw", err["g"]) if err else p.get("g"), "data": today, "uwaga": uwaga[:500], "zgl": nr_zgl})
            if err:
                entries[-1]["stan"] = U.point_state(err)
            lines.append(f"- nr {nr}: {NAMES[p['t']]} – {p.get('opis') or p['k']}")
        head = f"✅ Oznaczono jako prawidłowe ({len(poz)}). Uwaga: „{uwaga}”"
    elif req.get("akcja") == "cofnij":
        nrs = set(req.get("nr") or [])
        gone = [e for e in entries if e["nr"] in nrs]
        if not gone:
            fail(args.out, f"nie znaleziono wpisów o numerach {sorted(nrs)}.")
        entries = [e for e in entries if e["nr"] not in nrs]
        lines = [f"- nr {e['nr']}: {NAMES.get(e['t'], e['t'])} – {e['k']}" for e in gone]
        head = f"↩️ Cofnięto weryfikację ({len(gone)}). Te pozycje wrócą do raportu błędów."
    else:
        fail(args.out, "nieznana akcja (dozwolone: dodaj, cofnij).")
    entries.sort(key=lambda e: e["nr"])
    U.save("zweryfikowane.json", entries)

    # przeliczenie raportu błędów na bieżących danych
    pdata = U.load("points.json")
    pts = pdata["points"]
    items, verified = U.apply_verified(allx, entries, pts)
    # niezgodna gmina: zatwierdzony punkt liczy się do gminy ze źródła, pozostałe – do gminy ze współrzędnych
    gnames = {f["properties"]["kod"]: f["properties"]["nazwa"] for f in U.load("gminy.json")["features"]}
    by_id, moved = {p[5]: p for p in pts}, {}
    for x in items + verified:
        if x["t"] != "gmina_csv" or x["id"] not in by_id:
            continue
        gw = x.setdefault("gw", x["g"])
        kod = (U.source_gmina(x["d"], gnames) if "zw" in x else None) or gw
        if by_id[x["id"]][3] != kod:
            move_point(by_id[x["id"]], kod)
            moved[x["id"]] = kod
            lines.append(f"- {x['a']}: punkt liczy się teraz do gminy {gnames[kod]}")
    if moved:
        U.save("points.json", pdata)
        for x in items + verified:
            if x["id"] in moved:
                x["g"] = moved[x["id"]]
    b["items"], b["zw"] = items, verified
    n, g = U.count_issues(items)
    b["hist"][-1]["n"], b["hist"][-1]["g"] = n, g
    U.save("bledy.json", b)
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(head + "\n\n" + "\n".join(lines) +
                 f"\n\nPozycji zweryfikowanych w raporcie: {len(verified)}. Strona odświeży się za ok. 1–2 minuty.\n")
    print(head)


if __name__ == "__main__":
    main()
