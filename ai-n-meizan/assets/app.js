'use strict';
const el=id=>document.getElementById(id),map=el('map'),ctx=map.getContext('2d'),body=document.querySelector('tbody');
let rows=[],shown=[],bounds=null,start=null,page=0,selected=null,kept=null,meta,worker;
const label=r=>r[1]||r[2]+', '+r[3],fmt=n=>n==null?'—':n.toLocaleString('ja-JP',{maximumFractionDigits:2});
const score=r=>r[11].toPrecision(8);
const picked=new Set(),byCode=new Map(),regional=new Uint32Array(103536);
let prefs=[],cities=[],membership=[],parentCode=0,mode='pref',scale=1,cx=490,cy=460;
const wx=r=>(r[3]-122)*40,wy=r=>(46.5-r[2])*40;
const x=r=>(wx(r)-cx)*scale+560,y=r=>(wy(r)-cy)*scale+590;
const point=e=>[e.offsetX*1120/map.clientWidth,e.offsetY*1140/map.clientHeight];
const world=([a,b])=>[(a-560)/scale+cx,(b-590)/scale+cy];
const box=(a,b)=>[Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1])];
const titleOf=c=>typeof c.code==='number'?c.name:byCode.get(c.pref).name+' '+c.name;
function resetView(){cx=490;cy=460;scale=1}
function fitBox([a,b,w,h]){
 cx=a+w/2;cy=b+h/2;scale=Math.min(300,Math.max(1,980/Math.max(w,h,.1)))
}
function fitAreas(list){
 const b=list.filter(c=>c?.bounds).map(c=>c.bounds);if(!b.length){resetView();return}
 const [s,n,w,e]=[0,1,2,3].map(i=>(i%2?Math.max:Math.min)(...b.map(v=>v[i])));
 fitBox([(w-122)*40,(46.5-n)*40,(e-w)*40,(n-s)*40])
}
function zoom(factor,at=[560,590]){
 const [a,b]=world(at);scale=Math.min(300,Math.max(1,scale*factor));
 cx=a-(at[0]-560)/scale;cy=b-(at[1]-590)/scale;
 if(scale===1)resetView();paint()
}
function refresh(){
 const chips=el('chips');chips.replaceChildren();
 if(!picked.size)chips.textContent='全国';
 else for(const code of picked){
  const btn=document.createElement('button');btn.textContent=titleOf(byCode.get(code))+' ×';btn.onclick=()=>toggle(code);chips.append(btn)
 }
 if(bounds)chips.append('　矩形で絞り込み中');
 if(rows.length)update();else paint()
}
function toggle(code){
 if(!byCode.has(code))return;
 if(picked.has(code))picked.delete(code);else picked.add(code);
 refresh()
}
function modeTo(next){
 mode=next;
 for(const b of document.querySelectorAll('[data-mode]'))b.setAttribute('aria-pressed',String(b.dataset.mode===mode));
 el('hint').textContent=({pref:'都道府県をタップして追加・解除。複数の地域を選択できます。',city:parentCode?byCode.get(parentCode).name+'の市区町村をタップして追加・解除。他県も選べます。':'まず都道府県をタップすると、市区町村が拡大表示されます。',rect:'ドラッグで長方形を指定。選択中の地域内に絞ります。',peak:'山頂をタップして詳細を表示。ドラッグで移動できます。'})[mode];
 paint()
}
function setParent(value){
 parentCode=+value;el('parent').value=value;
 const sel=el('city');sel.replaceChildren(new Option('市区町村を選択',''));
 for(let p of prefs){
  if(parentCode&&p.code!==parentCode)continue;
  let group=document.createElement('optgroup');group.label=p.name;
  for(let c of cities.filter(c=>c.pref===p.code))group.append(new Option(c.name+(c.children?'（全域）':''),c.code));
  sel.append(group)
 }
}
function cityActive(c){return picked.has(c.code)||picked.has(c.pref)||picked.has(c.whole)}
function paint(rect=bounds){
 ctx.fillStyle='#dfedeb';ctx.fillRect(0,0,1120,1140);
 ctx.save();ctx.translate(560,590);ctx.scale(scale,scale);ctx.translate(-cx,-cy);
 const draw=(c,active,city)=>{
  ctx.fillStyle=active?'#73b99e':city?'#fff9e6':'#f5f3df';
  ctx.strokeStyle=active?'#116153':'#75958a';ctx.lineWidth=(active?2.7:1.35)/scale;
  ctx.fill(c.shape,'evenodd');ctx.stroke(c.shape)
 };
 for(let c of prefs)draw(c,picked.has(c.code),false);
 for(let c of cities)if(c.shape&&((mode==='city'&&c.pref===parentCode)||picked.has(c.code)||picked.has(c.whole)))draw(c,cityActive(c),true);
 ctx.restore();
 const admin=mode==='city'||mode==='pref';
 if(!admin||scale>2){
  ctx.fillStyle='#72968565';
  for(const r of rows){let a=x(r),b=y(r);if(a>=0&&b>=0&&a<1120&&b<1140)ctx.fillRect(a,b,2.5,2.5)}
 }
 for(let i=shown.length-1;i>=0;i--){const r=shown[i],a=x(r),b=y(r);if(a<0||a>1120||b<0||b>1140)continue;
  ctx.fillStyle=i<10?'#dc642e':'#0b6056';ctx.beginPath();ctx.arc(a,b,i<10?9:shown.length>2500?2.5:5,0,7);ctx.fill()}
 if(rect){ctx.strokeStyle='#c34d1c';ctx.lineWidth=3;ctx.strokeRect((rect[0]-cx)*scale+560,(rect[1]-cy)*scale+590,rect[2]*scale,rect[3]*scale)}
 if(selected&&shown.includes(selected)){
  const a=x(selected),b=y(selected);
  if(a>=0&&b>=68&&a<=1120&&b<=1140){
   ctx.strokeStyle='#193f3b';ctx.lineWidth=4;ctx.beginPath();ctx.arc(a,b,15,0,7);ctx.stroke();
   const text=selected[12]+'位 '+label(selected);ctx.font='bold 23px sans-serif';const w=ctx.measureText(text).width+26;
   const left=Math.max(4,Math.min(1114-w,a-w/2)),top=b<134?b+24:b-68;ctx.fillStyle='#fffefa';ctx.fillRect(left,top,w,42);ctx.fillStyle='#163d37';ctx.fillText(text,left+13,top+29)
  }
 }
 const chosen=[...picked].map(k=>byCode.get(k).name);
 const title=chosen.slice(0,3).join('・')+(chosen.length>3?' ほか'+(chosen.length-3)+'地域':'')||'全国';
 ctx.fillStyle='#fffefaeb';ctx.fillRect(0,0,1120,61);
 ctx.fillStyle='#153e39';ctx.font='bold 27px sans-serif';ctx.fillText('AI-n名山  v14  /  '+title+(bounds?'・矩形':'')+'  /  '+el('sort').selectedOptions[0].text+'  '+shown.length+'座',23,40,1070)
}
function areaAt(pos){
 const [a,b]=world(pos);
 const hit=c=>c.shape&&ctx.isPointInPath(c.shape,a,b,'evenodd');
 if(mode==='city'&&parentCode){
  const c=cities.find(c=>c.pref===parentCode&&hit(c));
  if(c)return c;
 }
 return prefs.find(hit)
}
function tap(pos){
 if(mode==='pref'||mode==='city'){
  const p=areaAt(pos);if(!p)return;
  if(mode==='pref'||typeof p.code==='string')toggle(p.code);
  else {setParent(p.code);fitAreas([p]);modeTo('city')}
  return
 }
 let best=34,pick;for(let r of shown){const d=Math.hypot(x(r)-pos[0],y(r)-pos[1]);if(d<best){best=d;pick=r}}
 if(pick)choose(pick);else paint()
}
async function setupMap(){
 const [data,links,...parts]=await Promise.all(['areas','membership','boundaries0','boundaries1','boundaries2','boundaries3'].map(k=>load(k+'.json.gz')));
 if(links.length!==meta.count)throw Error('市区町村データ');
 membership=links;prefs=data.prefs;cities=data.cities;
 const paths=Object.assign({},...parts);
 for(const c of [...prefs,...cities]){
  byCode.set(c.code,c);
  const path=c.path||paths[c.code];if(path)c.shape=new Path2D(path)
 }
 for(const c of cities)if(c.children)for(const k of c.children)byCode.get(k).whole=c.code;
 byCode.set(0,{name:'所属未設定',code:0});
 for(const p of meta.prefs){el('pref').add(new Option(p.name,p.code));if(p.code)el('parent').add(new Option(p.name,p.code))}
 setParent('');
 el('pref').onchange=e=>{if(e.target.value==='')return;const code=+e.target.value;e.target.value='';modeTo('pref');toggle(code)};
 el('parent').onchange=e=>{setParent(e.target.value);fitAreas([byCode.get(parentCode)]);modeTo('city')};
 el('city').onchange=e=>{const code=e.target.value;if(!code)return;const c=byCode.get(code);e.target.value='';if(parentCode!==c.pref){setParent(c.pref);fitAreas([byCode.get(c.pref)])}modeTo('city');toggle(code)};
 el('unpick').onclick=()=>{picked.clear();refresh()};
 for(const b of document.querySelectorAll('[data-mode]'))b.onclick=()=>modeTo(b.dataset.mode);
 el('home').onclick=()=>{resetView();if(mode==='city'){setParent('');modeTo('city')}paint()};
 el('fit').onclick=()=>{if(bounds)fitBox(bounds);else fitAreas([...picked].map(k=>byCode.get(k)));paint()};
 el('plus').onclick=()=>zoom(1.7);el('minus').onclick=()=>zoom(1/1.7);
 map.onwheel=e=>{if(!e.ctrlKey&&!e.shiftKey)return;e.preventDefault();zoom(e.deltaY<0?1.35:1/1.35,point(e))};
 map.onpointerleave=()=>{el('tip').hidden=true};
 map.onpointerdown=e=>{el('tip').hidden=true;if(!e.isPrimary)return;let p=point(e);start={p,at:world(p),cx,cy};map.setPointerCapture(e.pointerId)};
 map.onpointermove=e=>{
  if(!start&&e.pointerType==='mouse'&&(mode==='pref'||mode==='city')){
   const c=areaAt(point(e)),tip=el('tip');
   tip.hidden=!c;
   if(c){tip.textContent=titleOf(c);tip.style.left=Math.max(0,Math.min(map.clientWidth-tip.offsetWidth,e.offsetX+10))+'px';tip.style.top=Math.max(0,e.offsetY-40)+'px'}
  }
  if(!start||!e.isPrimary)return;
  let p=point(e),dx=p[0]-start.p[0],dy=p[1]-start.p[1];
  if(Math.hypot(dx,dy)<10)return;
  if(mode==='rect')paint(box(start.at,world(p)));
  else {cx=start.cx-dx/scale;cy=start.cy-dy/scale;paint()}
 };
 map.onpointercancel=()=>{start=null;paint()};
 map.onpointerup=e=>{
  if(!start||!e.isPrimary)return;
  const p=point(e),before=start;start=null;
  if(Math.hypot(p[0]-before.p[0],p[1]-before.p[1])<10){tap(p);return}
  if(mode==='rect'){const b=box(before.at,world(p));if(b[2]&&b[3])bounds=b;refresh()}
 };
}
function more(){

 for(let r of shown.slice(page,page+100)){
  const tr=body.insertRow();tr.dataset.rank=r[12];
  tr.insertCell().textContent=r[12];tr.insertCell().textContent=(picked.size||bounds)?regional[r[0]]:'—';
  const btn=document.createElement('button');btn.className='pick';btn.textContent=label(r);tr.insertCell().append(btn);
  for(const v of [score(r),...r.slice(4,7).map(fmt)])tr.insertCell().textContent=v;
  tr.onclick=()=>{choose(r);el('detail').scrollIntoView({block:'nearest'})};
 }
 page+=100;el('next').hidden=page>=shown.length
}
function update(){
 const q=el('query').value.trim().normalize('NFKC'),k=+el('sort').value;
 let n=0;
 const found=rows.filter(r=>{
  if(picked.size&&!r[10].some(c=>picked.has(c))&&!membership[r[0]].some(c=>picked.has(c)))return false;
  if(bounds&&(wx(r)<bounds[0]||wy(r)<bounds[1]||wx(r)>bounds[0]+bounds[2]||wy(r)>bounds[1]+bounds[3]))return false;
  regional[r[0]]=++n;
  return !q||r[1].normalize('NFKC').includes(q)||String(r[0])===q
 });
 if(k!==11)found.sort((a,b)=>(b[k]??-1)-(a[k]??-1)||a[12]-b[12]);
 shown=found.slice(0,Math.max(1,Math.floor(+el('limit').value)));
 el('count').textContent=shown.length+' / '+found.length+'座';body.replaceChildren();page=0;more();document.querySelector('aside').scrollTop=0;
 if(!shown.includes(selected)||selected!==shown[0])choose(shown[0]);else paint()
}
function choose(r){
 selected=r;paint();el('keep').disabled=!r;
 el('bars').replaceChildren();
 if(!r){el('summit').textContent='条件に一致する山頂がありません。';return}
 const names=r[10].map((p,i)=>meta.prefs.find(a=>a.code===p).name+' '+r[13][i]+'位');
 const munis=membership[r[0]].map(c=>byCode.get(c)).filter(c=>!c.children).map(c=>c.name);
 if(munis.length)names.push(munis.join('・'));
 const info=document.createElement('p');
 info.textContent='全国 '+r[12]+'位　'+label(r)+'　/　'+names.join('、')+'　/　ID '+r[0]+'　/　スコア '+score(r);
 let link=document.createElement('a');link.href='https://maps.gsi.go.jp/#15/'+r[2]+'/'+r[3];link.textContent='地理院地図で開く ↗';link.target='_blank';link.rel='noopener';
 const detail=document.createElement('p');detail.textContent='標高 '+fmt(r[4])+' m　P '+fmt(r[5])+' m　I '+fmt(r[6])+' km　補正Jut '+fmt(r[7])+' m·km²　国内 '+fmt(r[8])+' km²　全球 '+fmt(r[9])+' km²';
 el('summit').replaceChildren(info,detail,link);
 el('bars').textContent='寄与を計算中…';
 worker.postMessage({rank:r[12],size:meta.size,score:r[11]})
}
const explanations=new Map();
function renderBars(){
 if(!selected)return;
 let peaks=[selected,...(kept?[kept]:[])];
 if(!peaks.every(r=>explanations.has(r[12])))return;
 let series=peaks.map(r=>explanations.get(r[12]));
 const box=el('bars');box.replaceChildren();
 let summary=document.createElement('p');summary.textContent='基準値 '+series[0].base.toFixed(6)+' からの寄与　/　絶対寄与率';box.append(summary);
 function line(heading,values){
  let div=document.createElement('div');div.className='pair';
  let key=document.createElement('strong');key.textContent=heading;div.append(key);
  for(const v of values){let col=document.createElement('div');
   if(typeof v==='string')col.textContent=v;
   else {col.textContent=(v.value>=0?'+':'')+v.value.toFixed(4)+'　'+v.percent.toFixed(1)+'%';
    const bar=document.createElement('i');bar.style.width=v.percent+'%';if(v.value<0)bar.className='neg';col.append(bar)}
   div.append(col)}
  box.append(div)
 }
 line('記述子',peaks.map(label));
 let sorted=meta.selected.map((_,i)=>i).sort((a,b)=>Math.abs(series[0].values[b])-Math.abs(series[0].values[a]));
 for(let i of sorted)line(meta.selected[i],series.map(s=>({value:s.values[i],percent:100*Math.abs(s.values[i])/(s.total||1)})));
 line('復元値',series.map(s=>s.sum.toPrecision(8)))
}
el('keep').onclick=()=>{kept=kept?null:selected;el('keep').textContent=kept?'比較を解除':'比較相手に固定';renderBars()};
el('apply').onclick=()=>{
 const [s,n,w,e]=['south','north','west','east'].map(k=>el(k).valueAsNumber);
 if(!(s<n&&w<e)){alert('南北・東西の範囲を確認してください。');return}
 bounds=[(w-122)*40,(46.5-n)*40,(e-w)*40,(n-s)*40];fitBox(bounds);refresh()
};
el('reset').onclick=()=>{bounds=null;refresh()};el('next').onclick=more;
el('clear').onclick=()=>{el('query').value=el('pref').value='';el('limit').value=100;el('sort').value=11;bounds=null;picked.clear();setParent('');modeTo('pref');resetView();refresh()};
for(const id of ['sort','query','limit'])el(id).oninput=update;
function save(url,name){const a=document.createElement('a');a.href=url;a.download=name;a.click()}
el('png').onclick=()=>save(map.toDataURL(),'ai-n-meizan-v14.png');
el('csv').onclick=()=>{
 const text=shown.map(r=>[...r,regional[r[0]],membership[r[0]].join('|')].map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
 const u=URL.createObjectURL(new Blob(['\uFEFFid,name,latitude,longitude,H,P,I,Jut_area,A_vis,GlobalAvis,pref_codes,score,rank,pref_ranks,tier_5_is_top,regional_rank,municipality_codes\r\n',text],{type:'text/csv'}));save(u,'ai-n-meizan-v14.csv');setTimeout(()=>URL.revokeObjectURL(u),5000)
};
async function load(path){
 const r=await fetch('data/'+path);
 if(!r.ok)throw Error(path);
 if(!path.endsWith('.gz'))return r.json();
 let bytes=new Uint8Array(await r.arrayBuffer());
 return bytes[0]===31?new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).json():JSON.parse(new TextDecoder().decode(bytes))
}
async function init(){
 meta=await load('meta.json');let report=await load('validation.json');
 await setupMap();
 el('spec').textContent='26記述子から順序ロジスティック回帰のWald後退と追加・削除・交換を用い、'+meta.sets+'通りを探索。範囲内の最小代理AICは '+meta.aic.toFixed(4)+'（パラメータ数 '+meta.parameters+'）。これは最終RBFのAICではありません。採用した'+meta.selected.length+'記述子は '+meta.selected.join('、')+'。RBF中心 '+meta.centers+'個、長さ尺度 '+meta.ell+'。P・I・可視性3指標は非負重みのゲートだけに入力し、他の値を固定したときの単調非減少を保証します。';
 el('report').innerHTML='<table><thead><tr><th>階層<th>累積座数<th>適合率<th>再現率<th>マージン</tr></thead><tbody>'+report.tiers.map((t,i)=>'<tr><td>S'+(i+1)+'<td>'+t.size+'<td>'+100*t.precision+'%<td>'+100*t.recall+'%<td>'+t.margin.toFixed(6)+'</tr>').join('')+'</tbody></table>';
 worker=new Worker('assets/shap.js');worker.onmessage=({data:d})=>{
  if(d.error){if(selected?.[12]===d.rank)el('bars').textContent=d.error;return}
  explanations.set(d.rank,d);renderBars()
 };
 let chunks=[],next=0,n=Math.ceil(meta.count/meta.size),done=0;
 await Promise.all(Array.from({length:6},async()=>{while(next<n){let j=next++;chunks[j]=await load('r'+j+'.json.gz');el('count').textContent='読み込み中 '+Math.round(++done/n*100)+'%'}}));
 rows=chunks.flat();if(rows.length!==meta.count||rows.some((r,i)=>r[12]!==i+1||!Number.isFinite(r[11])))throw Error('順位データ');
 refresh()
}
init().catch(e=>{el('count').textContent='読み込みに失敗しました。再読み込みしてください。';console.error(e)})
