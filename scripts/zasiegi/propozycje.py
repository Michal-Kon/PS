"""Propozycje nowych punktów schronienia: budynki publiczne z BDOT10k, które najbardziej
zwiększyłyby liczbę budynków mieszkalnych w 5-minutowym zasięgu seniorów.

Zasady (uzgodnione z KW PSP):
- kandydaci: szkoły, przedszkola, urzędy, straż pożarna, przychodnie, szpitale,
  ośrodki pomocy społecznej, hale sportowe, domy kultury, biblioteki (bez kościołów);
- pomijani: budynki z punktem, budynki bliżej niż 200 m po drogach od istniejącego punktu
  i budynki odrzucone w data/propozycje_odrzucone.json;
- wybór zachłanny: najpierw budynek obejmujący najwięcej budynków mieszkalnych spoza obecnego
  zasięgu, potem kolejny z uwzględnieniem poprzednich; do 10 propozycji, dopóki zysk > 0.

- statusy: „propozycja” (lista), „odrzucona” (rejestr data/propozycje_odrzucone.json, zapisywany
  z aplikacji przez scripts/propozycje_rejestr.py) i „zaakceptowana”: gdy w budynku z wcześniejszej
  propozycji pojawi się punkt w danych z dane.gov.pl, propozycja przechodzi do listy „zaakceptowane”
  i zostaje tam na stałe (historia z poprzednich wyników w $ZASIEGI_PREV).

Wymaga wyników licz_zasiegi.py (pokrycie_*.json) w $ZASIEGI_OUT.
Użycie: python3 scripts/zasiegi/propozycje.py [TERYT gminy ...]  (bez argumentów: całe województwo)
        python3 scripts/zasiegi/propozycje.py --zmienione  (gminy, w których zmienił się rejestr odrzuceń)
"""
import glob, heapq, json, os, pickle, sys, time
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
import shapefile, shapely
from shapely.geometry import Point, shape, mapping
from shapely.ops import unary_union, nearest_points
from shapely.strtree import STRtree

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import licz_zasiegi as Z

GRUPA = 'seniorzy'
LIMIT = 10
MIN_ODL = 200  # m po drogach od istniejącego punktu
ODRZUCONE = os.path.join(Z.ROOT, 'data', 'propozycje_odrzucone.json')
PREV = os.environ.get('ZASIEGI_PREV') or Z.OUT  # poprzednie propozycje_*.json (do statusu „zaakceptowana”)
# funkcja szczegółowa budynku w BDOT10k (FSBUD) -> kategoria kandydata
KAT = {'szkoła podstawowa': 'szkoła', 'szkoła ponadpodstawowa': 'szkoła', 'szkoła wyższa': 'szkoła',
       'przedszkole': 'przedszkole', 'straż pożarna': 'straż pożarna',
       'placówka ochrony zdrowia': 'przychodnia', 'szpital': 'szpital',
       'ośrodek pomocy społecznej': 'ośrodek pomocy społecznej',
       'hala sportowa': 'hala sportowa', 'sala gimnastyczna': 'hala sportowa',
       'dom kultury': 'dom kultury', 'biblioteka': 'biblioteka',
       'starostwo powiatowe': 'urząd'}

def kategoria(fs):
    for part in (fs or '').split('|'):
        part = part.strip()
        if part in KAT: return KAT[part], part
        if part.startswith('urząd'): return 'urząd', part
    return None, None

def bdot_pelne(powiat):
    """Budynki powiatu z polami potrzebnymi do propozycji: (geometria, mieszkalny, id BDOT, FSBUD)."""
    pkl = f'{Z.CACHE}/bdot/{powiat}_pelne.pkl'
    if os.path.exists(pkl): return pickle.load(open(pkl, 'rb'))
    Z.bdot(powiat)  # pobiera shapefile, jeśli go nie ma
    r = shapefile.Reader(glob.glob(f'{Z.CACHE}/bdot/*{powiat}__OT_BUBD_A.shp')[0], encoding='utf-8')
    out = []
    for sr in r.iterShapeRecords(fields=['KAT_ISTNIE', 'FOBUD', 'FSBUD', 'LOKALNYID']):
        r_ = sr.record  # pola po nazwie: pyshp zwraca je w kolejności z pliku
        if r_['KAT_ISTNIE'] == 'zniszczony': continue
        g = shape(sr.shape.__geo_interface__)
        out.append((g if g.is_valid else g.buffer(0), r_['FOBUD'] == 'budynki mieszkalne', r_['LOKALNYID'], r_['FSBUD'] or ''))
    pickle.dump(out, open(pkl + '.tmp', 'wb')); os.replace(pkl + '.tmp', pkl)
    return out

