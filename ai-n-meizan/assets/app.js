'use strict';
const el=id=>document.getElementById(id),map=el('map'),ctx=map.getContext('2d'),body=document.querySelector('tbody');
let rows=[],shown=[],bounds=null,start=null,page=0,selected=null,kept=null,meta,worker;
const x=r=>50+(r[3]-122)*42,y=r=>72+(46.2-r[2])*46;
const label=r=>r[1]||r[2]+', '+r[3],fmt=n=>n==null?'—':n.toLocaleString('ja-JP',{maximumFractionDigits:2});
const score=r=>r[11].toPrecision(8);
function paint(rect=bounds){
 ctx.fillStyle='#e0edeb';ctx.fillRect(0,0,map.width,map.height);
 ctx.strokeStyle='#c9deda';ctx.lineWidth=1;ctx.font='19px sans-serif';ctx.fillStyle='#53827e';
 for(let l=125;l<=145;l+=5){let a=x([0,0,0,l]);ctx.beginPath();ctx.moveTo(a,68);ctx.lineTo(a,1090);ctx.stroke();ctx.fillText(l+'°E',a-20,1120)}
 for(let l=25;l<=45;l+=5){let a=y([0,0,l]);ctx.beginPath();ctx.moveTo(60,a);ctx.lineTo(1080,a);ctx.stroke();ctx.fillText(l+'°',10,a+5)}
 ctx.fillStyle='#94b6a5';for(const r of rows)ctx.fillRect(x(r),y(r),3,3);
 for(let i=shown.length-1;i>=0;i--){const r=shown[i];ctx.fillStyle=i<10?'#dc642e':'#0b6056';ctx.beginPath();ctx.arc(x(r),y(r),i<10?9:shown.length>2500?2.5:5,0,7);ctx.fill()}
 if(rect){ctx.strokeStyle='#c34d1c';ctx.lineWidth=3;ctx.strokeRect(...rect)}
 if(selected&&shown.includes(selected)){
  let a=x(selected),b=y(selected);ctx.strokeStyle='#193f3b';ctx.lineWidth=4;ctx.beginPath();ctx.arc(a,b,15,0,7);ctx.stroke();
  const text=selected[12]+'位 '+label(selected);ctx.font='bold 23px sans-serif';let w=ctx.measureText(text).width+26;
  let left=Math.max(4,Math.min(1114-w,a-w/2));ctx.fillStyle='#fffefa';ctx.fillRect(left,b-68,w,42);ctx.fillStyle='#163d37';ctx.fillText(text,left+13,b-39)
 }
 ctx.fillStyle='#153e39';ctx.font='bold 27px sans-serif';ctx.fillText('AI-n名山  v14   /   '+el('pref').selectedOptions[0].text+'   '+el('sort').selectedOptions[0].text+'   '+shown.length+'座',25,43)
}
function more(){
 const pref=el('pref').value;
 for(let r of shown.slice(page,page+100)){
  const tr=body.insertRow();tr.dataset.rank=r[12];
  tr.insertCell().textContent=r[12];tr.insertCell().textContent=pref?r[13][r[10].indexOf(+pref)]:'—';
  const btn=document.createElement('button');btn.className='pick';btn.textContent=label(r);tr.insertCell().append(btn);
  for(const v of [score(r),...r.slice(4,7).map(fmt)])tr.insertCell().textContent=v;
  tr.onclick=()=>{choose(r);el('detail').scrollIntoView({block:'nearest'})};
 }
 page+=100;el('next').hidden=page>=shown.length
}
function update(){
 const q=el('query').value.trim().normalize('NFKC'),p=el('pref').value,k=+el('sort').value;
 const found=rows.filter(r=>(!p||r[10].includes(+p))&&(!q||r[1].normalize('NFKC').includes(q)||String(r[0])===q)&&(!bounds||x(r)>=bounds[0]&&y(r)>=bounds[1]&&x(r)<=bounds[0]+bounds[2]&&y(r)<=bounds[1]+bounds[3]));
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
const pos=e=>[e.offsetX*map.width/map.clientWidth,e.offsetY*map.height/map.clientHeight];
function rect(e){const [a,b]=start,[c,d]=pos(e);return [Math.min(a,c),Math.min(b,d),Math.abs(a-c),Math.abs(b-d)]}
map.onpointerdown=e=>{start=pos(e);map.setPointerCapture(e.pointerId)};
map.onpointermove=e=>{if(start)paint(rect(e))};
map.onpointercancel=()=>{start=null;paint()};
map.onpointerup=e=>{
 if(!start)return;
 const r=rect(e),[a,b]=start;start=null;
 if(r[2]<9||r[3]<9){
  let best=32,pick;for(let v of shown){let d=Math.hypot(x(v)-a,y(v)-b);if(d<best){best=d;pick=v}}
  if(pick)choose(pick);else paint();return
 }
 bounds=r;update()
};
el('apply').onclick=()=>{
 const [s,n,w,e]=['south','north','west','east'].map(k=>el(k).valueAsNumber);
 if(!(s<n&&w<e)){alert('南北・東西の範囲を確認してください。');return}
 bounds=[50+(w-122)*42,72+(46.2-n)*46,(e-w)*42,(n-s)*46];update()
};
el('reset').onclick=()=>{bounds=null;update()};el('next').onclick=more;
el('clear').onclick=()=>{el('query').value=el('pref').value='';el('limit').value=100;el('sort').value=11;bounds=null;update()};
for(const id of ['sort','query','limit','pref'])el(id).oninput=update;
function save(url,name){const a=document.createElement('a');a.href=url;a.download=name;a.click()}
el('png').onclick=()=>save(map.toDataURL(),'ai-n-meizan-v14.png');
el('csv').onclick=()=>{
 const text=shown.map(r=>r.map(v=>'"'+String(v??'').replaceAll('"','""')+'"').join(',')).join('\r\n');
 const u=URL.createObjectURL(new Blob(['\uFEFFid,name,latitude,longitude,H,P,I,Jut_area,A_vis,GlobalAvis,pref_codes,score,rank,pref_ranks,tier_5_is_top\r\n',text],{type:'text/csv'}));save(u,'ai-n-meizan-v14.csv');setTimeout(()=>URL.revokeObjectURL(u),5000)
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
 for(const p of meta.prefs)el('pref').add(new Option(p.name,p.code));
 el('spec').textContent='26記述子から順序ロジスティック回帰のWald後退と追加・削除・交換を用い、'+meta.sets+'通りを探索。範囲内の最小代理AICは '+meta.aic.toFixed(4)+'（パラメータ数 '+meta.parameters+'）。これは最終RBFのAICではありません。採用した'+meta.selected.length+'記述子は '+meta.selected.join('、')+'。RBF中心 '+meta.centers+'個、長さ尺度 '+meta.ell+'。P・I・可視性3指標は非負重みのゲートだけに入力し、他の値を固定したときの単調非減少を保証します。';
 el('report').innerHTML='<table><thead><tr><th>階層<th>累積座数<th>適合率<th>再現率<th>マージン</tr></thead><tbody>'+report.tiers.map((t,i)=>'<tr><td>S'+(i+1)+'<td>'+t.size+'<td>'+100*t.precision+'%<td>'+100*t.recall+'%<td>'+t.margin.toFixed(6)+'</tr>').join('')+'</tbody></table>';
 worker=new Worker('assets/shap.js');worker.onmessage=({data:d})=>{
  if(d.error){if(selected?.[12]===d.rank)el('bars').textContent=d.error;return}
  explanations.set(d.rank,d);renderBars()
 };
 let chunks=[],next=0,n=Math.ceil(meta.count/meta.size),done=0;
 await Promise.all(Array.from({length:6},async()=>{while(next<n){let j=next++;chunks[j]=await load('r'+j+'.json.gz');el('count').textContent='読み込み中 '+Math.round(++done/n*100)+'%'}}));
 rows=chunks.flat();if(rows.length!==meta.count||rows.some((r,i)=>r[12]!==i+1||!Number.isFinite(r[11])))throw Error('順位データ');
 update()
}
init().catch(e=>{el('count').textContent='読み込みに失敗しました。再読み込みしてください。';console.error(e)})
