"""Pilotaż: 5-minutowe zasięgi dojścia pieszego do punktów schronienia.

Sieć dróg i ścieżek: Overture Maps (dane OpenStreetMap), budynki: BDOT10k (GUGiK),
poza województwem budynki z Overture Maps. Wynik: zasiegi/data/*.json.

Użycie: python3 scripts/zasiegi/licz_zasiegi.py [TERYT gminy ...]   (bez argumentów: całe województwo)
Pliki pośrednie trafiają do $ZASIEGI_CACHE (domyślnie /tmp/zasiegi_cache), wynik do $ZASIEGI_OUT
(domyślnie zasiegi/data). Liczba procesów: $ZASIEGI_JOBS (domyślnie liczba rdzeni).
"""
import glob, heapq, json, os, pickle, sys, time, zipfile, urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed
from collections import defaultdict
import numpy as np, shapely, shapefile
import pyarrow.dataset as ds, pyarrow.fs as pfs, pyarrow.compute as pc, pyarrow.parquet as pq
from pyproj import Transformer
from shapely.geometry import LineString, Point, shape, mapping
from shapely.ops import substring, unary_union, nearest_points
from shapely.strtree import STRtree

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CACHE = os.environ.get('ZASIEGI_CACHE', '/tmp/zasiegi_cache')
OUT = os.environ.get('ZASIEGI_OUT', os.path.join(ROOT, 'zasiegi', 'data'))

def overture_release():
    """Najnowsze wydanie Overture Maps (starsze są po kilku miesiącach usuwane z S3)."""
    fs = pfs.S3FileSystem(anonymous=True, region='us-west-2')
    rel = [i.base_name for i in fs.get_file_info(pfs.FileSelector('overturemaps-us-west-2/release/')) if i.type == pfs.FileType.Directory]
    return max(rel)
OVERTURE_REL = os.environ.get('ZASIEGI_OVERTURE') or overture_release()
os.environ['ZASIEGI_OVERTURE'] = OVERTURE_REL  # procesy potomne używają tego samego wydania
OVERTURE = f'overturemaps-us-west-2/release/{OVERTURE_REL}'
BDOT_URL = 'https://opendata.geoportal.gov.pl/bdot10k/schemat2021/SHP/24/{}_SHP.zip'

SPEEDS = {'sprawni': 1.4, 'dzieci': 1.1, 'seniorzy': 0.9}  # m/s
T = 300            # s, sam marsz
HALF = 12          # m, pas po każdej stronie osi drogi
STEP_F = 1.6       # mnożnik czasu na schodach
SNAP_BLD = 20      # m, przypisanie punktu do najbliższego budynku
MARGIN = 1000      # m, zapas danych wokół gminy
EXCL = {'motorway', 'trunk'}  # autostrady i drogi ekspresowe (w OSM trunk)

fw = Transformer.from_crs(4326, 2180, always_xy=True)
bw = Transformer.from_crs(2180, 4326, always_xy=True)
def to_m(g): return shapely.transform(g, lambda xy: np.column_stack(fw.transform(xy[:, 0], xy[:, 1])))
def to_deg(g): return shapely.transform(g, lambda xy: np.column_stack(bw.transform(xy[:, 0], xy[:, 1])))
def rnd(g): return shapely.set_precision(g, 0.00001)  # ~1 m

def foot_denied(acc):
    if acc is None: return False
    den = allowed = False
    for r in acc:
        w = r['when']; mode = list(w['mode']) if w and w['mode'] is not None else None
        if r['access_type'] == 'denied' and not (w and w['heading']) and (mode is None or 'foot' in mode): den = True
        if r['access_type'] in ('allowed', 'designated') and mode and 'foot' in mode: allowed = True
    return den and not allowed