def odl_od_punktow(edges, adj, etree, starts, limit):
    """Odległość po sieci od najbliższego istniejącego punktu do węzłów (do limitu)."""
    dist = {}; heap = []
    for g in starts:
        ei = int(etree.nearest(g)); u, v, c, eg = edges[ei]
        W, S = nearest_points(g, eg); d0 = W.distance(S); f = eg.project(S) / eg.length
        heap += [(d0 + c * f, u), (d0 + c * (1 - f), v)]
    heapq.heapify(heap)
    while heap:
        d, n = heapq.heappop(heap)
        if n in dist or d > limit: continue
        dist[n] = d
        for m, w, _ in adj[n]:
            if m not in dist and d + w <= limit: heapq.heappush(heap, (d + w, m))
    return dist

def odl_kandydata(edges, etree, dist, g):
    ei = int(etree.nearest(g)); u, v, c, eg = edges[ei]
    W, S = nearest_points(g, eg); d0 = W.distance(S); f = eg.project(S) / eg.length
    return d0 + min(dist.get(u, 1e9) + c * f, dist.get(v, 1e9) + c * (1 - f))

def ulica(named, g):
    if named is None: return ''
    tree, names = named
    i = int(tree.nearest(g))
    return names[i] if tree.geometries[i].distance(g) < 80 else ''

