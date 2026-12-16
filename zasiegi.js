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
const S={lvl:'woj',pow:null,gm:null,sp:'sprawni',acc:new Set([0,1,2]),obj:null,prop:false};
const PROP={},PCOL='#e8590c';
// propozycje nowych punktów (scripts/zasiegi/propozycje.py); null, gdy dla gminy ich nie policzono
const loadProp=k=>PROP[k]!==undefined?Promise.resolve(PROP[k]):jf(D+`propozycje_${k}.json`).then(d=>PROP[k]=d,()=>PROP[k]=null);
const propOpis=d=>`Liczone dla seniorów: ${fm(d.v,1)} m/s (${fm(d.v*3.6,1)} km/h), ${d.czas_s/60} min, ${fm(Math.round(d.v*d.czas_s))} m. Kandydaci: szkoły, przedszkola, urzędy, straż pożarna, przychodnie, szpitale, ośrodki pomocy społecznej, hale sportowe, domy kultury, biblioteki i kościoły z BDOT10k. Pominięte: budynki z punktem, bliżej niż ${d.min_odl_m} m po drogach od istniejącego punktu i odrzucone. Kolejność: każda następna propozycja obejmuje najwięcej budynków mieszkalnych, których nie obejmują punkty ani wcześniejsze propozycje.`;
const propKoniec=d=>{const st=d.statystyka||{};return `Brak kolejnych budynków publicznych, które zwiększyłyby zasięg w gminie (kandydaci: ${st.kandydaci||0}; z punktem: ${st.z_punktem||0}; bliżej niż ${d.min_odl_m} m od punktu: ${st.za_blisko||0}; odrzucone: ${st.odrzucone||0}; bez nowych budynków w zasięgu: ${st.bez_zysku||0}).`};
let M,GJ,PJ,WJ,PT,map,lyCh,lyBnd,lyCov,lyDet,lyPts,ready=null,gmLayer={};
const COV={},OBJ={},covLoading={};
const q=s=>document.querySelector(s);
const accC=i=>AC.find(a=>a.i==i).c,accN=i=>AC.find(a=>a.i==i).n;
const mask=()=>[...S.acc].reduce((m,a)=>m|1<<a,0);
const powN=k=>{const f=PJ.features.find(f=>f.properties.kod==k);return f?(f.properties.grodzki?f.properties.nazwa+' (miasto na prawach powiatu)':f.properties.nazwa):k};
const gmF=k=>GJ.features.find(f=>f.properties.kod==k);
function share(kody){let t=0,h=0;const m=mask();kody.forEach(k=>{const g=M.gminy[k];if(!g)return;t+=g.mieszkalne;g.w_zasiegu[S.sp].forEach((c,i)=>{if(i&m)h+=c})});return{t,h,p:t?100*h/t:null}}
const zcol=p=>p==null?'transparent':ZRAMP[ZBR.findIndex(b=>p<b)<0?5:ZBR.findIndex(b=>p<b)];
function init(){
  if(ready)return ready;
  q('#zMap').innerHTML='';
  ready=Promise.all([jf(D+'meta.json'),jf('data/gminy.json'),jf('data/powiaty.json'),jf('data/woj.json'),jf('data/points.json')]).then(([m,g,p,w,pts])=>{
    M=m;GJ=g;PJ=p;WJ=w;PT=pts.points;
    map=L.map('zMap',{zoomSnap:.5});
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:19,attribution:'© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> · Overture Maps · BDOT10k GUGiK'}).addTo(map);
    map.createPane('zch').style.zIndex=405;map.createPane('zcov').style.zIndex=410;map.getPane('zcov').classList.add('zcov');
    map.createPane('zdet').style.zIndex=420;map.createPane('zbnd').style.zIndex=430;map.getPane('zbnd').style.pointerEvents='none';
    lyCh=L.layerGroup().addTo(map);lyBnd=L.layerGroup().addTo(map);lyCov=L.layerGroup().addTo(map);lyDet=L.layerGroup().addTo(map);
    lyPts=L.layerGroup().addTo(map);
    const cv=L.canvas({padding:.3});
    // kartogram gmin (klik = widok gminy)
    GJ.features.forEach(f=>{const k=f.properties.kod;gmLayer[k]=L.geoJSON(f,{pane:'zch',style:{weight:.6,color:'#8a96a3',fillOpacity:.75}})
      .on('click',()=>{if(map.getZoom()<DETAIL){S.gm=k;S.pow=k.slice(0,4);S.obj=null;S.lvl='gm';ui();draw(true)}})
      .bindTooltip(()=>{const s=share([k]);return `<b>${ex(f.properties.nazwa)}</b><br>${fm(s.p,1)}% budynków mieszkalnych w zasięgu<br><span style="opacity:.75">${fm(s.h)} z ${fm(s.t)} · ${M.gminy[k]?M.gminy[k].punkty:0} pkt</span>`},{sticky:true}).addTo(lyCh)});
    PT.forEach(p=>{p.m=L.circleMarker([p[0],p[1]],{renderer:cv,radius:5,color:'#fff',weight:1.5,fillColor:accC(p[2]),fillOpacity:1})
      .bindTooltip(()=>`${ex(p[4])}<br><span style="opacity:.75">${accN(p[2])}</span>`).on('click',()=>openPt(p))});
    const pows=PJ.features.map(f=>f.properties.kod).sort((a,b)=>powN(a).localeCompare(powN(b),'pl'));
    q('#zPow').innerHTML=pows.map(k=>`<option value="${k}">${ex(powN(k))}</option>`).join('');
    S.pow=pows[0];fillGm();
    q('#zSp').innerHTML=SP.map(s=>{const v=M.predkosci[s.k];return `<label><input type="radio" name="zsp" value="${s.k}" ${s.k==S.sp?'checked':''}><span class="zsw" style="background:${s.c}"></span>${s.n}<span class="r">${fm(v,1)} m/s · ${fm(v*3.6,1)} km/h<br>${fm(Math.round(v*M.czas_s))} m w ${M.czas_s/60} min</span></label>`}).join('');
    q('#zSp').onchange=e=>{S.sp=e.target.value;draw()};
    q('#zAcc').innerHTML=AC.map(a=>`<label><input type="checkbox" value="${a.i}" checked><span class="dot" style="background:${a.c}"></span>${a.n}</label>`).join('');
    q('#zAcc').onchange=e=>{const i=+e.target.value;e.target.checked?S.acc.add(i):S.acc.delete(i);draw()};
    q('#zLvl').onclick=e=>{const l=e.target.dataset.l;if(!l||e.target.disabled)return;if(l!='pt')S.obj=null;S.lvl=l;ui();draw(true)};
    q('#zPow').onchange=e=>{S.pow=e.target.value;fillGm();S.obj=null;S.lvl='pow';ui();draw(true)};
    q('#zGm').onchange=e=>{S.gm=e.target.value;S.obj=null;S.lvl='gm';ui();draw(true)};
    map.on('zoomend moveend',()=>detail());
    q('#zLeg').innerHTML=`<span>Udział budynków mieszkalnych w zasięgu:</span>${ZRAMP.map((c,i)=>`<span class="ramp"><i style="background:${c}"></i>${i==0?'<'+ZBR[0]:i==5?'≥'+ZBR[4]:ZBR[i-1]+'–'+ZBR[i]}%</span>`).join('')}<span>· od przybliżenia ${DETAIL} pasy zasięgów</span>`;
    q('#zNote').innerHTML=`Liczony jest sam marsz przez ${M.czas_s/60} minut, bez czasu reakcji. Start od ściany budynku z punktem, najbliższej drogi, chodnika lub ścieżki; punkt poza obrysem przypisany do budynku w promieniu 20 m, a gdy go brak, start od punktu. Dalej tylko po sieci: drogi, chodniki, ścieżki parkowe i osiedlowe (bez autostrad, dróg ekspresowych i dróg z zakazem wejścia), schody ×${fm(M.schody,1)}. Zasięg to pas ${M.pas_m} m z każdej strony osi drogi, przycięty do obrysów budynków; może wychodzić poza gminę, powiat i województwo. „Budynek mieszkalny w zasięgu” to budynek mieszkalny z BDOT10k w danej gminie, którego obrys styka się z pasem zasięgu (od dowolnego punktu, także z sąsiedniej gminy).<br>Źródła: sieć – ${ex(M.zrodla.siec)}; budynki – ${ex(M.zrodla.budynki)}. Zasięgi przeliczone dla punktów z odczytu ${typeof pd=='function'?pd(M.date):M.date}.`;
    ui();draw(true);
  }).catch(e=>{q('#zMap').innerHTML=`<div class="zerr">Nie udało się wczytać danych zasięgów (${ex(e.message)}). Dane powstają w automacie „Zasięgi 5 minut”.</div>`;ready=null});
  return ready;
}
function fillGm(){const ks=GJ.features.map(f=>f.properties.kod).filter(k=>k.startsWith(S.pow)).sort((a,b)=>gmF(a).properties.nazwa.localeCompare(gmF(b).properties.nazwa,'pl'));
  q('#zGm').innerHTML=ks.map(k=>`<option value="${k}">${ex(gmF(k).properties.nazwa)}</option>`).join('');S.gm=ks[0]}
