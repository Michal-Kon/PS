#!/usr/bin/env python3
"""Cotygodniowa aktualizacja danych o punktach schronienia (woj. śląskie).

Co robi:
  1. pobiera CSV „Punkty schronienia” KG PSP (dane.gov.pl, cała Polska),
  2. wybiera rekordy z województwa śląskiego,
  3. przypisuje każdemu punktowi gminę (TERYT) na podstawie współrzędnych
     i granic z data/gminy.json,
  4. zapisuje data/points.json i data/stats.json,
  5. porównuje z poprzednim stanem i dopisuje tydzień do data/history.json
     oraz listę zmian do data/changes/<data>.json,
  6. zapisuje raport błędów i braków w danych do data/bledy.json.

Tylko biblioteka standardowa Pythona (3.9+), bez dodatkowych pakietów.

Użycie:
  python scripts/update_data.py                       # pobiera CSV z sieci
  python scripts/update_data.py --csv plik.csv        # lokalny plik (także .zip z archiwum)
  python scripts/update_data.py --archiwum KATALOG    # dodatkowo zapisz oryginalny CSV w .zip z datą
  python scripts/update_data.py --date 2026-12-07     # wymuszona data stanu
"""
import argparse
import csv
import datetime as dt
import io
import json
import math
import os
import sys
import urllib.request
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import polska  # noqa: E402  zestawienie dla całej Polski (zakładka „Porównanie”)

CSV_URL = "https://gdziesieukryc.pl/PS_XML/punkty_schronienia.csv"
WOJ = "śląskie"
ACCESS = {"Na żądanie": 0, "Całodobowa": 1, "Określone godziny": 2}
# punkt tuż za granicą gminy (błąd współrzędnych / uproszczone granice):
# przypisz do najbliższej gminy, jeśli jest bliżej niż ~300 m
NEAREST_MAX_DEG = 0.004
# zabezpieczenie przed uszkodzonym plikiem: nie nadpisuj danych, jeśli
# liczba punktów spadła o więcej niż połowę
MIN_RATIO = 0.5

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")


def load(name, default=None):
    path = os.path.join(DATA, name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def save(name, obj):
    path = os.path.join(DATA, name)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")


# ---------- geometria (bez zależności) ----------

def polygons(geom):
    if geom["type"] == "Polygon":
        return [geom["coordinates"]]
    return geom["coordinates"]


def ring_contains(ring, x, y):
    inside = False
    j = len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def seg_dist(px, py, ax, ay, bx, by):
    # odległość w stopniach, z poprawką na szerokość geograficzną
    k = math.cos(math.radians(py))
    px, ax, bx = px * k, ax * k, bx * k
    dx, dy = bx - ax, by - ay
    t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)


class Gminy:
    def __init__(self, fc):
        self.items = []
        for f in fc["features"]:
            polys = polygons(f["geometry"])
            xs = [c[0] for p in polys for c in p[0]]
            ys = [c[1] for p in polys for c in p[0]]
            self.items.append((f["properties"]["kod"], polys, (min(xs), min(ys), max(xs), max(ys))))

    def locate(self, lat, lon):
        for kod, polys, (x0, y0, x1, y1) in self.items:
            if not (x0 <= lon <= x1 and y0 <= lat <= y1):
                continue
            for poly in polys:
                if ring_contains(poly[0], lon, lat) and not any(ring_contains(h, lon, lat) for h in poly[1:]):
                    return kod
        best, bestd = None, NEAREST_MAX_DEG
        for kod, polys, (x0, y0, x1, y1) in self.items:
            if lon < x0 - bestd or lon > x1 + bestd or lat < y0 - bestd or lat > y1 + bestd:
                continue
            for poly in polys:
                for ring in poly:
                    for a, b in zip(ring, ring[1:]):
                        d = seg_dist(lon, lat, a[0], a[1], b[0], b[1])
                        if d < bestd:
                            best, bestd = kod, d
        return best


