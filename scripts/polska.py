#!/usr/bin/env python3
"""Zestawienie punktów schronienia dla całej Polski (zakładka „Porównanie”).

Z pełnego pliku CSV KG PSP liczy punkty w każdym województwie, powiecie
i gminie i zapisuje:
  data/pl/stan.json      – bieżący stan (województwa i powiaty wg dostępności, gminy),
  data/pl/historia.json  – jeden wpis na każdy odczyt (województwa wg dostępności,
                           powiaty – liczba punktów), wczytywany przez stronę,
  data/pl/historia_gminy.json – archiwum: liczba punktów w każdej gminie w każdym odczycie.

Przypisanie do JST (poza woj. śląskim) jest robione po nazwach z pliku:
województwo → powiat (pole „Powiat”) → gmina (pole „Gmina”, rejestr TERYT
w data/pl/teryt.json). Gdy gmina to „Nieznana”, a powiat jest miastem
(jedna gmina), punkt trafia do tego miasta. Dla woj. śląskiego liczby
powiatów i gmin są brane z data/stats.json (przypisanie ze współrzędnych).

Tylko biblioteka standardowa Pythona.

Użycie samodzielne (odtworzenie historii z archiwalnych plików):
  python scripts/polska.py --date 2026-09-07 --csv "plik.csv"
"""
import argparse
import csv
import io
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PL = os.path.join(ROOT, "data", "pl")
ACCESS = {"Na żądanie": 0, "Całodobowa": 1, "Określone godziny": 2}
SLASK = "24"


def _load(name, default=None):
    path = os.path.join(PL, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def _save(name, obj):
    os.makedirs(PL, exist_ok=True)
    with open(os.path.join(PL, name), "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")


def _norm(s):
    return " ".join((s or "").replace("–", "-").lower().split())


class Teryt:
    def __init__(self):
        t = _load("teryt.json")
        self.woj = {v[0]: k for k, v in t["woj"].items()}
        self.pow = {}
        for k, n in t["pow"].items():
            self.pow[(k[:2], _norm(n))] = k
        self.gm_all = set(t["gm"])
        self.gm_by_name = {}
        self.gm_in_pow = {}
        for k, n in t["gm"].items():
            self.gm_by_name.setdefault((k[:4], _norm(n)), []).append(k)
            self.gm_in_pow.setdefault(k[:4], []).append(k)

    def locate(self, row):
        """-> (kod woj, kod powiatu lub None, kod gminy lub None)"""
        w = self.woj.get(_norm(row.get("Wojewodztwo")))
        if not w:
            return None, None, None
        pn = _norm(row.get("Powiat"))
        if pn.startswith("pow. "):
            pn = pn[5:]
        p = self.pow.get((w, pn)) or self.pow.get((w, "m. st. " + pn))
        if not p:
            return w, None, None
        gn = _norm(row.get("Gmina"))
        ks = self.gm_by_name.get((p, gn))
        if ks:
            if len(ks) == 1:
                return w, p, ks[0]
            # gmina miejska i wiejska o tej samej nazwie: adres w mieście → miejska
            adr = row.get("Adres") or ""
            loc = _norm(adr.split(",")[-1]) if "," in adr else ""
            pick = [k for k in ks if k.endswith("1")] if loc == gn else [k for k in ks if not k.endswith("1")]
            return w, p, (pick or ks)[0]
        inside = self.gm_in_pow.get(p, [])
        if len(inside) == 1:  # miasto na prawach powiatu
            return w, p, inside[0]
        return w, p, None


def aktualizuj(rows, date, slask_units=None):
    """rows – wiersze CSV (cała Polska), date – RRRR-MM-DD,
    slask_units – słownik units ze stats.json (przypisanie ze współrzędnych)."""
    ter = Teryt()
    woj, pw, gm = {}, {}, {}
    brak_pow = brak_gm = poza = 0
    for r in rows:
        a = ACCESS.get((r.get("Dostepnosc") or "").strip(), 0)
        w, p, g = ter.locate(r)
        if not w:
            poza += 1
            continue
        woj.setdefault(w, [0, 0, 0])[a] += 1
        if w == SLASK and slask_units:
            continue
        if not p:
            brak_pow += 1
            continue
        pw.setdefault(p, [0, 0, 0])[a] += 1
        if g:
            gm[g] = gm.get(g, 0) + 1
        else:
            brak_gm += 1
    if slask_units:
        # gmina, która zmieniła rodzaj, ma w granicach PRG jeszcze stary kod – dopasuj po 6 cyfrach
        by6 = {k[:6]: k for k in ter.gm_all}
        for k, u in slask_units.items():
            if len(k) == 4 and u["n"]:
                pw[k] = list(u["acc"])
            elif len(k) == 7 and u["n"]:
                kk = k if k in ter.gm_all else by6.get(k[:6], k)
                gm[kk] = gm.get(kk, 0) + u["n"]
    total = sum(sum(v) for v in woj.values())
    if total < 1000:
        sys.exit(f"Zestawienie ogólnopolskie: podejrzanie mało punktów ({total}) – przerywam.")
    srt = lambda d: {k: d[k] for k in sorted(d)}
    stan = {"date": date, "n": len(rows), "woj": srt(woj), "pow": srt(pw), "gm": srt(gm),
            "bez_powiatu": brak_pow, "bez_gminy": brak_gm, "bez_wojewodztwa": poza}
    _save("stan.json", stan)
    hist = [h for h in _load("historia.json", []) if h["date"] != date]
    hist.append({"date": date, "woj": srt(woj), "pow": {k: sum(v) for k, v in srt(pw).items()}})
    hist.sort(key=lambda h: h["date"])
    _save("historia.json", hist)
    arch = [h for h in _load("historia_gminy.json", []) if h["date"] != date]
    arch.append({"date": date, "gm": srt(gm)})
    arch.sort(key=lambda h: h["date"])
    _save("historia_gminy.json", arch)
    print(f"Cała Polska {date}: {total} punktów; bez powiatu {brak_pow}, bez gminy {brak_gm}, "
          f"bez województwa {poza}.")
    return stan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--slask", default=None,
                    help="stats.json z woj. śląskiego dla tej samej daty (opcjonalnie)")
    a = ap.parse_args()
    with open(a.csv, encoding="utf-8-sig") as fh:
        rows = list(csv.DictReader(io.StringIO(fh.read())))
    su = None
    if a.slask:
        with open(a.slask, encoding="utf-8") as fh:
            su = json.load(fh)["units"]
    aktualizuj(rows, a.date, su)


if __name__ == "__main__":
    main()
