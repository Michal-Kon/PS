#!/usr/bin/env python3
"""Pobiera ludność wszystkich gmin z Banku Danych Lokalnych GUS i zapisuje
data/pl/ludnosc.json (gminy i powiaty). Uruchamiane z GitHub Actions
(.github/workflows/ludnosc.yml) raz w roku lub ręcznie.

Źródło: API BDL, zmienna 72305 „Ludność – ogółem” (stan na 31 XII),
poziom 6 (gminy, także części miejskie i wiejskie gmin miejsko-wiejskich).

Tylko biblioteka standardowa Pythona.
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "pl", "ludnosc.json")
TERYT = os.path.join(ROOT, "data", "pl", "teryt.json")
API = "https://bdl.stat.gov.pl/api/v1/data/by-variable/72305"
VAR = "72305"


def get(url):
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                       "User-Agent": "ps-app-ludnosc"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code == 429 or e.code >= 500:
                time.sleep(5 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Nie udało się pobrać {url}")


def teryt_of(bdl_id):
    """Identyfikator jednostki BDL (12 znaków) -> 7-znakowy kod TERYT gminy.
    Budowa: [2 makroregion][2 województwo][1 region][2 podregion][2 powiat][2 gmina][1 rodzaj]."""
    if len(bdl_id) != 12:
        return None
    return bdl_id[2:4] + bdl_id[7:9] + bdl_id[9:11] + bdl_id[11]


def fetch_year(year):
    out, page = {}, 0
    while True:
        url = f"{API}?unit-level=6&year={year}&page-size=100&page={page}&format=json&lang=pl"
        d = get(url)
        if not d or not d.get("results"):
            break
        for r in d["results"]:
            vals = [v for v in r.get("values", []) if str(v.get("year")) == str(year) and v.get("val") is not None]
            k = teryt_of(r.get("id", ""))
            if k and vals:
                out[k] = int(round(float(vals[0]["val"])))
        page += 1
        if not (d.get("links") or {}).get("next"):
            break
        time.sleep(0.6)  # limit zapytań bez klucza API
    return out


def main():
    with open(TERYT, encoding="utf-8") as fh:
        ter = json.load(fh)
    gm_ref = set(ter["gm"])
    this = dt.date.today().year
    for year in range(this - 1, this - 5, -1):
        print(f"Pobieranie ludności gmin za {year}…")
        data = fetch_year(year)
        # gmina, która zmieniła rodzaj (np. wiejska → miejsko-wiejska po nadaniu praw miejskich),
        # ma w BDL jeszcze stary kod – dopasuj po pierwszych 6 cyfrach
        by6 = {k[:6]: k for k in gm_ref}
        base = {k: v for k, v in data.items() if k in gm_ref}
        for k, v in data.items():
            if k[-1] in "123" and k not in gm_ref and by6.get(k[:6]) and by6[k[:6]] not in base:
                base[by6[k[:6]]] = v
        print(f"  jednostek: {len(data)}, zgodnych z TERYT: {len(base)} z {len(gm_ref)}")
        if len(base) >= 0.95 * len(gm_ref):
            break
    else:
        sys.exit("Nie znaleziono kompletnych danych o ludności gmin w BDL GUS.")
    # Warszawa i miasta z delegaturami: gdy brak całego miasta, zsumuj dzielnice / delegatury
    for m in gm_ref - set(base):
        parts = [v for k, v in data.items() if k[:4] == m[:4] and k[-1] in "89"]
        if parts:
            base[m] = sum(parts)
    total = sum(base.values())
    if not 35_000_000 < total < 40_000_000:
        sys.exit(f"Podejrzana suma ludności: {total} – nie zapisuję.")
    pw = {}
    for k, v in base.items():
        pw[k[:4]] = pw.get(k[:4], 0) + v
    czesci = {k: v for k, v in data.items() if k[-1] in "45"}
    res = {"zrodlo": f"GUS, Bank Danych Lokalnych, zmienna {VAR} (ludność ogółem), stan na 31.12.{year}",
           "rok": year,
           "pow": {k: pw[k] for k in sorted(pw)},
           "gm": {k: base[k] for k in sorted(base)},
           "czesci": {k: czesci[k] for k in sorted(czesci)}}
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    print(f"Zapisano: {len(base)} gmin, {len(pw)} powiatów, ludność Polski {total:,} (rok {year}).")
    missing = sorted(gm_ref - set(base))
    if missing:
        print(f"Brak danych dla {len(missing)} gmin: {missing[:20]}")


if __name__ == "__main__":
    main()