# ---------- raport błędów i braków ----------
# Każdy problem to słownik: t – rodzaj, id – identyfikator punktu (albo None dla
# problemów całej gminy), g – TERYT gminy, a – adres, ll – [szer., dług.],
# d – opis po polsku, ev – data zdarzenia (tylko dla zdarzeń: przesunięcie, usunięcie).
MOVE_MIN_M = 500        # przesunięcie punktu, od którego zgłaszamy problem
EVENT_DAYS = 90         # jak długo pokazujemy zdarzenia (przesunięcia, usunięcia)
EVENT_TYPES = {"przesuniecie", "usuniety"}
# 0 – błąd, 1 – do weryfikacji, 2 – brak
SEVERITY = {"poza": 0, "adres_brak": 0, "adres_niepelny": 0, "gmina_csv": 0,
            "wspolrzedne": 1, "adres_dup": 1, "przesuniecie": 1, "gmina_bez": 2}
# Punkt, który zniknął z kolejnego pliku dane.gov.pl, przyjmujemy za usunięty:
# nie jest problemem (nie liczy się do błędów ani braków) i nie wymaga potwierdzenia.
# Raport pokazuje go tylko informacyjnie, w osobnej liście „usuniete” w bledy.json.
INFO_TYPES = {"usuniety"}


def norm_name(s):
    s = (s or "").strip().lower()
    for pre in ("gmina miejsko-wiejska ", "gmina miejska ", "gmina wiejska ", "gmina ", "gm. ", "miasto ", "m. ", "m.st. "):
        if s.startswith(pre):
            s = s[len(pre):]
    return s.replace("–", "-").strip()