function ui(){
  [...q('#zLvl').children].forEach(b=>{b.setAttribute('aria-pressed',b.dataset.l==S.lvl);if(b.dataset.l=='pt')b.disabled=!S.obj});
  q('#zPow').hidden=S.lvl=='woj';q('#zGm').hidden=!(S.lvl=='gm'||S.lvl=='pt');
  if(S.pow)q('#zPow').value=S.pow;if(S.gm)q('#zGm').value=S.gm;
}
function scope(){const ks=GJ.features.map(f=>f.properties.kod);if(S.lvl=='woj')return ks;if(S.lvl=='pow')return ks.filter(k=>k.startsWith(S.pow));return[S.gm]}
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
  const sc=new Set(scope()),fo=z>=11||S.lvl=='gm'||S.lvl=='pt'?0:1;
  Object.entries(gmLayer).forEach(([k,l])=>{const s=share([k]);l.setStyle({fillColor:zcol(s.p),fillOpacity:fo*(sc.has(k)?.75:.25),opacity:sc.has(k)?1:.4})});
  q('#zMap').classList.toggle('zdetail',on);
  lyPts.clearLayers();
  if(z>=11.5)PT.forEach(p=>{if(S.acc.has(p[2])&&vb.contains(p.m.getLatLng())){const sel=S.obj&&S.obj.pts.some(x=>x[4]==p[5]);p.m.setStyle({radius:sel?7:5,color:sel?'#121212':'#fff',weight:sel?2:1.5});p.m.addTo(lyPts)}});
  lyCov.clearLayers();
  if(!on||S.lvl=='pt')return;
  const col=SP.find(s=>s.k==S.sp).c;
  Object.entries(gmLayer).forEach(([k,l])=>{if(!vb.intersects(l.getBounds())||(z<DETAIL&&k!==S.gm))return;
    if(!COV[k]){if(!covLoading[k]&&M.gminy[k]&&M.gminy[k].obiekty)covLoading[k]=jf(D+`pokrycie_${k}.json`).then(d=>{COV[k]=d;detail()}).catch(()=>{});return}
    COV[k].features.filter(f=>f.properties.g==S.sp&&S.acc.has(f.properties.a)).forEach(f=>L.geoJSON(f,{pane:'zcov',interactive:false,style:{stroke:false,fillColor:col,fillOpacity:1}}).addTo(lyCov))});
}
async function openPt(p){
  const k=p[3];
  try{if(!OBJ[k])OBJ[k]=await jf(D+`obiekty_${k}.json`)}catch(e){OBJ[k]=[]}
  const o=OBJ[k].find(o=>o.pts.some(x=>x[4]==p[5]));
  S.gm=k;S.pow=k.slice(0,4);fillGm();S.gm=k;
  if(!o){S.obj=null;S.lvl='gm';ui();draw(true);q('#zStats').innerHTML=`<b>${ex(p[4])}</b><div class="zm">Ten punkt doszedł po przeliczeniu zasięgów (odczyt ${ex(M.date)}) i nie ma jeszcze zasięgu.</div>`;return}
  S.obj=o;S.lvl='pt';ui();draw(true);
}
function panel(){
  const sp=SP.find(s=>s.k==S.sp),el=q('#zStats');
  if(S.lvl=='pt'&&S.obj){const o=S.obj;q('#zH').textContent='Wybrany punkt';
    el.innerHTML=`<b>${ex(o.pts[0][3])}</b>
    <ul class="zozo">${o.pts.map(x=>`<li><span class="dot" style="background:${accC(x[2])}"></span>${ex(x[4])} · ${accN(x[2])}</li>`).join('')}</ul>
    <table><tr><td>Start</td><td>${o.start=='budynek'?'ściana budynku':'sam punkt (brak budynku w 20 m)'}</td></tr>
    <tr><td>Do najbliższej drogi lub ścieżki</td><td>${fm(o.wyj,1)} m</td></tr>
    ${SP.map(s=>`<tr><td style="color:${s.c}">${s.n}: długość tras w zasięgu</td><td>${fm(o.km[s.k],2)} km</td></tr>`).join('')}</table>
    <div class="zm">${o.pts.length>1?`W tym budynku jest ${o.pts.length} punktów, mają jeden wspólny zasięg. `:''}Mocniejszy kolor: wybrana grupa; jaśniejsze: pozostałe.</div>`;return}
  const ks=scope(),s=share(ks),np=PT.filter(p=>ks.includes(p[3])&&S.acc.has(p[2])).length;
  q('#zH').textContent=S.lvl=='woj'?'Województwo śląskie':S.lvl=='pow'?powN(S.pow):'Gmina '+gmF(S.gm).properties.nazwa;
  let rows='';
  if(S.lvl!='gm'){const r=ks.map(k=>({k,n:gmF(k).properties.nazwa,...share([k])})).filter(x=>x.t).sort((a,b)=>b.p-a.p);
    rows=`<div class="ztbl"><table><thead><tr><th>Gmina</th><th>W zasięgu</th></tr></thead><tbody>${r.map(x=>`<tr data-k="${x.k}"><td>${ex(x.n)}</td><td>${fm(x.p,1)}%</td></tr>`).join('')}</tbody></table></div>`}
  el.innerHTML=`<div class="zm">Budynki mieszkalne przy trasach ${M.czas_s/60}-minutowych · ${sp.n.toLowerCase()}</div>
  <div class="zbig">${fm(s.p,1)}%</div>
  <table><tr><td>Budynki mieszkalne w zasięgu</td><td>${fm(s.h)}</td></tr><tr><td>Budynki mieszkalne ogółem</td><td>${fm(s.t)}</td></tr><tr><td>Punkty (wg filtra dostępności)</td><td>${fm(np)}</td></tr></table>
  ${rows}<div class="zm">${S.lvl=='gm'?'Kliknij punkt na mapie, żeby zobaczyć jego zasięg dla trzech grup.':'Kliknij gminę na mapie lub w tabeli.'}</div>
  ${S.lvl=='gm'?`<button class="btn sm zpb" id="zPropB" aria-pressed="${S.prop}">${S.prop?'Ukryj propozycje nowych punktów':'Pokaż propozycje nowych punktów'}</button><div id="zProp"></div>`:''}`;
  if(S.lvl=='gm'){q('#zPropB').onclick=()=>{S.prop=!S.prop;if(S.prop&&S.sp!='seniorzy'){S.sp='seniorzy';q('#zSp').querySelector('[value=seniorzy]').checked=true}draw()};
    if(S.prop)loadProp(S.gm).then(d=>{const el=q('#zProp');if(!el||S.lvl!='gm')return;if(!lyDet.getLayers().length&&d)draw();el.innerHTML=propHtml(d,true);
      el.querySelectorAll('tr[data-n]').forEach(tr=>tr.onclick=()=>{const x=d.lista[+tr.dataset.n-1];map.fitBounds(L.geoJSON(x.z).getBounds(),{padding:[30,30],animate:false})})})}
  el.querySelectorAll('tr[data-k]').forEach(tr=>tr.onclick=()=>{S.gm=tr.dataset.k;S.pow=S.gm.slice(0,4);fillGm();S.gm=tr.dataset.k;S.lvl='gm';S.obj=null;ui();draw(true)});
}
function propHtml(d,tab){
  if(!d)return `<p class="zm">Propozycje nowych punktów są na razie policzone tylko dla gmin pilotażu: Gliwice, Knurów, Cieszyn, Bobrowniki.</p>`;
  const pc=v=>d.mieszkalne?fm(100*v/d.mieszkalne,1)+'%':'–';
  return `${tab?'<h3 style="margin:12px 0 4px">Propozycje nowych punktów</h3>':''}<p class="zm" style="margin:0 0 6px">${propOpis(d)}</p>
  <p style="margin:4px 0">Budynki mieszkalne w zasięgu seniorów: <b>${fm(d.przed)}</b> (${pc(d.przed)}) → po ${d.lista.length} propozycjach <b>${fm(d.po)}</b> (${pc(d.po)}) z ${fm(d.mieszkalne)}.</p>
  ${d.lista.length?`<div class="${tab?'ztbl':'rsc'}"><table class="${tab?'':'rref'}"><thead><tr><th>Nr</th><th>Budynek (BDOT10k)</th><th>Ulica</th><th>Nowe b. mieszk.</th><th>Narastająco</th><th>Status</th></tr></thead><tbody>${d.lista.map(x=>`<tr data-n="${x.n}"><td>${x.n}</td><td>${ex(x.fs)}</td><td>${ex(x.ulica||'–')}</td><td>+${fm(x.nowe)}</td><td>${pc(x.po)}</td><td>propozycja</td></tr>`).join('')}</tbody></table></div>`:''}
  ${d.wyczerpane?`<p class="zm"><b>${propKoniec(d)}</b></p>`:''}
  <p class="zm">Propozycje to budynki do sprawdzenia w terenie, a nie gotowe punkty: BDOT10k nie mówi o piwnicach, konstrukcji ani dostępności budynku. Stan na odczyt ${ex(d.date)}.</p>`;
}
return{loadProp,propHtml,propRows:d=>d?[['Nr','Budynek (BDOT10k)','Kategoria','Ulica','Szer.','Dług.','Id BDOT10k','Nowe budynki mieszkalne','Narastająco','Status'],...d.lista.map(x=>[x.n,x.fs,x.kat,x.ulica,x.lat,x.lon,x.id,x.nowe,x.po,'propozycja'])]:null,show(){init().then(()=>{if(map){map.invalidateSize();}})}};
})();