def overture(kind, bbox, name):
    path = f'{CACHE}/{kind}_{name}.parquet'
    if not os.path.exists(path):
        x0, y0, x1, y1 = bbox
        sub = {'seg': 'theme=transportation/type=segment', 'bld': 'theme=buildings/type=building'}[kind]
        d = ds.dataset(f'{OVERTURE}/{sub}', filesystem=pfs.S3FileSystem(anonymous=True, region='us-west-2'), format='parquet')
        f = (pc.field('bbox', 'xmin') < x1) & (pc.field('bbox', 'xmax') > x0) & (pc.field('bbox', 'ymin') < y1) & (pc.field('bbox', 'ymax') > y0)
        if kind == 'seg': f = f & (pc.field('subtype') == 'road')
        cols = ['id', 'geometry'] + (['class', 'connectors', 'access_restrictions', 'names'] if kind == 'seg' else [])
        pq.write_table(d.to_table(columns=cols, filter=f), path)
    return pq.read_table(path).to_pylist()

def bdot(powiat):
    pkl = f'{CACHE}/bdot/{powiat}.pkl'
    if os.path.exists(pkl):
        return pickle.load(open(pkl, 'rb'))
    shp = glob.glob(f'{CACHE}/bdot/*{powiat}__OT_BUBD_A.shp')
    if not shp:
        os.makedirs(f'{CACHE}/bdot', exist_ok=True)  # w trybie „propozycje” katalogu jeszcze nie ma
        z = f'{CACHE}/bdot/{powiat}.zip'
        for proba in range(5):  # serwer GUGiK bywa chwilowo niedostępny (także błędy DNS)
            try:
                urllib.request.urlretrieve(BDOT_URL.format(powiat), z); break
            except OSError as e:
                if proba == 4: raise
                print(f'BDOT10k {powiat}: {e}; ponawiam za {30 * 2 ** proba} s', flush=True)
                time.sleep(30 * 2 ** proba)
        with zipfile.ZipFile(z) as zf:
            for n in zf.namelist():
                if 'OT_BUBD_A' in n: open(f'{CACHE}/bdot/{os.path.basename(n)}', 'wb').write(zf.read(n))
        os.remove(z)
        shp = glob.glob(f'{CACHE}/bdot/*{powiat}__OT_BUBD_A.shp')
    r = shapefile.Reader(shp[0], encoding='utf-8')
    out = []
    for sr in r.iterShapeRecords(fields=['KAT_ISTNIE', 'FOBUD']):
        if sr.record[0] == 'zniszczony': continue
        g = shape(sr.shape.__geo_interface__)
        out.append((g if g.is_valid else g.buffer(0), sr.record[1] == 'budynki mieszkalne'))
    pickle.dump(out, open(pkl + '.tmp', 'wb')); os.replace(pkl + '.tmp', pkl)
    return out

def build_graph(segs):
    edges = []  # [u, v, koszt_m, geometria_m]
    for s in segs:
        if s['class'] in EXCL or foot_denied(s['access_restrictions']): continue
        g = to_m(shapely.from_wkb(s['geometry']))
        cons = sorted(s['connectors'] or [], key=lambda c: c['at'])
        for a, b in zip(cons, cons[1:]):
            if b['at'] <= a['at']: continue
            part = substring(g, a['at'], b['at'], normalized=True)
            if part.length > 0:
                edges.append((a['connector_id'], b['connector_id'], part.length * (STEP_F if s['class'] == 'steps' else 1), part))
    adj = defaultdict(list)
    for i, (u, v, c, _) in enumerate(edges):
        adj[u].append((v, c, i)); adj[v].append((u, c, i))
    return edges, adj, STRtree([e[3] for e in edges])

