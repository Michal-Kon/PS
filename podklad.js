// ---------- podkłady map (Mapa i Zasięgi) i zapis mapy do PNG ----------
// BASE.attach(map) – dodaje do mapy wybór podkładu (wspólny dla obu zakładek, zapamiętany w przeglądarce).
// BASE.png(map,opcje) – zapisuje mapę do PNG: tytuł, mapa w podwójnej rozdzielczości, legenda, źródła.
const BASE=(()=>{
const OSM='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>';
const ORTO='https://mapy.geoportal.gov.pl/wss/service/PZGIK/ORTO/WMS/StandardResolution';
const DEF=[
  {k:'none',n:'Bez podkładu'},
  {k:'osm',n:'OpenStreetMap',url:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',max:19,a:OSM},
  // jasny szary: te same kafelki OpenStreetMap, odbarwione w przeglądarce (CARTO wymaga już klucza API)
  {k:'jasny',n:'Jasny szary',url:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',max:19,a:OSM,gray:true},
  {k:'orto',n:'Ortofotomapa (Geoportal)',wms:ORTO,lay:'Raster',max:20,a:'Ortofotomapa © <a href="https://www.geoportal.gov.pl">GUGiK</a>'}];
const KEY='ps-podklad';
let cur='osm';try{const v=localStorage.getItem(KEY);if(DEF.some(d=>d.k===v))cur=v}catch(e){}
const maps=[];
const mkLayer=d=>d.wms?L.tileLayer.wms(d.wms,{layers:d.lay,format:'image/jpeg',version:'1.3.0',maxZoom:d.max,attribution:d.a})
  :d.url?L.tileLayer(d.url,{maxZoom:d.max,subdomains:d.sub||'abc',attribution:d.a}):null;
function apply(m){
  if(m._bmL){m.removeLayer(m._bmL);m._bmL=null}
  const d=DEF.find(x=>x.k===cur),l=mkLayer(d);
  if(l){l.addTo(m);m._bmL=l}
  DEF.forEach(x=>m.getContainer().classList.toggle('bm-'+x.k,x.k===cur));
  const r=m._bmBox&&m._bmBox.querySelector(`input[value="${cur}"]`);if(r)r.checked=true;
}
function set(k){cur=k;try{localStorage.setItem(KEY,k)}catch(e){}maps.forEach(apply)}
const Ctl=L.Control.extend({options:{position:'topright'},onAdd(m){
  const d=L.DomUtil.create('div','leaflet-bar bmctl');
  const b=L.DomUtil.create('a','bmbtn',d);b.href='#';b.setAttribute('role','button');b.title='Podkład mapy';b.setAttribute('aria-label','Podkład mapy');b.setAttribute('aria-expanded','false');
  b.innerHTML='<svg viewBox="0 0 20 20" width="18" height="18" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M10 2.5 18 6.5 10 10.5 2 6.5Z"/><path d="M2 10l8 4 8-4M2 13.5l8 4 8-4"/></svg>';
  const box=L.DomUtil.create('div','bmbox',d);box.hidden=true;box.setAttribute('role','radiogroup');box.setAttribute('aria-label','Podkład mapy');
  const nm='bm'+maps.length;
  box.innerHTML='<div class="bmh">Podkład mapy</div>'+DEF.map(x=>`<label><input type="radio" name="${nm}" value="${x.k}"${x.k===cur?' checked':''}> ${x.n}</label>`).join('');
  L.DomEvent.disableClickPropagation(d);L.DomEvent.disableScrollPropagation(d);
  const tog=o=>{box.hidden=!o;b.setAttribute('aria-expanded',String(o))};
  L.DomEvent.on(b,'click',e=>{L.DomEvent.preventDefault(e);tog(box.hidden)});
  box.addEventListener('change',e=>{if(e.target.name===nm)set(e.target.value)});
  document.addEventListener('click',e=>{if(!d.contains(e.target))tog(false)});
  document.addEventListener('keydown',e=>{if(e.key==='Escape')tog(false)});
  m._bmBox=box;return d}});
function attach(m){maps.push(m);new Ctl().addTo(m);apply(m)}

// ---------- PNG ----------
const S=2,PAD=28;
const loadImg=src=>new Promise(ok=>{const i=new Image();i.crossOrigin='anonymous';const t=setTimeout(()=>ok(null),15000);
  i.onload=()=>{clearTimeout(t);ok(i)};i.onerror=()=>{clearTimeout(t);ok(null)};i.src=src});
// podkład pobierany od nowa w podwójnej rozdzielczości (kafelki o jeden poziom bliżej), żeby był ostry
async function drawBase(x,m,c0,w,h){
  const d=DEF.find(q=>q.k===cur);if(!d.url&&!d.wms)return true;
  if(d.wms){const crs=m.options.crs,a=crs.project(m.containerPointToLatLng(c0)),b=crs.project(m.containerPointToLatLng(c0.add([w,h])));
    const W=Math.round(w*S),H=Math.round(h*S),k=Math.min(1,4096/Math.max(W,H));
    const u=`${d.wms}?SERVICE=WMS&REQUEST=GetMap&VERSION=1.3.0&LAYERS=${d.lay}&STYLES=&FORMAT=image/jpeg&CRS=EPSG:3857&BBOX=${a.x},${b.y},${b.x},${a.y}&WIDTH=${Math.round(W*k)}&HEIGHT=${Math.round(H*k)}`;
    const i=await loadImg(u);if(!i)return false;x.drawImage(i,0,0,W,H);return true}
  const Z=m.getZoom()+Math.log2(S),tz=Math.min(d.max,Math.ceil(Z-.01)),k=Math.pow(2,tz-Z);
  const tl=m.project(m.containerPointToLatLng(c0),Z),W=w*S,H=h*S,n=Math.pow(2,tz);
  const x0=Math.floor(tl.x*k/256),x1=Math.floor((tl.x+W)*k/256),y0=Math.floor(tl.y*k/256),y1=Math.floor((tl.y+H)*k/256);
  const jobs=[];let i=0;
  for(let tx=x0;tx<=x1;tx++)for(let ty=y0;ty<=y1;ty++){if(ty<0||ty>=n)continue;const xx=((tx%n)+n)%n,s=d.sub?d.sub[(i++)%d.sub.length]:'';
    const u=L.Util.template(d.url,{s,z:tz,x:xx,y:ty,r:''});
    jobs.push(loadImg(u).then(im=>{if(im)x.drawImage(im,tx*256/k-tl.x,ty*256/k-tl.y,256/k+.5,256/k+.5);return !!im}))}
  const r=await Promise.all(jobs);
  if(d.gray){const im=x.getImageData(0,0,x.canvas.width,x.canvas.height),p=im.data; // jak filtr CSS .bm-jasny
    for(let j=0;j<p.length;j+=4){let v=.299*p[j]+.587*p[j+1]+.114*p[j+2];v=Math.min(255,((v-128)*.8+128)*1.08);p[j]=p[j+1]=p[j+2]=v}
    x.putImageData(im,0,0)}
  return r.some(Boolean)||!r.length;
}
const svgImg=(el,w,h)=>{const c=el.cloneNode(true);c.setAttribute('width',w);c.setAttribute('height',h);c.setAttribute('xmlns','http://www.w3.org/2000/svg');c.style.transform='';
  const u=URL.createObjectURL(new Blob([new XMLSerializer().serializeToString(c)],{type:'image/svg+xml'}));
  return new Promise(ok=>{const i=new Image();i.onload=()=>{URL.revokeObjectURL(u);ok(i)};i.onerror=()=>{URL.revokeObjectURL(u);ok(null)};i.src=u})};
const opac=(el,stop)=>{let o=1;for(let e=el;e&&e!==stop;e=e.parentElement)o*=+getComputedStyle(e).opacity;return o};
// warstwy wektorowe, punkty i znaczniki: tak jak są na ekranie, w kolejności warstw mapy (bez okienek i dymków)
async function drawOver(x,m,c0,w,h){
  const root=m.getContainer(),cr=root.getBoundingClientRect(),skip=[m.getPane('tilePane'),m.getPane('popupPane'),m.getPane('tooltipPane')];
  const paneZ=el=>{const p=el.closest('.leaflet-pane:not(.leaflet-map-pane)');return p?+getComputedStyle(p).zIndex||0:0};
  const els=[...m.getPane('mapPane').querySelectorAll('canvas,svg,.leaflet-marker-icon')].filter(e=>!skip.some(p=>p.contains(e))&&!e.parentElement.closest('svg'))
    .map((e,i)=>({e,i,z:paneZ(e)})).sort((a,b)=>a.z-b.z||a.i-b.i);
  for(const {e} of els){const r=e.getBoundingClientRect();if(!r.width||!r.height)continue;
    const px=(r.left-cr.left-c0.x)*S,py=(r.top-cr.top-c0.y)*S;x.save();x.globalAlpha=opac(e,root);
    if(e.tagName==='CANVAS')x.drawImage(e,px,py,r.width*S,r.height*S);
    else if(e.tagName.toLowerCase()==='svg'){const i=await svgImg(e,r.width,r.height);if(i)x.drawImage(i,px,py,r.width*S,r.height*S)}
    else{const cs=getComputedStyle(e),rr=r.width/2*S;x.beginPath();x.arc(px+rr,py+r.height/2*S,rr,0,7);x.fillStyle=cs.backgroundColor;x.fill();
      const bw=parseFloat(cs.borderTopWidth)||0;if(bw){x.lineWidth=bw*S;x.strokeStyle=cs.borderTopColor;x.stroke()}
      if(e.textContent){x.fillStyle=cs.color;x.font=`${cs.fontWeight} ${parseFloat(cs.fontSize)*S}px Inter, sans-serif`;x.textAlign='center';x.textBaseline='middle';x.fillText(e.textContent,px+rr,py+r.height/2*S+S)}}
    x.restore()}
}
// legenda z elementu strony: kolorowe kwadraciki (i, .dot) i tekst
function legItems(el,keep){return el?[...el.children].filter(c=>!keep||keep(c)).map(c=>({c:(c.matches('i,.dot')?[c]:[...c.querySelectorAll('i,.dot')]).map(s=>getComputedStyle(s).backgroundColor),t:c.textContent.trim()})).filter(i=>i.t||i.c.length):[]}
function wrap(x,t,w){const out=[];let l='';t.split(' ').forEach(s=>{const n=l?l+' '+s:s;if(x.measureText(n).width>w&&l){out.push(l);l=s}else l=n});if(l)out.push(l);return out}
const slug=s=>s.toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'').replace(/ł/g,'l').replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
// opcje: t – tytuł, sub – podtytuł, leg – element legendy, legKeep – filtr pozycji legendy, items – gotowa legenda [{c:[kolory],t}], crop – granice (LatLngBounds) do przycięcia, file – nazwa pliku
async function png(m,o){
  if(document.fonts&&document.fonts.ready)await document.fonts.ready;
  const sz=m.getSize();let c0=L.point(0,0),w=sz.x,h=sz.y;
  if(o.crop){const a=m.latLngToContainerPoint(o.crop.getNorthWest()),b=m.latLngToContainerPoint(o.crop.getSouthEast());
    const x0=Math.max(0,Math.floor(a.x-12)),y0=Math.max(0,Math.floor(a.y-12)),x1=Math.min(sz.x,Math.ceil(b.x+12)),y1=Math.min(sz.y,Math.ceil(b.y+12));
    if(x1-x0>50&&y1-y0>50){c0=L.point(x0,y0);w=x1-x0;h=y1-y0}}
  const mc=document.createElement('canvas');mc.width=w*S;mc.height=h*S;const mx=mc.getContext('2d');
  mx.fillStyle='#ffffff';mx.fillRect(0,0,mc.width,mc.height);
  const okBase=await drawBase(mx,m,c0,w,h);
  await drawOver(mx,m,c0,w,h);
  // układ strony
  const W=Math.max(w+2*PAD,640),me=document.createElement('canvas').getContext('2d');
  me.font='12px Inter, sans-serif';
  const leg=o.items||legItems(o.leg,o.legKeep);let ly=0,lx=0;const lpos=leg.map(i=>{const iw=i.c.length*14+(i.t?me.measureText(i.t).width+6:0);if(lx&&lx+iw>W-2*PAD){lx=0;ly+=20}const p={x:lx,y:ly};lx+=iw+18;return p});
  const LEGH=leg.length?ly+20+10:0;
  const attr=m.attributionControl?m.attributionControl.getContainer().textContent.replace(/\s*\|\s*/g,' · ').replace(/^Leaflet\s*·?\s*/,'').trim():'';
  me.font='11px Inter, sans-serif';
  const foot=wrap(me,`Źródła: ${attr}${okBase?'':' · Podkładu nie udało się zapisać (serwer nie pozwala go skopiować) – obraz bez podkładu'}. Opracowanie: KW PSP Katowice.`,W-2*PAD);
  const HEAD=o.sub?66:46,H=PAD+HEAD+h+12+LEGH+foot.length*15+PAD-6;
  const cv=document.createElement('canvas');cv.width=W*S;cv.height=H*S;const x=cv.getContext('2d');x.scale(S,S);
  x.fillStyle='#fff';x.fillRect(0,0,W,H);x.textBaseline='alphabetic';
  x.fillStyle='#0b3d91';x.font='600 22px "Source Serif 4", Georgia, serif';x.fillText(o.t,PAD,PAD+18,W-2*PAD);
  if(o.sub){x.fillStyle='#5a6470';x.font='13px Inter, sans-serif';x.fillText(o.sub,PAD,PAD+42,W-2*PAD)}
  x.fillStyle='#0b3d91';x.fillRect(PAD,PAD+HEAD-12,W-2*PAD,2);
  const my=PAD+HEAD,mxp=PAD+(W-2*PAD-w)/2;
  x.drawImage(mc,mxp,my,w,h);x.strokeStyle='#c9d1da';x.lineWidth=1;x.strokeRect(mxp+.5,my+.5,w-1,h-1);
  let y=my+h+12;
  x.font='12px Inter, sans-serif';
  leg.forEach((i,j)=>{let px=PAD+lpos[j].x;const py=y+lpos[j].y;i.c.forEach(c=>{x.fillStyle=c;x.fillRect(px,py+2,i.c.length>1?14:11,11);px+=i.c.length>1?14:14});
    if(i.t){x.fillStyle='#3a434d';x.fillText(i.t,px+(i.c.length?2:0),py+12)}});
  y+=LEGH;x.fillStyle='#5a6470';x.font='11px Inter, sans-serif';foot.forEach((l,i)=>x.fillText(l,PAD,y+10+i*15));
  await new Promise(ok=>cv.toBlob(bl=>{const a=document.createElement('a');a.href=URL.createObjectURL(bl);a.download=o.file;document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),4000);ok()},'image/png'));
  return okBase;
}
// przycisk: blokada na czas zapisu i komunikat
async function run(btn,f){if(btn.disabled)return;const t=btn.textContent;btn.disabled=true;btn.textContent='Zapisywanie…';
  let ok=true;try{await f()}catch(e){console.error(e);ok=false}finally{btn.disabled=false;btn.textContent=ok?t:'Nie udało się zapisać';if(!ok)setTimeout(()=>btn.textContent=t,4000)}}
return{attach,png,run,slug,get:()=>cur};
})();