def meters(a, b):
    r = math.radians
    h = math.sin(r(b[0] - a[0]) / 2) ** 2 + math.cos(r(a[0])) * math.cos(r(b[0])) * math.sin(r(b[1] - a[1]) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def csv_gmina_desc(name, kod, gnames):
    """Opis niezgodności gminy; kod – gmina ustalona ze współrzędnych."""
    if norm_name(name) in ("", "nieznana"):
        return "w źródle gmina „Nieznana”"
    return f"w źródle gmina „{name}”, a współrzędne wskazują gminę {gnames.get(kod, kod)}"


def source_gmina(desc, gnames):
    """TERYT gminy podanej w źródle (z opisu niezgodności) albo None, gdy źródło jej nie zna
    lub leży poza województwem (nazwy gmin w woj. śląskim się nie powtarzają)."""
    import re
    m = re.match(r"w źródle gmina „(.*?)”, a współrzędne", desc)
    ks = [k for k, n in gnames.items() if m and norm_name(n) == norm_name(m.group(1))]
    return ks[0] if len(ks) == 1 else None


def detect_issues(pts, date, gnames, outside_list=(), csv_gmina=None, gkinds=None):
    import re
    out = []
    item = lambda t, p, d, **kw: dict(t=t, id=p[5], g=p[3], a=p[4], ll=[p[0], p[1]], d=d, **kw)
    for p in outside_list:
        out.append(dict(t="poza", id=p[5], g=p[3], a=p[4], ll=[p[0], p[1]] if p[0] is not None else None,
                        d="współrzędne poza województwem śląskim" if p[0] is not None else "brak lub błędne współrzędne"))
    for p in pts:
        a = p[4].strip()
        if not re.search(r"\d", a):
            out.append(item("adres_brak", p, "brak adresu" if not a else "adres bez numeru budynku"))
        elif re.match(r"^\d", a) and (gkinds or {}).get(p[3]) != "gmina wiejska" \
                and norm_name(a.rsplit(",", 1)[-1]) == norm_name(gnames.get(p[3])):
            # sam numer bez ulicy jest poprawny we wsiach; zgłaszamy tylko w miastach
            out.append(item("adres_niepelny", p, "adres w mieście bez nazwy ulicy"))
    if csv_gmina:
        for p in pts:
            if p[5] in csv_gmina:
                name, gw = csv_gmina[p[5]]      # gw – gmina ze współrzędnych (p[3] może być już ze źródła)
                out.append(item("gmina_csv", p, csv_gmina_desc(name, gw, gnames), gw=gw))
    groups = {}
    for p in pts:
        groups.setdefault((p[0], p[1]), []).append(p)
    for g in groups.values():
        if len(g) > 1:
            for p in g:
                oth = [q[4] for q in g if q is not p]
                out.append(item("wspolrzedne", p, f"{len(g)} punkty w tym samym miejscu; pozostałe: " + "; ".join(oth[:3]) + (f" i {len(oth) - 3} więcej" if len(oth) > 3 else "")))
    groups = {}
    for p in pts:
        if re.search(r"\d", p[4]):
            groups.setdefault(p[4].strip().lower(), []).append(p)
    for g in groups.values():
        if len(g) > 1:
            for p in g:
                out.append(item("adres_dup", p, f"ten sam adres ma {len(g)} punkty"))
    have = {p[3] for p in pts}
    for k, n in sorted(gnames.items()):
        if k not in have:
            out.append(dict(t="gmina_bez", id=None, g=k, a="", ll=None, d="brak punktów schronienia w gminie"))
    # zdarzenia z ostatnich EVENT_DAYS dni (z plików data/changes)
    d0 = (dt.date.fromisoformat(date) - dt.timedelta(days=EVENT_DAYS)).isoformat()
    cdir = os.path.join(DATA, "changes")
    files = sorted(f for f in os.listdir(cdir) if f.endswith(".json")) if os.path.isdir(cdir) else []
    cur = {p[5] for p in pts}
    for f in files:
        fd = f[:-5]
        if not (d0 < fd <= date):
            continue
        with open(os.path.join(cdir, f), encoding="utf-8") as fh:
            ch = json.load(fh)
        for c in ch["changed"]:
            if "położenie" in c["zmiana"]:
                m = meters(c["przed"], c["po"])
                if m >= MOVE_MIN_M:
                    p = c["po"]
                    out.append(item("przesuniecie", p, f"punkt przesunięty o {m / 1000:.1f} km".replace(".", ",") +
                                    (f" (wcześniej gmina {gnames.get(c['przed'][3], c['przed'][3])})" if c["przed"][3] != p[3] else ""), ev=fd))
        for p in ch["removed"]:
            if p[5] not in cur:
                out.append(item("usuniety", p, "punkt usunięty ze zbioru", ev=fd))
    out.sort(key=lambda x: (x["g"] or "", x["t"], x["a"]))
    return out


# ---------- pozycje zweryfikowane jako prawidłowe ----------
# data/zweryfikowane.json: lista wpisów {nr, t, k, ids, g, data, uwaga, zgl}
# (dla błędów pojedynczego punktu także „stan”: {a, ll, d} z chwili zatwierdzenia)
# dodawanych przez zgłoszenia (issues) „Weryfikacja: …” – patrz scripts/weryfikacja.py.
# błędy pojedynczego punktu, np. skrzyżowanie poza miejscowością, które nie ma adresu,
# albo punkt tuż przy granicy gmin (granice w aplikacji są uproszczone)
POINT_ERRORS = {"poza", "adres_brak", "adres_niepelny", "gmina_csv"}
VERIFIABLE = {"wspolrzedne", "adres_dup", "przesuniecie", "gmina_bez"} | POINT_ERRORS
SAME_PLACE_M = 50       # drobna korekta współrzędnych nie unieważnia zatwierdzonego błędu


def ver_key(x):
    """Klucz grupy, którą weryfikuje się w całości."""
    t = x["t"]
    if t == "wspolrzedne":
        return f"{x['ll'][0]},{x['ll'][1]}"
    if t == "adres_dup":
        return x["a"].strip().lower()
    if t == "przesuniecie":
        return f"{x['id']}|{x.get('ev')}"
    if t == "gmina_bez":
        return x["g"]
    if t in POINT_ERRORS:
        return x["id"] or None
    return None


def point_state(x):
    """Dane punktu, na podstawie których zatwierdzono błąd."""
    return {"a": x["a"].strip(), "ll": x["ll"], "d": x["d"]}


def same_point(state, x):
    """Czy punkt ma nadal ten sam adres, opis błędu i (z dokładnością do SAME_PLACE_M) położenie."""
    if state["a"] != x["a"].strip() or state["d"] != x["d"]:
        return False
    if not state["ll"] or not x["ll"]:
        return state["ll"] == x["ll"]
    return meters(state["ll"], x["ll"]) <= SAME_PLACE_M


def apply_verified(items, entries, pts):
    """Dzieli problemy na bieżące i zweryfikowane. Wpis obowiązuje, dopóki grupa się
    nie powiększyła, a żaden z jej punktów nie zmienił adresu ani położenia
    (usunięcie punktu z grupy nie unieważnia wpisu). Zatwierdzony błąd punktu
    obowiązuje, dopóki nie zmieni się jego adres, położenie lub opis błędu."""
    by_id = {p[5]: p for p in pts}
    groups = {}
    for x in items:
        if x["t"] in VERIFIABLE:
            x["k"] = ver_key(x)
            groups.setdefault((x["t"], x["k"]), []).append(x)

    def still_same(e):
        for pid in e.get("ids") or []:
            p = by_id.get(pid)
            if p is None:
                continue
            if e["t"] == "wspolrzedne" and f"{p[0]},{p[1]}" != e["k"]:
                return False
            if e["t"] == "adres_dup" and p[4].strip().lower() != e["k"]:
                return False
        return True

    ok, stale = {}, {}
    for e in entries:
        key = (e["t"], e["k"])
        grp = groups.get(key, [])
        if e["t"] in ("wspolrzedne", "adres_dup"):
            valid = all(x["id"] in set(e["ids"]) for x in grp) and still_same(e)
        elif e["t"] in POINT_ERRORS:
            valid = all(same_point(e["stan"], x) for x in grp)
        else:
            valid = True
        (ok if valid else stale)[key] = e
    kept, verified = [], []
    for x in items:
        key = (x["t"], x.get("k"))
        if key in ok:
            e = ok[key]
            verified.append(dict(x, zw={"nr": e["nr"], "data": e["data"], "uwaga": e["uwaga"]}))
        else:
            if key in stale:
                x["d"] += f" (zweryfikowano {stale[key]['data']}, ale grupa lub dane punktu się zmieniły)"
            kept.append(x)
    return kept, verified


def count_issues(items):
    n, g = {}, {}
    for x in items:
        n[x["t"]] = n.get(x["t"], 0) + 1
        if x["g"]:
            # liczba problemów w gminie: [błędy, do weryfikacji, braki]
            g.setdefault(x["g"], [0, 0, 0])[SEVERITY[x["t"]]] += 1
    return n, g


def issue_key(x):
    return f"{x['t']}|{x['id'] or x['g']}"


def save_issues(items, date, verified=()):
    """Zapisuje data/bledy.json: bieżące problemy z datą pierwszego wykrycia
    oraz historię liczby problemów (także nowe i poprawione od poprzedniego odczytu)."""
    removed = [x for x in items if x["t"] in INFO_TYPES]
    items = [x for x in items if x["t"] not in INFO_TYPES]
    old = load("bledy.json", {"items": [], "hist": []})
    hist = [h for h in old.get("hist", []) if h["date"] < date]
    # problemy poprzedniego odczytu (bez zdarzeń): klucz -> TERYT gminy
    if old.get("date") == date:          # ponowne uruchomienie tego samego dnia
        prev = old.get("prev")
    elif old.get("date"):
        prev = {issue_key(x): x["g"] for x in old.get("items", []) if x["t"] not in EVENT_TYPES}
    else:
        prev = None
    first = {issue_key(x): x.get("od") for x in old.get("items", []) + old.get("zw", []) + old.get("usuniete", [])}
    for x in list(items) + list(verified) + removed:
        x["od"] = first.get(issue_key(x)) or x.get("ev") or date
    n, g = count_issues(items)
    h = {"date": date, "n": n, "g": g, "usuniete": len(removed)}
    if prev is not None:
        keys = {issue_key(x) for x in items if x["t"] not in EVENT_TYPES}
        fixed = set(prev) - keys
        h["nowe"], h["poprawione"] = len(keys - set(prev)), len(fixed)
        pg = {}
        for k in fixed:
            if prev[k]:
                pg[prev[k]] = pg.get(prev[k], 0) + 1
        h["poprawione_g"] = pg
    hist.append(h)
    save("bledy.json", {"date": date, "prev": prev, "items": items, "zw": list(verified),
                        "usuniete": removed, "hist": hist})
    return n


# ---------- dane ----------

def read_csv(src, archive=None):
    """Wczytuje CSV z sieci, z pliku albo z paczki .zip (archiwum). archive – ścieżka
    paczki .zip, w której zapisać oryginalny plik bez żadnych zmian."""
    if src.startswith("http"):
        req = urllib.request.Request(src, headers={"User-Agent": "ps-app-data-update"})
        with urllib.request.urlopen(req, timeout=180) as r:
            data = r.read()
    elif src.endswith(".zip"):
        with zipfile.ZipFile(src) as z:
            data = z.read(z.namelist()[0])
    else:
        with open(src, "rb") as fh:
            data = fh.read()
    if archive:     # przed sprawdzeniem treści, żeby zachować także plik, którego nie da się przeliczyć
        os.makedirs(os.path.dirname(os.path.abspath(archive)), exist_ok=True)
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            z.writestr(os.path.basename(archive)[:-4] + ".csv", data)
    text = data.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    need = {"Identyfikator publiczny", "Wojewodztwo", "Szerokosc geograficzna",
            "Dlugosc geograficzna", "Adres", "Dostepnosc"}
    missing = need - set(rows[0].keys() if rows else [])
    if missing:
        sys.exit(f"Brak kolumn w CSV: {sorted(missing)} – zmienił się format źródła?")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default=CSV_URL)
    ap.add_argument("--date", default=None, help="data stanu RRRR-MM-DD (domyślnie dziś)")
    ap.add_argument("--force", action="store_true", help="pomiń kontrolę spadku liczby punktów")
    ap.add_argument("--kod-hints", default=None,
                    help="plik points.json, z którego brać gminę dla punktów o tych samych współrzędnych "
                         "(używane przy odtwarzaniu historii)")
    ap.add_argument("--archiwum", default=None, metavar="KATALOG",
                    help="zapisz tu oryginalny CSV jako punkty_schronienia_RRRR-MM-DD.zip")
    args = ap.parse_args()
    date = args.date or dt.date.today().isoformat()

    gminy_fc = load("gminy.json")
    powiaty_fc = load("powiaty.json")
    gminy = Gminy(gminy_fc)
    gnames = {f["properties"]["kod"]: f["properties"]["nazwa"] for f in gminy_fc["features"]}
    gkinds = {f["properties"]["kod"]: f["properties"]["rodzaj"] for f in gminy_fc["features"]}
    # gmina po nazwie (tylko nazwy jednoznaczne) – dla punktów poza województwem
    cnt = {}
    for k, n in gnames.items():
        cnt.setdefault(norm_name(n), []).append(k)
    by_name = {n: ks[0] for n, ks in cnt.items() if len(ks) == 1}
    prev = load("points.json", {"points": []})
    prev_by_id = {p[5]: p for p in prev["points"] if p[5]}
    hints = {}
    if args.kod_hints:
        with open(args.kod_hints, encoding="utf-8") as fh:
            hints = {(p[5], p[0], p[1]): p[3] for p in json.load(fh)["points"]}

    # zatwierdzona „niezgodna gmina”: punkt liczy się do gminy podanej w źródle
    entries = load("zweryfikowane.json", [])
    ver_gm = {e["k"]: e for e in entries if e["t"] == "gmina_csv"}

    rows = read_csv(args.csv, args.archiwum and os.path.join(args.archiwum, f"punkty_schronienia_{date}.zip"))
    pts, outside, outside_pts, csv_gm, unknown_access = [], [], [], {}, 0
    raw = [r for r in rows if r["Wojewodztwo"].strip() == WOJ]
    for r in raw:
        try:
            la = float(r["Szerokosc geograficzna"].replace(",", "."))
            lo = float(r["Dlugosc geograficzna"].replace(",", "."))
        except ValueError:
            outside.append(r["Identyfikator publiczny"])
            outside_pts.append([None, None, ACCESS.get(r["Dostepnosc"].strip(), 0), by_name.get(norm_name(r.get("Gmina"))), r["Adres"].strip(), r["Identyfikator publiczny"].strip()])
            continue
        acc = ACCESS.get(r["Dostepnosc"].strip())
        if acc is None:
            unknown_access += 1
            acc = 0
        pid = r["Identyfikator publiczny"].strip()
        old = prev_by_id.get(pid)
        # gmina: jeśli punkt się nie przesunął, zachowaj wcześniejsze przypisanie
        if old and abs(old[0] - la) < 1e-5 and abs(old[1] - lo) < 1e-5:
            kod = old[3]
        elif (pid, round(la, 5), round(lo, 5)) in hints:
            kod = hints[(pid, round(la, 5), round(lo, 5))]
        else:
            kod = gminy.locate(la, lo)
        ver = ver_gm.get(pid)
        if ver:                 # w points.json może być gmina ze źródła – wróć do gminy ze współrzędnych
            vla, vlo = ver["stan"]["ll"]
            kod = ver["g"] if abs(vla - la) < 1e-5 and abs(vlo - lo) < 1e-5 else gminy.locate(la, lo)
        if kod is None:
            outside.append(pid)
            outside_pts.append([round(la, 5), round(lo, 5), acc, by_name.get(norm_name(r.get("Gmina"))), r["Adres"].strip(), pid])
            continue
        pts.append([round(la, 5), round(lo, 5), acc, kod, r["Adres"].strip(), pid])
        gcsv = (r.get("Gmina") or "").strip()
        if "Gmina" in r and norm_name(gcsv) != norm_name(gnames.get(kod)):
            csv_gm[pid] = (gcsv, kod)
            p = pts[-1]
            desc = csv_gmina_desc(gcsv, kod, gnames)
            if ver and same_point(ver["stan"], {"a": p[4], "ll": p[:2], "d": desc}):
                p[3] = source_gmina(desc, gnames) or kod
    pts.sort(key=lambda p: p[5])

    if prev["points"] and len(pts) < MIN_RATIO * len(prev["points"]) and not args.force:
        sys.exit(f"Podejrzanie mało punktów ({len(pts)} wobec {len(prev['points'])}) – przerywam bez zapisu.")

    # ----- zmiany względem poprzedniego stanu -----
    cur_by_id = {p[5]: p for p in pts}
    # pierwszy odczyt (brak poprzedniego stanu) nie jest liczony jako „nowe punkty”
    added = [p for pid, p in cur_by_id.items() if pid not in prev_by_id] if prev_by_id else []
    removed = [p for pid, p in prev_by_id.items() if pid not in cur_by_id]
    changed = []
    for pid, p in cur_by_id.items():
        o = prev_by_id.get(pid)
        if not o:
            continue
        what = []
        if abs(o[0] - p[0]) > 1e-4 or abs(o[1] - p[1]) > 1e-4:
            what.append("położenie")
        if o[2] != p[2]:
            what.append("dostępność")
        if o[4] != p[4]:
            what.append("adres")
        if o[3] != p[3]:
            what.append("gmina")
        if what:
            changed.append({"id": pid, "zmiana": what, "przed": o, "po": p})

    # ----- statystyki per JST -----
    pnames = {f["properties"]["kod"]: f["properties"]["nazwa"] for f in powiaty_fc["features"]}
    units = {"24": {"nazwa": "województwo śląskie", "pop": 0}}
    for k, n in pnames.items():
        units[k] = {"nazwa": n, "pop": 0}
    for f in gminy_fc["features"]:
        p = f["properties"]
        units[p["kod"]] = {"nazwa": p["nazwa"], "pop": p.get("pop") or 0}
        for k in (p["kod"][:4], "24"):
            units[k]["pop"] += p.get("pop") or 0
    for u in units.values():
        u.update(n=0, acc=[0, 0, 0])
    for p in pts:
        for k in (p[3], p[3][:4], "24"):
            units[k]["n"] += 1
            units[k]["acc"][p[2]] += 1
    for u in units.values():
        u["per10k"] = round(u["n"] / u["pop"] * 1e4, 2) if u["pop"] else None

    # ----- zapis -----
    total_pl = len(rows)
    save("points.json", {
        "date": date, "source": CSV_URL, "total_pl": total_pl,
        "raw": len(raw), "outside": len(outside), "points": pts,
    })
    save("stats.json", {"date": date, "units": units})
    try:
        polska.aktualizuj(rows, date, units)
    except Exception as e:  # nie blokuj aktualizacji woj. śląskiego
        print(f"UWAGA: nie udało się przeliczyć danych dla całej Polski: {e}")

    hist = load("history.json", [])
    hist = [h for h in hist if h["date"] != date]
    # zmiany w podziale na gminy: [nowe, usunięte, zmienione]
    gch = {}
    for lst, i in ((added, 0), (removed, 1), ([c["po"] for c in changed], 2)):
        for p in lst:
            gch.setdefault(p[3], [0, 0, 0])[i] += 1
    changed_by = {}
    for c in changed:
        for w in c["zmiana"]:
            changed_by[w] = changed_by.get(w, 0) + 1
    hist.append({
        "date": date, "previous": prev.get("date") if prev["points"] else None,
        "total_pl": total_pl, "total": len(pts), "acc": units["24"]["acc"],
        "added": len(added), "removed": len(removed), "changed": len(changed),
        "changed_by": changed_by,
        # liczba punktów w gminie wg dostępności: [na żądanie, całodobowe, określone godziny]
        "gminy": {k: u["acc"] for k, u in units.items() if len(k) == 7 and u["n"]},
        "gch": gch,
    })
    hist.sort(key=lambda h: h["date"])
    save("history.json", hist)
    if prev["points"]:
        save(f"changes/{date}.json", {
            "date": date, "previous": prev.get("date"),
            "added": added, "removed": removed, "changed": changed,
        })

    items, verified = apply_verified(detect_issues(pts, date, gnames, outside_pts, csv_gm, gkinds),
                                     entries, pts)
    nb = save_issues(items, date, verified)
    print("Raport błędów: " + ", ".join(f"{k} {v}" for k, v in sorted(nb.items())))
    print(f"Stan na {date}: {len(pts)} punktów w woj. {WOJ} (cała Polska: {total_pl}).")
    print(f"Pominięte (poza granicami / błędne współrzędne): {len(outside)}"
          + (f" {outside}" if outside else ""))
    if unknown_access:
        print(f"Nieznana wartość dostępności w {unknown_access} rekordach (przyjęto „Na żądanie”).")
    print(f"Zmiany od {prev.get('date')}: +{len(added)} nowych, -{len(removed)} usuniętych, {len(changed)} zmienionych.")

    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(f"### Punkty schronienia – stan na {date}\n\n"
                     f"- punktów w woj. śląskim: **{len(pts)}** (cała Polska: {total_pl})\n"
                     f"- nowe: {len(added)}, usunięte: {len(removed)}, zmienione: {len(changed)}\n"
                     f"- pominięte (poza województwem): {len(outside)}\n")


if __name__ == "__main__":
    main()