def reach(edges, adj, etree, start_geom, speeds=SPEEDS):
    """Linie sieci osiągalne w T s dla każdej prędkości; start od ściany budynku lub od punktu."""
    ei = int(etree.nearest(start_geom)); u, v, c, g = edges[ei]
    W, S = nearest_points(start_geom, g)
    d0 = W.distance(S); at = g.project(S); f = at / g.length
    k0 = g.length / c
    bmax = max(speeds.values()) * T
    dist = {}; heap = [(d0 + c * f, u), (d0 + c * (1 - f), v)]
    while heap:
        d, n = heapq.heappop(heap)
        if n in dist or d > bmax: continue
        dist[n] = d
        for m, w, _ in adj[n]:
            if m not in dist and d + w <= bmax: heapq.heappush(heap, (d + w, m))
    res = {}
    for name, sp in speeds.items():
        B = sp * T
        exit_line = LineString([W, S]) if d0 > 0 else None
        lines = [exit_line if d0 <= B else substring(exit_line, 0, B)] if exit_line else []
        if d0 < B:
            r = (B - d0) * k0
            lines.append(substring(g, max(0, at - r), min(g.length, at + r)))
        seen = {ei}
        for n, dn in dist.items():
            if dn >= B: continue
            for _, cc, i in adj[n]:
                if i in seen: continue
                seen.add(i); a, b, cost, gg = edges[i]; L = gg.length; k = L / cost
                ra = max(0, B - dist.get(a, 1e18)) * k; rb = max(0, B - dist.get(b, 1e18)) * k
                if ra + rb >= L: lines.append(gg)
                else:
                    if ra > 0: lines.append(substring(gg, 0, ra))
                    if rb > 0: lines.append(substring(gg, L - rb, L))
        # odcinek startowy: także dojście z jego końców
        for node, frm in ((u, 0), (v, 1)):
            if node in dist and dist[node] < B:
                r = (B - dist[node]) * k0
                lines.append(substring(g, 0, min(g.length, r)) if frm == 0 else substring(g, max(0, g.length - r), g.length))
        res[name] = unary_union([l for l in lines if not l.is_empty])
    return res, d0

def poligon(f):
    """Naprawia granicę z PRG, gdy jest niepoprawna topologicznie (samoprzecięcia): bez tego bufor
    i przecięcia gubią części gminy. Zostawia tylko części powierzchniowe."""
    g = shape(f['geometry'])
    if g.is_valid: return f
    g = shapely.make_valid(g)
    if g.geom_type == 'GeometryCollection':
        g = unary_union([p for p in g.geoms if p.geom_type in ('Polygon', 'MultiPolygon')])
    return {**f, 'geometry': mapping(g)}

def load_static():
    G = {f['properties']['kod']: poligon(f) for f in json.load(open(f'{ROOT}/data/gminy.json'))['features']}
    PW = {f['properties']['kod']: f for f in json.load(open(f'{ROOT}/data/powiaty.json'))['features']}
    WOJ = to_m(shape(json.load(open(f'{ROOT}/data/woj.json'))['features'][0]['geometry']))
    return G, PW, WOJ, json.load(open(f'{ROOT}/data/points.json'))

