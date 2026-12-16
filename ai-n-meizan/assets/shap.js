async function get(name){
 const res=await fetch('../data/'+name);if(!res.ok)throw Error('データの取得に失敗しました');
 const bytes=new Uint8Array(await res.arrayBuffer());
 return bytes[0]===31&&bytes[1]===139?new Response(new Blob([bytes]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer():bytes.buffer
}
const model=get('model.json.gz').then(b=>JSON.parse(new TextDecoder().decode(b)));
let cache=new Map();
function explain(m,x,score){
 const d=m.cols.length,n=m.c.length;
 const z=row=>m.cols.map((j,i)=>(row[j]-m.mean[i])/m.std[i]);
 const target=z(x),values=new Float64Array(d);
 const maps=m.mask.map((v,i)=>m.mask.slice(0,i).filter(a=>a===v).length);
 function evaluate(row){
  let h=m.b;const u=[];
  for(let i=0;i<d;i++)if(m.mask[i])h+=m.w[maps[i]]*row[i];else u.push(row[i]);
  const gate=m.a+(1-m.a)/(1+Math.exp(-h));let total=0;
  for(let j=0;j<n;j++){
   let c=m.centers[j],dist=0;
   for(let k=0;k<u.length;k++)dist+=(u[k]-c[k])**2;
   total+=m.c[j]*Math.exp(-dist/(2*m.ell*m.ell))
  }
  return gate*(Math.max(0,total)+Math.log1p(Math.exp(-Math.abs(total))))
 }
 let seed=1401,base=0;
 for(let bg of m.background){
  const order=Array.from({length:d},(_,i)=>i);
  for(let i=d-1;i>0;i--){seed=(Math.imul(seed,1664525)+1013904223)>>>0;let j=Math.floor(seed/4294967296*(i+1));[order[i],order[j]]=[order[j],order[i]]}
  for(let indices of [order,order.slice().reverse()]){
   const row=z(bg);let last=evaluate(row);base+=last/32;
   for(let i of indices){row[i]=target[i];let v=evaluate(row);values[i]+=(v-last)/32;last=v}
  }
 }
 let sum=values.reduce((a,b)=>a+b,base);
 if(!Number.isFinite(sum)||Math.abs(sum-score)>1e-7)throw Error('寄与の合計を検証できませんでした。');
 return {values:[...values],base,sum,total:values.reduce((s,v)=>s+Math.abs(v),0)}
}
onmessage=async({data:{rank,size,score}})=>{
 try{
  const part=Math.floor((rank-1)/size);
  if(!cache.has(part)){
   if(cache.size>=4)cache.delete(cache.keys().next().value);
   cache.set(part,get('x'+part+'.bin.gz'))
  }
  const x=new Float64Array(await cache.get(part),((rank-1)%size)*26*8,26);
  postMessage({rank,...explain(await model,x,score)})
 }catch(e){postMessage({rank,error:e.message})}
}