def licz_gmine(kod):
    t0 = time.time()
    G, PW, WOJ, pdata = Z.load_static()
    gm = Z.to_m(shape(G[kod]['geometry'])); area = gm.buffer(Z.MARGIN)
    bbox = Z.to_deg(area).bounds
    powiaty = [k for k, f in PW.items() if Z.to_m(shape(f['geometry'])).intersects(area)]
    B = [b for p in powiaty for b in bdot_pelne(p) if b[0].intersects(area)]
    t0b = STRtree([b[0] for b in B])
    if not WOJ.buffer(-50).contains(area):  # przeszkody za granicą województwa, jak w licz_zasiegi
        for b in Z.overture('bld', bbox, kod):
            g = Z.to_m(shapely.from_wkb(b['geometry']))
            if not g.is_valid: g = g.buffer(0)
            if g.intersects(area) and not WOJ.contains(g.centroid) and not len(t0b.query(g, predicate='intersects')):
                B.append((g, False, None, ''))
    geoms = [b[0] for b in B]; bt = STRtree(geoms)
    segs = Z.overture('seg', bbox, kod)
    edges, adj, et = Z.build_graph(segs)
    named = [(Z.to_m(shapely.from_wkb(s['geometry'])), (s.get('names') or {}).get('primary')) for s in segs if (s.get('names') or {}).get('primary')]
    named = (STRtree([n[0] for n in named]), [n[1] for n in named]) if named else None
    # istniejące punkty (także z sąsiednich gmin): budynek z punktem albo sam punkt
    starts = []; z_punktem = set()
    for la, lo, *_ in pdata['points']:
        P = Point(Z.fw.transform(lo, la))
        if not area.contains(P): continue
        ins = bt.query(P, predicate='within')
        bi = int(ins[0]) if len(ins) else None
        if bi is None:
            j = int(bt.nearest(P))
            if geoms[j].distance(P) <= Z.SNAP_BLD: bi = j
        if bi is not None: z_punktem.add(bi)
        starts.append(geoms[bi] if bi is not None else P)
    dist = odl_od_punktow(edges, adj, et, starts, MIN_ODL + 100) if starts else {}
    # obecny zasięg seniorów (z pokryć wszystkich gmin w okolicy)
    cov = []
    for k, f in G.items():
        p = f'{Z.OUT}/pokrycie_{k}.json'
        if os.path.exists(p) and Z.to_m(shape(f['geometry'])).buffer(Z.MARGIN).intersects(area):
            cov += [Z.to_m(shape(ft['geometry'])) for ft in json.load(open(p))['features'] if ft['properties']['g'] == GRUPA]
    COV = unary_union(cov).buffer(0.5) if cov else None
    res = [i for i, b in enumerate(B) if b[1] and gm.contains(b[0].representative_point())]
    covered = set(int(i) for i in bt.query(COV, predicate='intersects')) if COV is not None else set()
    unc = set(i for i in res if i not in covered)
    przed = len(res) - len(unc)
    rej = odrzucone()
    odrz = {o['id'] for o in rej}
    # historia: poprzednie propozycje i propozycje już zaakceptowane
    pp = f'{PREV}/propozycje_{kod}.json'
    prev = json.load(open(pp)) if os.path.exists(pp) else {}
    od = {x['id']: x.get('od', prev.get('date')) for x in prev.get('lista', []) if x.get('id')}
    zaakc = {x['id']: x for x in prev.get('zaakceptowane', [])}
    lid_pkt = {B[i][2] for i in z_punktem if B[i][2]}
    for x in prev.get('lista', []):
        if x.get('id') in lid_pkt and x['id'] not in zaakc:
            zaakc[x['id']] = {k: x[k] for k in ('id', 'kat', 'fs', 'ulica', 'lat', 'lon', 'nowe')} | {
                'od': od.get(x['id']), 'data': pdata['date'], 'bud': x.get('bud')}
    st = defaultdict(int); kand = {}
    for i, (g, _, lid, fs) in enumerate(B):
        kat, fsn = kategoria(fs)
        if not kat or not gm.contains(g.representative_point()): continue
        st['kandydaci'] += 1
        if i in z_punktem: st['z_punktem'] += 1; continue
        if lid in odrz: st['odrzucone'] += 1; continue
        if dist and odl_kandydata(edges, et, dist, g) < MIN_ODL: st['za_blisko'] += 1; continue
        nets, d0 = Z.reach(edges, adj, et, g, {GRUPA: Z.SPEEDS[GRUPA]})
        z = nets[GRUPA].buffer(Z.HALF, quad_segs=4)
        obst = [geoms[j] for j in bt.query(z, predicate='intersects') if j != i]
        if obst: z = z.difference(unary_union(obst))
        hits = set(int(j) for j in bt.query(z.buffer(0.5), predicate='intersects')) & set(res)
        kand[i] = (z.simplify(1.0), hits, kat, fsn, d0)
    lista = []; pozost = set(unc); po = przed
    while len(lista) < LIMIT and kand:
        best = max(kand, key=lambda i: (len(kand[i][1] & pozost), -i))
        gain = kand[best][1] & pozost
        if not gain: break
        z, hits, kat, fsn, d0 = kand.pop(best)
        pozost -= gain; po += len(gain)
        g = geoms[best]; c = g.representative_point(); lo, la = Z.bw.transform(c.x, c.y)
        lista.append({'n': len(lista) + 1, 'id': B[best][2], 'od': od.get(B[best][2], pdata['date']), 'kat': kat, 'fs': fsn, 'ulica': ulica(named, g),
                      'lat': round(la, 6), 'lon': round(lo, 6), 'nowe': len(gain), 'po': po, 'wyj': round(d0, 1),
                      'bud': mapping(Z.rnd(Z.to_deg(g))), 'z': mapping(Z.rnd(Z.to_deg(z)))})
    st['bez_zysku'] = sum(1 for i in kand if not (kand[i][1] & pozost))
    out = {'gmina': kod, 'nazwa': G[kod]['properties']['nazwa'], 'grupa': GRUPA, 'v': Z.SPEEDS[GRUPA], 'czas_s': Z.T,
           'min_odl_m': MIN_ODL, 'mieszkalne': len(res), 'przed': przed, 'po': po, 'limit': LIMIT,
           'wyczerpane': len(lista) < LIMIT, 'statystyka': dict(st), 'lista': lista,
           'odrz': sorted(o['id'] for o in rej if o.get('g') == kod),
           'zaakceptowane': sorted(zaakc.values(), key=lambda x: (x['data'], x['id'])), 'date': pdata['date']}
    json.dump(out, open(f'{Z.OUT}/propozycje_{kod}.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    print(kod, out['nazwa'], 'propozycje', len(lista), dict(st), f'{time.time()-t0:.0f}s', flush=True)
    return kod

def odrzucone():
    return json.load(open(ODRZUCONE)) if os.path.exists(ODRZUCONE) else []

def zmienione(G):
    """Gminy, w których rejestr odrzuceń różni się od stanu z ostatniego przeliczenia."""
    rej = odrzucone(); out = []
    for k in sorted(G):
        pp = f'{PREV}/propozycje_{k}.json'
        if not os.path.exists(pp): continue
        if set(json.load(open(pp)).get('odrz', [])) != {o['id'] for o in rej if o.get('g') == k}: out.append(k)
    return out

def main(kody):
    G, PW, *_ = Z.load_static()
    os.makedirs(f'{Z.CACHE}/bdot', exist_ok=True); os.makedirs(Z.OUT, exist_ok=True)
    if kody == ['--zmienione']:
        kody = zmienione(G); print('gminy ze zmianą w rejestrze odrzuceń:', ' '.join(kody) or 'brak', flush=True)
        if not kody: return
    kody = kody or sorted(G)
    # budynki pobierane z góry, po kolei (tylko powiaty potrzebne dla wybranych gmin)
    # (bez łączenia gmin w jeden obszar: granice z PRG bywają niepoprawne topologicznie)
    obszary = STRtree([Z.to_m(shape(G[k]['geometry'])).buffer(Z.MARGIN) for k in kody])
    for p in sorted(PW):
        if len(obszary.query(Z.to_m(shape(PW[p]['geometry'])), predicate='intersects')) and not os.path.exists(f'{Z.CACHE}/bdot/{p}_pelne.pkl'):
            bdot_pelne(p)
    jobs = int(os.environ.get('ZASIEGI_JOBS', max(1, min(os.cpu_count(), 3))))
    with ProcessPoolExecutor(jobs, max_tasks_per_child=1) as ex:
        for fut in as_completed([ex.submit(licz_gmine, k) for k in kody]):
            fut.result()

if __name__ == '__main__':
    main(sys.argv[1:])