def licz_gmine(kod):
    G, PW, WOJ, pdata = load_static()
    t0 = time.time()
    gm = to_m(shape(G[kod]['geometry'])); area = gm.buffer(MARGIN)
    bbox = to_deg(area).bounds
    # budynki: BDOT10k z powiatów w zasięgu, poza województwem z Overture Maps
    powiaty = [k for k, f in PW.items() if to_m(shape(f['geometry'])).intersects(area)]
    blds = [(g, m) for p in powiaty for g, m in bdot(p) if g.intersects(area)]
    btree0 = STRtree([g for g, _ in blds])
    foreign = 0
    if not WOJ.buffer(-50).contains(area):
        for b in overture('bld', bbox, kod):
            g = to_m(shapely.from_wkb(b['geometry']))
            if not g.is_valid: g = g.buffer(0)
            if g.intersects(area) and not WOJ.contains(g.centroid) and not len(btree0.query(g, predicate='intersects')):
                blds.append((g, False)); foreign += 1
    geoms = [g for g, _ in blds]; btree = STRtree(geoms)
    # punkty -> obiekty (budynek albo sam punkt)
    objs = {}
    for la, lo, av, k, adr, pid in pdata['points']:
        if k != kod: continue
        P = Point(fw.transform(lo, la))
        inside = btree.query(P, predicate='within')
        bi = int(inside[0]) if len(inside) else None
        if bi is None and geoms:
            j = int(btree.nearest(P))
            if geoms[j].distance(P) <= SNAP_BLD: bi = j
        key = f'b{bi}' if bi is not None else pid
        o = objs.setdefault(key, {'bi': bi, 'P': P, 'pts': []})
        o['pts'].append([la, lo, av, adr, pid])
    if objs: edges, adj, etree = build_graph(overture('seg', bbox, kod))
    else: edges = []
    feats = []; layers = defaultdict(list)
    res_flags = {s: defaultdict(int) for s in SPEEDS}
    for n_obj, (key, o) in enumerate(objs.items()):
        start = geoms[o['bi']] if o['bi'] is not None else o['P']
        nets, d0 = reach(edges, adj, etree, start)
        mask = 0
        for p in o['pts']: mask |= 1 << p[2]
        zones = {}
        for s, net in nets.items():
            z = net.buffer(HALF, quad_segs=4)
            obst = [geoms[i] for i in btree.query(z, predicate='intersects') if i != o['bi']]
            if obst: z = z.difference(unary_union(obst))
            z = z.simplify(1.0)
            zones[s] = z
            for i in btree.query(z.buffer(0.5), predicate='intersects'):
                if blds[i][1] and i != o['bi']: res_flags[s][int(i)] |= mask
            for a in range(3):
                if mask >> a & 1: layers[(s, a)].append(z)
        feats.append({'id': key, 'pts': o['pts'], 'wyj': round(d0, 1),
                      'start': 'budynek' if o['bi'] is not None else 'punkt',
                      'bud': mapping(rnd(to_deg(geoms[o['bi']]))) if o['bi'] is not None else None,
                      'z': {s: mapping(rnd(to_deg(z))) for s, z in zones.items()},
                      'km': {s: round(nets[s].length / 1000, 2) for s in nets}})
    # budynki mieszkalne w gminie: liczniki wg maski dostępności punktów (bity 0/1/2)
    in_gm = sorted(int(i) for i in btree.query(gm, predicate='intersects') if blds[i][1] and gm.contains(geoms[i].representative_point()))
    stats = {}
    for s in SPEEDS:
        cnt = [0] * 8
        for i in in_gm: cnt[res_flags[s].get(int(i), 0)] += 1
        stats[s] = cnt
    # maski budynków od punktów tej gminy (dokładne pasy) – punkt wyjścia dla drugiego przebiegu (udzial)
    pickle.dump({s: [res_flags[s].get(i, 0) for i in in_gm] for s in SPEEDS}, open(f'{CACHE}/flagi_{kod}.pkl', 'wb'))
    cov = [{'type': 'Feature', 'properties': {'g': s, 'a': a},
            'geometry': mapping(rnd(to_deg(unary_union(zs).simplify(1.5))))} for (s, a), zs in layers.items()]
    json.dump({'type': 'FeatureCollection', 'features': cov}, open(f'{OUT}/pokrycie_{kod}.json', 'w'), separators=(',', ':'))
    json.dump(feats, open(f'{OUT}/obiekty_{kod}.json', 'w'), separators=(',', ':'), ensure_ascii=False)
    print(kod, G[kod]['properties']['nazwa'], 'obiekty', len(objs), 'krawędzie', len(edges), 'budynki', len(blds), f'{time.time()-t0:.0f}s', flush=True)
    return kod, {'nazwa': G[kod]['properties']['nazwa'], 'powiat': kod[:4], 'punkty': sum(len(o['pts']) for o in objs.values()),
                 'obiekty': len(objs), 'mieszkalne': len(in_gm), 'w_zasiegu': stats, 'budynki_zagr': foreign}

def udzial(kod):
    """Budynki mieszkalne gminy w zasięgu: od punktów z dowolnej gminy, także sąsiedniej.

    Budynek należy do gminy, na której terenie leży, a jest „w zasięgu”, gdy jego obrys styka się
    z pasem zasięgu któregokolwiek punktu (obiekty_*.json tej gminy i gmin w promieniu MARGIN).
    Jak w licz_gmine nie liczy się budynek, w którym stoi sam punkt, od jego własnego pasa.
    Zwraca liczniki wg maski dostępności punktów (bity 0/1/2), jak licz_gmine."""
    G, PW, WOJ, _ = load_static()
    gm = to_m(shape(G[kod]['geometry'])); area = gm.buffer(MARGIN)
    powiaty = [k for k, f in PW.items() if to_m(shape(f['geometry'])).intersects(area)]
    res = [g for p in powiaty for g, m in bdot(p) if m and g.intersects(gm) and gm.contains(g.representative_point())]
    tree = STRtree(res); gmb = gm.buffer(1)
    objs = []
    for k, f in G.items():
        p = f'{OUT}/obiekty_{k}.json'
        if os.path.exists(p) and to_m(shape(f['geometry'])).intersects(area):
            objs += json.load(open(p))
    fp = f'{CACHE}/flagi_{kod}.pkl'
    first = pickle.load(open(fp, 'rb')) if os.path.exists(fp) else {}
    stats = {}
    for s in SPEEDS:
        flags = list(first[s]) if len(first.get(s, [])) == len(res) else [0] * len(res)
        for o in objs:
            mask = 0
            for pt in o['pts']: mask |= 1 << pt[2]
            z = to_m(shape(o['z'][s]))
            if z.is_empty or not z.intersects(gmb): continue
            own = to_m(shape(o['bud'])).buffer(1) if o.get('bud') else None
            for i in tree.query(z, predicate='dwithin', distance=0.5):
                if own is not None and own.contains(res[int(i)].representative_point()): continue
                flags[int(i)] |= mask
        cnt = [0] * 8
        for f in flags: cnt[f] += 1
        stats[s] = cnt
    return kod, len(res), stats

