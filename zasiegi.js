// ---------- zakładka Zasięgi: 5 minut pieszo do punktów schronienia ----------
// Dane: zasiegi/data/ (meta.json, pokrycie_<TERYT>.json, obiekty_<TERYT>.json) z scripts/zasiegi/licz_zasiegi.py
const ZAS=(()=>{
const SP=[{k:'sprawni',n:'Osoby sprawne',c:'#0b7285'},{k:'dzieci',n:'Dzieci',c:'#2b8a3e'},{k:'seniorzy',n:'Seniorzy',c:'#c2255c'}];
const AC=[{i:1,n:'Całodobowe',c:'#0b3d91'},{i:2,n:'Określone godziny',c:'#f39200'},{i:0,n:'Na żądanie',c:'#7a6fd0'}];
const ZRAMP=['#eef3f6','#cfe0ea','#9cc3d5','#5f9fb8','#2b7a99','#0b5570'];
const ZBR=[5,10,20,30,40]; // progi % budynków mieszkalnych w zasięgu
const DETAIL=13;          // od tego przybliżenia rysowane są pasy zasięgów
const D='zasiegi/data/';
const fm=(x,d=0)=>x==null||!isFinite(x)?'–':x.toLocaleString('pl-PL',{minimumFractionDigits:d,maximumFractionDigits:d});
const ex=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const jf=u=>fetch(u,{cache:'no-cache'}).then(r=>{if(!r.ok)throw new Error(u+': '+r.status);return r.json()});
const S={div:'pow',kod:'24',lvl:'woj',pow:null,gm:null,sp:'sprawni',acc:new Set([0,1,2]),obj:null,prop:false};
const PROP={},PCOL='#e8590c';
// propozycje nowych punktów (scripts/zasiegi/propozycje.py); null, gdy dla gminy ich nie policzono
// rejestr odrzuconych propozycji (data/propozycje_odrzucone.json, zapisywany przez automat „Rejestr propozycji punktów”)
let REJ=null;const loadRej=()=>REJ?Promise.resolve(REJ):jf('data/propozycje_odrzucone.json').then(r=>REJ=r,()=>REJ=[]);
const loadProp=k=>loadRej().then(()=>PROP[k]!==undefined?PROP[k]:jf(D+`propozycje_${k}.json`).then(d=>PROP[k]=d,()=>PROP[k]=null));
const pd_=d=>{const m=/^(\d{4})-(\d\d)-(\d\d)$/.exec(d||'');return m?`${+m[3]}.${+m[2]}.${m[1]}`:(d||'–')}; // data jak w reszcie aplikacji (15.12.2026)
const propOpis=d=>`Liczone dla seniorów: ${fm(d.v,1)} m/s (${fm(d.v*3.6,1)} km/h), ${d.czas_s/60} min, ${fm(Math.round(d.v*d.czas_s))} m. Kandydaci: szkoły, przedszkola, urzędy, straż pożarna, przychodnie, szpitale, ośrodki pomocy społecznej, hale sportowe, domy kultury i biblioteki z BDOT10k. Pominięte: budynki z punktem, bliżej niż ${d.min_odl_m} m po drogach od istniejącego punktu i odrzucone w rejestrze. Kolejność: każda następna propozycja obejmuje najwięcej budynków mieszkalnych, których nie obejmują punkty ani wcześniejsze propozycje.`;
const propKoniec=d=>{const st=d.statystyka||{};return `Brak kolejnych budynków publicznych, które zwiększyłyby zasięg w gminie (kandydaci: ${st.kandydaci||0}; z punktem: ${st.z_punktem||0}; bliżej niż ${d.min_odl_m} m od punktu: ${st.za_blisko||0}; odrzucone: ${st.odrzucone||0}; bez nowych budynków w zasięgu: ${st.bez_zysku||0}).`};
let H=null; // łącze z główną aplikacją (index.html): jednostki, wspólny wybór, ograniczenie mapy, okienko
let M,GJ,PJ,WJ,PT,map,home,tt,hl=null,lyCh,lyBnd,lyCov,lyDet,lyPts,ready=null,chL={},gmB={};
const COV={},OBJ={},covLoading={};
const q=s=>document.querySelector(s);
const accC=i=>AC.find(a=>a.i==i).c,accN=i=>AC.find(a=>a.i==i).n;
const mask=()=>[...S.acc].reduce((m,a)=>m|1<<a,0);
const powN=k=>{const f=PJ.features.find(f=>f.properties.kod==k);return f?(f.properties.grodzki?f.properties.nazwa+' (miasto na prawach powiatu)':f.properties.nazwa):k};
const gmF=k=>GJ.features.find(f=>f.properties.kod==k);
const gmIn=k=>GJ.features.map(f=>f.properties.kod).filter(g=>g.startsWith(k)); // gminy jednostki (kody TERYT gmin zaczynają się od kodu powiatu i „24”)
const LEN={woj:2,pow:4,gm:7};
const uName=k=>k.length==2?'Województwo śląskie':k.length==4?powN(k):'Gmina '+gmF(k).properties.nazwa;
function share(kody){let t=0,h=0;const m=mask();kody.forEach(k=>{const g=M.gminy[k];if(!g)return;t+=g.mieszkalne;g.w_zasiegu[S.sp].forEach((c,i)=>{if(i&m)h+=c})});return{t,h,p:t?100*h/t:null}}
const zcol=p=>p==null?'transparent':ZRAMP[ZBR.findIndex(b=>p<b)<0?5:ZBR.findIndex(b=>p<b)];
function init(kod){
  if(ready)return ready;
  q('#zMap').innerHTML='';
  ready=Promise.all([jf(D+'meta.json'),jf('data/gminy.json'),jf('data/powiaty.json'),jf('data/woj.json'),jf('data/points.json')]).then(([m,g,p,w,pts])=>{
    M=m;GJ=g;PJ=p;WJ=w;PT=pts.points;
    map=L.map('zMap',{zoomSnap:.25,doubleClickZoom:false});
    map.attributionControl.setPrefix('').addAttribution('Sieć: Overture Maps · Budynki: BDOT10k GUGiK · Punkty: KG PSP');BASE.attach(map);
    map.createPane('zch').style.zIndex=405;map.createPane('zcov').style.zIndex=410;map.getPane('zcov').classList.add('zcov');
    map.createPane('zdet').style.zIndex=420;map.createPane('zbnd').style.zIndex=430;map.getPane('zbnd').style.pointerEvents='none';
    lyCh=L.layerGroup().addTo(map);lyBnd=L.layerGroup().addTo(map);lyCov=L.layerGroup().addTo(map);lyDet=L.layerGroup().addTo(map);
    lyPts=L.layerGroup().addTo(map);
    const cv=L.canvas({padding:.3});
    GJ.features.forEach(f=>gmB[f.properties.kod]=L.geoJSON(f).getBounds());
    home=H.limits(map,L.geoJSON(WJ).getBounds());
    // Tak samo jak na Mapie: kliknięcie w tło – okienko z danymi jednostki i od razu jej karta po prawej;
    // dwuklik – dodatkowo przybliżenie. Od przybliżenia DETAIL kliknięcia w tło nic nie robią, działają tylko punkty.
    tt=L.popup({className:'tt',maxWidth:300,minWidth:250,autoPan:false});
    map.on('zoomend moveend resize',()=>{if(map.hasLayer(tt))H.fitPopup(map,tt)});
    map.on('popupclose',e=>{if(e.popup===tt)hilite(null)});
    document.addEventListener('keydown',e=>{if(e.key==='Escape')map.closePopup()});
    let clickTimer=null;
    map.on('click',e=>{
      if(map.getZoom()>=DETAIL)return;
      if(clickTimer){clearTimeout(clickTimer);clickTimer=null;return}
      const ll=e.latlng;clickTimer=setTimeout(()=>{clickTimer=null;const k=unitAt(ll);if(!k){map.closePopup(tt);return}
        tt.setLatLng(ll).setContent(tip(k));map.openPopup(tt);hilite(k);H.fitPopup(map,tt);go(k,false)},250);
    });
    map.on('dblclick',e=>{
      if(clickTimer){clearTimeout(clickTimer);clickTimer=null}
      if(map.getZoom()>=DETAIL)return;
      const k=unitAt(e.latlng);if(!k)return;map.closePopup(tt);go(k,true);
    });
    PT.forEach(p=>{p.m=L.circleMarker([p[0],p[1]],{renderer:cv,radius:5,color:'#fff',weight:1.5,fillColor:accC(p[2]),fillOpacity:1,bubblingMouseEvents:false})
      .bindTooltip(()=>`${ex(p[4])}<br><span style="opacity:.75">${accN(p[2])}</span>`).on('click',()=>openPt(p))});
    // ta sama lista jednostek co „Jednostka” w Statystykach i „Zakres” w Raportach
    q('#zUnit').innerHTML=document.querySelector('#stUnit').innerHTML;
    q('#zUnit').onchange=e=>go(e.target.value,true);
    q('#zDiv').onclick=e=>{const l=e.target.dataset.l;if(!l)return;S.div=l;map.closePopup(tt);chor();ui();detail();panel()};
    q('#zSp').innerHTML=SP.map(s=>{const v=M.predkosci[s.k];return `<label><input type="radio" name="zsp" value="${s.k}" ${s.k==S.sp?'checked':''}><span class="zsw" style="background:${s.c}"></span>${s.n}<span class="r">${fm(v,1)} m/s · ${fm(v*3.6,1)} km/h<br>${fm(Math.round(v*M.czas_s))} m w ${M.czas_s/60} min</span></label>`}).join('');
    q('#zSp').onchange=e=>{S.sp=e.target.value;draw()};
    q('#zAcc').innerHTML=AC.map(a=>`<label><input type="checkbox" value="${a.i}" checked><span class="dot" style="background:${a.c}"></span>${a.n}</label>`).join('');
    q('#zAcc').onchange=e=>{const i=+e.target.value;e.target.checked?S.acc.add(i):S.acc.delete(i);draw()};
    map.on('zoomend moveend',()=>detail());
    q('#zPng').onclick=e=>BASE.run(e.currentTarget,pngZ);
    q('#zLeg').innerHTML=`<span>Udział budynków mieszkalnych w zasięgu:</span>${ZRAMP.map((c,i)=>`<span class="ramp"><i style="background:${c}"></i>${i==0?'<'+ZBR[0]:i==5?'≥'+ZBR[4]:ZBR[i-1]+'–'+ZBR[i]}%</span>`).join('')}<span>· od przybliżenia ${DETAIL} pasy zasięgów</span>`;
    q('#zNote').innerHTML=`Liczony jest sam marsz przez ${M.czas_s/60} minut, bez czasu reakcji. Start od ściany budynku z punktem, najbliższej drogi, chodnika lub ścieżki; punkt poza obrysem przypisany do budynku w promieniu 20 m, a gdy go brak, start od punktu. Dalej tylko po sieci: drogi, chodniki, ścieżki parkowe i osiedlowe (bez autostrad, dróg ekspresowych i dróg z zakazem wejścia), schody ×${fm(M.schody,1)}. Zasięg to pas ${M.pas_m} m z każdej strony osi drogi, przycięty do obrysów budynków; może wychodzić poza gminę, powiat i województwo. „Budynek mieszkalny w zasięgu” to budynek mieszkalny z BDOT10k w danej gminie, którego obrys styka się z pasem zasięgu (od dowolnego punktu, także z sąsiedniej gminy).<br>Źródła: sieć – ${ex(M.zrodla.siec)}; budynki – ${ex(M.zrodla.budynki)}. Zasięgi przeliczone dla punktów z odczytu ${pd_(M.date)}.`;
    chor();go(kod||'24',true,false);
  }).catch(e=>{q('#zMap').innerHTML=`<div class="zerr">Nie udało się wczytać danych zasięgów (${ex(e.message)}). Dane powstają w automacie „Zasięgi 5 minut”.</div>`;ready=null});
  return ready;
}
// wybór jednostki (kod TERYT: 24, powiat, gmina); fit – przybliż do niej; sync – ten sam wybór w Mapie, Statystykach i Raportach
function go(kod,fit,sync=true){
  S.kod=kod;S.obj=null;S.lvl=kod.length==2?'woj':kod.length==4?'pow':'gm';
  S.pow=kod.length>=4?kod.slice(0,4):null;S.gm=kod.length==7?kod:null;
  ui();draw(fit);
  if(sync)H.pick(kod);
}
function ui(){
  [...q('#zDiv').children].forEach(b=>b.setAttribute('aria-pressed',b.dataset.l==S.div));
  q('#zUnit').value=S.kod;
}
// kartogram wg wybranego podziału (jak na Mapie): województwo, powiaty albo gminy
function chor(){
  lyCh.clearLayers();chL={};
  const fs=S.div=='woj'?[{f:WJ,k:'24'}]:(S.div=='pow'?PJ:GJ).features.map(f=>({f,k:f.properties.kod}));
  fs.forEach(({f,k})=>chL[k]=L.geoJSON(f,{pane:'zch',interactive:false,style:{weight:S.div=='gm'?.6:1.2,color:'#8a96a3',fillOpacity:.75}}).addTo(lyCh));
}
const unitAt=ll=>H.at(LEN[S.div],ll);
function hilite(k){if(hl){hl.remove();hl=null}if(k)hl=L.geoJSON(k=='24'?WJ:k.length==4?PJ.features.find(f=>f.properties.kod==k):gmF(k),{pane:'zbnd',interactive:false,style:{color:'#f39200',weight:3.5,fill:false}}).addTo(map)}
function tip(k){
  const s=share(gmIn(k)),sp=SP.find(x=>x.k==S.sp),np=PT.filter(p=>p[3].startsWith(k)&&S.acc.has(p[2])).length;
  const u=H.unit(k),par=k.length==7?powN(k.slice(0,4)):'';
  return `<div class="th">${ex(u?u.name:uName(k))}</div><div class="tm">${ex(u?u.kind:'')}${par?' · '+ex(par):''}</div>
  <div class="tk"><div><b class="o">${fm(s.p,1)}%</b><span>budynków mieszkalnych w zasięgu</span></div><div><b>${fm(np)}</b><span>punktów</span></div></div>
  <div class="tm">${fm(s.h)} z ${fm(s.t)} budynków mieszkalnych · ${ex(sp.n.toLowerCase())} (${fm(M.predkosci[S.sp],1)} m/s)</div>
  <div class="tm">Dwuklik: przybliż</div>`;
}
function scope(){if(S.lvl=='gm'||S.lvl=='pt')return[S.gm];return gmIn(S.kod)}
function bnd(){if(S.lvl=='woj')return WJ;if(S.lvl=='pow')return PJ.features.find(f=>f.properties.kod==S.pow);return gmF(S.gm)}
function draw(fit){
  lyBnd.clearLayers();
  const b=L.geoJSON(bnd(),{pane:'zbnd',interactive:false,style:{color:isDarkZ()?'#e9eef3':'#121212',weight:2,dashArray:S.lvl=='woj'?null:'6 4',fill:false}}).addTo(lyBnd);
  if(S.lvl!='woj')L.geoJSON(WJ,{pane:'zbnd',interactive:false,style:{color:'#0b3d91',weight:1.2,opacity:.6,fill:false}}).addTo(lyBnd);
  lyDet.clearLayers();
  if(S.lvl=='pt'&&S.obj){const o=S.obj;
    [...SP].reverse().forEach(s=>L.geoJSON(o.z[s.k],{pane:'zdet',interactive:false,style:{color:s.c,weight:s.k==S.sp?1.2:.8,opacity:s.k==S.sp?1:.6,fillColor:s.c,fillOpacity:s.k==S.sp?.5:.12}}).addTo(lyDet));
    if(o.bud)L.geoJSON(o.bud,{pane:'zdet',interactive:false,style:{color:'#121212',weight:2,fillColor:'#fff',fillOpacity:.6}}).addTo(lyDet);}
  if(S.lvl=='gm'&&S.prop&&PROP[S.gm]){const d=PROP[S.gm];
    d.lista.forEach(x=>{L.geoJSON(x.z,{pane:'zdet',interactive:false,style:{color:PCOL,weight:1,fillColor:PCOL,fillOpacity:.35}}).addTo(lyDet);
      L.geoJSON(x.bud,{pane:'zdet',interactive:false,style:{color:'#121212',weight:2,fillColor:PCOL,fillOpacity:.9}}).addTo(lyDet);
      L.marker([x.lat,x.lon],{pane:'zbnd',icon:L.divIcon({className:'zpn',html:String(x.n),iconSize:[22,22]})}).bindTooltip(`${x.n}. ${ex(x.fs)}${x.ulica?', ul. '+ex(x.ulica):''}`).addTo(lyDet)})}
  if(fit){if(S.lvl=='pt'&&S.obj)map.fitBounds(L.geoJSON(S.obj.z.sprawni).getBounds(),{padding:[30,30],animate:false});else map.fitBounds(b.getBounds(),{padding:[10,10],animate:false})}
  detail(true);panel();
}
const isDarkZ=()=>{const t=document.documentElement.dataset.theme;return t?t==='dark':matchMedia('(prefers-color-scheme: dark)').matches};
// pasy zasięgów i punkty po przybliżeniu: wczytywane dla gmin widocznych na mapie
function detail(force){
  if(!map)return;const z=map.getZoom(),vb=map.getBounds().pad(.2),on=z>=DETAIL||S.lvl=='gm';
  // kartogram: przy przybliżeniu tylko obrysy, żeby było widać podkład i pasy
  // jak na Mapie: wybór jednostki nie zmienia kartogramu, wybraną jednostkę wyróżnia obrys
  const fo=z>=11?0:.75;
  Object.entries(chL).forEach(([k,l])=>l.setStyle({fillColor:zcol(share(gmIn(k)).p),fillOpacity:fo}));
  q('#zMap').classList.toggle('zdetail',on);
  lyPts.clearLayers();
  if(z>=11.5)PT.forEach(p=>{if(S.acc.has(p[2])&&vb.contains(p.m.getLatLng())){const sel=S.obj&&S.obj.pts.some(x=>x[4]==p[5]);p.m.setStyle({radius:sel?7:5,color:sel?'#121212':'#fff',weight:sel?2:1.5});p.m.addTo(lyPts)}});
  lyCov.clearLayers();
  if(!on||S.lvl=='pt')return;
  const col=SP.find(s=>s.k==S.sp).c;
  Object.entries(gmB).forEach(([k,gb])=>{if(!vb.intersects(gb)||(z<DETAIL&&k!==S.gm))return;
    if(!COV[k]){if(!covLoading[k]&&M.gminy[k]&&M.gminy[k].obiekty)covLoading[k]=jf(D+`pokrycie_${k}.json`).then(d=>{COV[k]=d;detail()}).catch(()=>{});return}
    COV[k].features.filter(f=>f.properties.g==S.sp&&S.acc.has(f.properties.a)).forEach(f=>L.geoJSON(f,{pane:'zcov',interactive:false,style:{stroke:false,fillColor:col,fillOpacity:1}}).addTo(lyCov))});
}
async function openPt(p){
  const k=p[3];
  try{if(!OBJ[k])OBJ[k]=await jf(D+`obiekty_${k}.json`)}catch(e){OBJ[k]=[]}
  const o=OBJ[k].find(o=>o.pts.some(x=>x[4]==p[5]));
  map.closePopup(tt);
  if(!o){go(k,true);q('#zStats').innerHTML=`<b>${ex(p[4])}</b><div class="zm">Ten punkt doszedł po przeliczeniu zasięgów (odczyt ${ex(M.date)}) i nie ma jeszcze zasięgu.</div>`;return}
  S.kod=S.gm=k;S.pow=k.slice(0,4);S.obj=o;S.lvl='pt';ui();draw(true);
  H.pick(k);
}
// PNG: mapa przycięta do jednostki z „Zakres” (albo do zasięgu wybranego punktu), tytuł, legenda, data
async function pngZ(){
  map.closePopup(tt);draw(true);
  await new Promise(r=>setTimeout(r,50));
  await Promise.all(Object.values(covLoading).map(p=>p.catch(()=>{})));
  await new Promise(r=>setTimeout(r,350));
  const sp=SP.find(s=>s.k==S.sp),v=M.predkosci[S.sp],min=M.czas_s/60,pt=S.lvl=='pt'&&S.obj,z=map.getZoom();
  const accTxt=S.acc.size==3?'wszystkie punkty':'punkty: '+AC.filter(a=>S.acc.has(a.i)).map(a=>a.n.toLowerCase()).join(', ');
  const crop=pt?L.geoJSON(S.obj.z.sprawni).getBounds():L.geoJSON(bnd()).getBounds();
  const it=[];
  if(pt)SP.forEach(s=>it.push({c:[s.c],t:s.n+(s.k==S.sp?' (wybrana grupa)':'')}));
  else{if(z<11){it.push({c:[],t:'Udział budynków mieszkalnych w zasięgu:'});ZRAMP.forEach((c,i)=>it.push({c:[c],t:i==0?'<'+ZBR[0]+'%':i==5?'≥'+ZBR[4]+'%':ZBR[i-1]+'–'+ZBR[i]+'%'}))}
    if(lyCov.getLayers().length)it.push({c:[sp.c],t:`Zasięg ${min} min pieszo – ${sp.n.toLowerCase()}`})}
  if(lyDet.getLayers().length&&S.prop&&!pt)it.push({c:[PCOL],t:'Propozycje nowych punktów (numer = kolejność)'});
  if(lyPts.getLayers().length)AC.filter(a=>S.acc.has(a.i)).forEach(a=>it.push({c:[a.c],t:'Punkt: '+a.n.toLowerCase()}));
  const s=share(scope()),name=pt?S.obj.pts[0][3]:uName(S.kod);
  return H&&BASE.png(map,{t:pt?`Zasięg ${min} min pieszo od punktu – ${name}`:`Zasięg ${min} min pieszo – ${name}`,
    sub:pt?`${sp.n} ${fm(v,1)} m/s · gmina ${gmF(S.gm).properties.nazwa} · zasięgi z odczytu ${pd_(M.date)}`
      :`${sp.n} ${fm(v,1)} m/s · ${accTxt} · budynki mieszkalne w zasięgu: ${fm(s.p,1)}% (${fm(s.h)} z ${fm(s.t)}) · zasięgi z odczytu ${pd_(M.date)}`,
    items:it,crop,file:`zasiegi-${BASE.slug(pt?'punkt-'+name:name)}-${S.sp}-${M.date}.png`});
}
function panel(){
  const sp=SP.find(s=>s.k==S.sp),el=q('#zStats');
  if(S.lvl=='pt'&&S.obj){const o=S.obj;q('#zH').textContent='Wybrany punkt';
    el.innerHTML=`<b>${ex(o.pts[0][3])}</b>
    <ul class="zozo">${o.pts.map(x=>`<li><span class="dot" style="background:${accC(x[2])}"></span>${ex(x[4])} · ${accN(x[2])}</li>`).join('')}</ul>
    <table><tr><td>Start</td><td>${o.start=='budynek'?'ściana budynku':'sam punkt (brak budynku w 20 m)'}</td></tr>
    <tr><td>Do najbliższej drogi lub ścieżki</td><td>${fm(o.wyj,1)} m</td></tr>
    ${SP.map(s=>`<tr><td style="color:${s.c}">${s.n}: długość tras w zasięgu</td><td>${fm(o.km[s.k],2)} km</td></tr>`).join('')}</table>
    <div class="zm">${o.pts.length>1?`W tym budynku jest ${o.pts.length} punktów, mają jeden wspólny zasięg. `:''}Mocniejszy kolor: wybrana grupa; jaśniejsze: pozostałe.</div>
    <div class="cmp"><a href="#" id="zBack">← ${ex(uName(S.gm))}</a></div>`;
    q('#zBack').onclick=e=>{e.preventDefault();go(S.gm,true)};return}
  const ks=scope(),s=share(ks),np=PT.filter(p=>ks.includes(p[3])&&S.acc.has(p[2])).length;
  q('#zH').textContent=uName(S.kod);
  let rows='';
  if(S.lvl!='gm'){const byPow=S.lvl=='woj'&&S.div!='gm';
    const r=(byPow?PJ.features.map(f=>f.properties.kod):ks).map(k=>({k,n:byPow?powN(k):gmF(k).properties.nazwa,...share(gmIn(k))})).filter(x=>x.t).sort((a,b)=>b.p-a.p);
    rows=`<div class="ztbl"><table><thead><tr><th>${byPow?'Powiat':'Gmina'}</th><th>W zasięgu</th></tr></thead><tbody>${r.map(x=>`<tr data-k="${x.k}"><td>${ex(x.n)}</td><td>${fm(x.p,1)}%</td></tr>`).join('')}</tbody></table></div>`}
  el.innerHTML=`<div class="zm">Budynki mieszkalne przy trasach ${M.czas_s/60}-minutowych · ${sp.n.toLowerCase()}</div>
  <div class="zbig">${fm(s.p,1)}%</div>
  <table><tr><td>Budynki mieszkalne w zasięgu</td><td>${fm(s.h)}</td></tr><tr><td>Budynki mieszkalne ogółem</td><td>${fm(s.t)}</td></tr><tr><td>Punkty (wg filtra dostępności)</td><td>${fm(np)}</td></tr></table>
  ${rows}<div class="zm">${S.lvl=='gm'?'Kliknij punkt na mapie, żeby zobaczyć jego zasięg dla trzech grup.':'Kliknij jednostkę na mapie lub w tabeli.'}</div>
  ${S.lvl=='gm'?`<button class="btn sm zpb" id="zPropB" aria-pressed="${S.prop}">${S.prop?'Ukryj propozycje nowych punktów':'Pokaż propozycje nowych punktów'}</button><div id="zProp"></div>`:''}`;
  if(S.lvl=='gm'){q('#zPropB').onclick=()=>{S.prop=!S.prop;if(S.prop&&S.sp!='seniorzy'){S.sp='seniorzy';q('#zSp').querySelector('[value=seniorzy]').checked=true}draw()};
    if(S.prop)loadProp(S.gm).then(d=>{const el=q('#zProp');if(!el||S.lvl!='gm')return;if(!lyDet.getLayers().length&&d)draw();el.innerHTML=propHtml(d,true);
      el.querySelectorAll('tr[data-n]').forEach(tr=>tr.onclick=e=>{if(e.target.closest('input'))return;const x=d.lista[+tr.dataset.n-1];map.fitBounds(L.geoJSON(x.z).getBounds(),{padding:[30,30],animate:false})})})}
  if(S.lvl!='woj')el.insertAdjacentHTML('beforeend','<div class="cmp"><a href="#" id="zBack">← całe województwo</a></div>');
  const bk=q('#zBack');if(bk)bk.onclick=e=>{e.preventDefault();map.closePopup(tt);go('24',true)};
  el.querySelectorAll('tr[data-k]').forEach(tr=>tr.onclick=()=>{map.closePopup(tt);go(tr.dataset.k,true)});
}
function propHtml(d,tab){
  if(!d)return `<p class="zm">Propozycje nowych punktów dla tej gminy nie są jeszcze policzone. Policzy je automat „Zasięgi 5 minut”.</p>`;
  const pc=v=>d.mieszkalne?fm(100*v/d.mieszkalne,1)+'%':'–',rej=(REJ||[]).filter(e=>e.g==d.gmina),za=d.zaakceptowane||[];
  const ul=x=>ex(x.ulica||'–');
  return `<div class="pblk" data-g="${d.gmina}">${tab?'<h3 style="margin:12px 0 4px">Propozycje nowych punktów</h3>':''}<p class="zm" style="margin:0 0 6px">${propOpis(d)}</p>
  <p style="margin:4px 0">Budynki mieszkalne w zasięgu seniorów: <b>${fm(d.przed)}</b> (${pc(d.przed)}) → po ${d.lista.length} propozycjach <b>${fm(d.po)}</b> (${pc(d.po)}) z ${fm(d.mieszkalne)}.</p>
  ${d.lista.length?`<div class="${tab?'ztbl':'rsc'}"><table class="${tab?'':'rref'}"><thead><tr><th>Nr</th><th>Budynek (BDOT10k)</th><th>Ulica</th><th>Nowe b. mieszk.</th><th>Narastająco</th><th>Status</th></tr></thead><tbody>${d.lista.map(x=>`<tr data-n="${x.n}"><td><input type="checkbox" class="pck noprint edo" data-n="${x.n}" aria-label="Zaznacz propozycję ${x.n} do odrzucenia">${x.n}</td><td>${ex(x.fs)}</td><td>${ul(x)}</td><td>+${fm(x.nowe)}</td><td>${pc(x.po)}</td><td>${rej.some(e=>e.id==x.id)?'odrzucona, czeka na przeliczenie':'propozycja'}</td></tr>`).join('')}</tbody></table></div>
  <div class="pbar noprint edo"><input class="pnote" maxlength="300" placeholder="Uzasadnienie (wymagane), np. budynek bez piwnicy" aria-label="Uzasadnienie odrzucenia"><button class="btn sm podrz" disabled>Odrzuć zaznaczone</button><p class="zm pmsg" role="status" style="flex-basis:100%;margin:0"></p></div>`:''}
  ${d.wyczerpane?`<p class="zm"><b>${propKoniec(d)}</b></p>`:''}
  ${za.length?`<h4 style="margin:12px 0 4px">Zaakceptowane (${za.length})</h4><p class="zm" style="margin:0 0 4px">W budynku z propozycji pojawił się punkt w danych z dane.gov.pl.</p>
  <div class="${tab?'ztbl':'rsc'}"><table class="${tab?'':'rref'}"><thead><tr><th>Budynek</th><th>Ulica</th><th>Zaproponowano</th><th>Punkt w danych</th><th>Status</th></tr></thead><tbody>${za.map(x=>`<tr><td>${ex(x.fs)}</td><td>${ul(x)}</td><td>${pd_(x.od)}</td><td>${pd_(x.data)}</td><td>zaakceptowana</td></tr>`).join('')}</tbody></table></div>`:''}
  ${rej.length?`<details class="pdet noprint"><summary>Odrzucone (${rej.length})</summary><p class="zm" style="margin:0 0 4px">Te budynki nie są proponowane. <span class="edo">„Cofnij” przywraca budynek do kandydatów.</span></p>
  <div class="ztbl"><table><thead><tr><th>Nr</th><th>Budynek</th><th>Ulica</th><th>Odrzucono</th><th>Uzasadnienie</th><th class="edo"></th></tr></thead><tbody>${rej.map(e=>`<tr><td>${e.nr}</td><td>${ex(e.fs||e.id)}</td><td>${ul(e)}</td><td>${pd_(e.data)}</td><td>${ex(e.uwaga)}</td><td class="edo"><button class="btn sm pcof" data-nr="${e.nr}">Cofnij</button></td></tr>`).join('')}</tbody></table></div><p class="zm pmsg2" role="status"></p></details>`:''}
  <p class="zm">Propozycje to budynki do sprawdzenia w terenie, a nie gotowe punkty: BDOT10k nie mówi o piwnicach, konstrukcji ani dostępności budynku. Stan na odczyt ${ex(d.date)}.</p></div>`;
}
// odrzucenie i cofnięcie: zgłoszenie (issue) na GitHubie, które zapisuje automat (jak weryfikacja w raporcie błędów)
function pUpd(b){const n=b.querySelectorAll('.pck:checked').length,go=b.querySelector('.podrz');if(!go)return;
  go.disabled=!(n&&b.querySelector('.pnote').value.trim());go.textContent=`Odrzuć zaznaczone${n?` (${n})`:''}`}
document.addEventListener('change',e=>{if(e.target.matches('.pblk .pck'))pUpd(e.target.closest('.pblk'))});
document.addEventListener('input',e=>{if(e.target.matches('.pblk .pnote'))pUpd(e.target.closest('.pblk'))});
document.addEventListener('click',e=>{
  const b=e.target.closest('.pblk');if(!b||!H)return;const d=PROP[b.dataset.g];
  if(e.target.closest('.podrz')&&d){
    const ns=[...b.querySelectorAll('.pck:checked')].map(c=>+c.dataset.n),note=b.querySelector('.pnote').value.trim();if(!ns.length||!note)return;
    const poz=d.lista.filter(x=>ns.includes(x.n)).map(x=>({id:x.id,g:d.gmina,fs:x.fs,kat:x.kat,ulica:x.ulica,lat:x.lat,lon:x.lon}));
    H.issue(`Propozycje: odrzucenie ${poz.length} propozycji w gminie ${d.nazwa}`,
      `Odrzucenie propozycji nowych punktów (gmina ${d.nazwa}).\n\nUzasadnienie: ${note}\n\n${poz.map(p=>`- ${p.fs}, ${p.ulica||'bez ulicy'}`).join('\n')}`,
      {akcja:'odrzuc',uwaga:note,pozycje:poz},b.querySelector('.pmsg'),'kilkunastu minutach (automat przelicza propozycje gminy)');
  }
  const c=e.target.closest('.pcof');
  if(c){const n=+c.dataset.nr;H.issue(`Propozycje: cofnięcie odrzucenia nr ${n}`,`Cofnięcie odrzucenia nr ${n}. Budynek wróci do kandydatów na nowe punkty.`,{akcja:'cofnij',nr:[n]},b.querySelector('.pmsg2'),'kilkunastu minutach (automat przelicza propozycje gminy)')}
});
function propRows(d){
  if(!d)return null;const rej=(REJ||[]).filter(e=>e.g==d.gmina);
  return [['Nr','Budynek (BDOT10k)','Kategoria','Ulica','Szer.','Dług.','Id BDOT10k','Nowe budynki mieszkalne','Narastająco','Status','Data','Uzasadnienie'],
    ...d.lista.map(x=>[x.n,x.fs,x.kat,x.ulica,x.lat,x.lon,x.id,x.nowe,x.po,'propozycja',x.od||'','']),
    ...(d.zaakceptowane||[]).map(x=>['',x.fs,x.kat,x.ulica,x.lat,x.lon,x.id,'','','zaakceptowana',x.data||'','']),
    ...rej.map(e=>['',e.fs,e.kat,e.ulica,e.lat,e.lon,e.id,'','','odrzucona',e.data||'',e.uwaga||''])];
}
return{link:h=>H=h,loadProp,propHtml,propRows,show(kod){const first=!ready;init(kod).then(()=>{if(!map)return;map.invalidateSize();
  // ta sama jednostka co w pozostałych zakładkach (widok punktu zostaje, jeśli punkt leży w tej gminie)
  if(!first&&kod&&kod!==S.kod){map.closePopup(tt);go(kod,true,false)}})}};
})();