def main(gminy_kody):
    os.makedirs(f'{CACHE}/bdot', exist_ok=True); os.makedirs(OUT, exist_ok=True)
    G, PW, WOJ, pdata = load_static()
    if not gminy_kody: gminy_kody = sorted(G)
    meta_path = f'{OUT}/meta.json'
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {'gminy': {}}
    meta.update({'date': pdata['date'], 'predkosci': SPEEDS, 'czas_s': T, 'pas_m': HALF, 'schody': STEP_F,
                 'zrodla': {'siec': f'Overture Maps {OVERTURE_REL[:10]} (OpenStreetMap)', 'budynki': 'BDOT10k GUGiK; poza woj. Overture Maps'}})
    # najpierw pobrania BDOT10k (kolejno, żeby procesy nie pobierały tego samego), potem liczenie równolegle
    for p in sorted(PW):
        if not os.path.exists(f'{CACHE}/bdot/{p}.pkl'): bdot(p)
    # największe gminy najpierw, żeby procesy kończyły równo
    n = defaultdict(int)
    for p in pdata['points']: n[p[3]] += 1
    gminy_kody = sorted(gminy_kody, key=lambda k: -n[k])
    # jeden proces na gminę (max_tasks_per_child=1) zwalnia pamięć po dużych miastach;
    # przy braku pamięci wykonawca zgłasza błąd zamiast czekać w nieskończoność
    jobs = int(os.environ.get('ZASIEGI_JOBS', max(1, min(os.cpu_count(), 3))))
    with ProcessPoolExecutor(jobs, max_tasks_per_child=1) as ex:
        for fut in as_completed([ex.submit(licz_gmine, k) for k in gminy_kody]):
            kod, entry = fut.result()
            meta['gminy'][kod] = entry
            json.dump(meta, open(meta_path, 'w'), ensure_ascii=False, separators=(',', ':'))
    udzialy(gminy_kody, meta, jobs)

def udzialy(gminy_kody, meta, jobs):
    G, *_ = load_static()
    meta_path = f'{OUT}/meta.json'
    # drugi przebieg, gdy są już zasięgi wszystkich gmin: budynki w zasięgu także od punktów z sąsiednich gmin
    # (liczone na nowo dla przeliczanych gmin i ich sąsiadów, bo ich budynki mogą leżeć przy nowych pasach)
    area = lambda k: to_m(shape(G[k]['geometry'])).buffer(MARGIN)
    zm = STRtree([area(k) for k in gminy_kody])
    dalej = [k for k in sorted(G) if k in meta['gminy'] and len(zm.query(to_m(shape(G[k]['geometry'])), predicate='intersects'))]
    with ProcessPoolExecutor(jobs, max_tasks_per_child=1) as ex:
        for fut in as_completed([ex.submit(udzial, k) for k in dalej]):
            kod, n_res, stats = fut.result()
            meta['gminy'][kod].update({'mieszkalne': n_res, 'w_zasiegu': stats})
    meta['zasieg_ponad_granicami'] = True
    json.dump(meta, open(meta_path, 'w'), ensure_ascii=False, separators=(',', ':'))

if __name__ == '__main__':
    main(sys.argv[1:])
