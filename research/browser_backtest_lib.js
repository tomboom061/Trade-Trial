// In-browser backtest library (runs in the Claude browser pane on Yahoo origin; data in window.D)
(function(){
const ds = t => new Date(t*1000 + 12*3600*1000).toISOString().slice(0,10); // shift so US/Asia close maps to local date
// master calendar = SPY trading days
const cal = D['SPY'].t.map(ds);
const idx = {}; cal.forEach((d,i)=>idx[d]=i);
function aligned(sym){
  const d=D[sym]; if(!d) return null;
  const m={}; d.t.forEach((t,i)=>{ if(d.a[i]!=null && d.a[i]>0) m[ds(t)]=d.a[i]; });
  const out=new Array(cal.length).fill(null); let last=null, stale=0;
  for(let i=0;i<cal.length;i++){ const v=m[cal[i]]; if(v!=null){last=v;stale=0;} else {stale++; if(stale>5) last=null;} out[i]=last; }
  return out;
}
const P={}; const R={};
function load(sym){ if(P[sym]) return; P[sym]=aligned(sym); const p=P[sym]; R[sym]=p.map((v,i)=> i>0&&v!=null&&p[i-1]!=null? v/p[i-1]-1 : null); }
function std(a){ const x=a.filter(v=>v!=null); if(x.length<10) return null; const m=x.reduce((s,v)=>s+v,0)/x.length; return Math.sqrt(x.reduce((s,v)=>s+(v-m)**2,0)/(x.length-1)); }
// rebalance days: last trading day of each month
const monthEnd = cal.map((d,i)=> i==cal.length-1 || cal[i+1].slice(0,7)!=d.slice(0,7));
// weightFn(i) -> {sym:weight} using info up to and including close i
// lag: number of days between signal close and the first day whose return is earned (1 = trade at the signal close via MOC, 2 = trade next close)
function run(syms, weightFn, {lag=2, costBp=5, rebal='monthly', start='2001-01-01', shortBorrow=0.01}={}){
  syms.forEach(load);
  const N=cal.length; let w={}; const pend=[]; const ret=new Array(N).fill(0); let turnover=0;
  const sched=[]; // weights effective from day j
  for(let i=0;i<N;i++){
    if(cal[i]<start) continue;
    const isReb = rebal==='daily' || (rebal==='monthly' && monthEnd[i]) || (rebal==='weekly' && (i==N-1 || new Date(cal[i+1]).getUTCDay() < new Date(cal[i]).getUTCDay()));
    if(isReb){ const nw=weightFn(i); if(nw) sched.push([i+lag, nw]); }
  }
  let k=0; const W=new Array(N).fill(null);
  for(let j=0;j<N;j++){
    let c=0;
    while(k<sched.length && sched[k][0]==j){ const nw=sched[k][1]; const keys=new Set([...Object.keys(w),...Object.keys(nw)]); let to=0; keys.forEach(s=>to+=Math.abs((nw[s]||0)-(w[s]||0))); c+=to*costBp/1e4; turnover+=to; w=nw; k++; }
    let r=0; for(const s in w){ const rr=R[s][j]; if(rr!=null) r+=w[s]*rr; if(w[s]<0) r-=Math.abs(w[s])*shortBorrow/252; }
    ret[j]=r-c; W[j]=w;
  }
  return {ret, W, turnover};
}
function stats(ret, from, to){
  const x=[]; for(let i=0;i<cal.length;i++){ if(cal[i]>=from && cal[i]<=to) x.push(ret[i]); }
  if(!x.length) return null;
  let eq=1, pk=1, dd=0; x.forEach(r=>{eq*=1+r; pk=Math.max(pk,eq); dd=Math.max(dd,1-eq/pk);});
  const yrs=x.length/252, m=x.reduce((s,v)=>s+v,0)/x.length, sd=std(x);
  return {tot:+((eq-1)*100).toFixed(1), cagr:+((eq**(1/yrs)-1)*100).toFixed(1), vol:+(sd*Math.sqrt(252)*100).toFixed(1), sharpe:+(m/sd*Math.sqrt(252)).toFixed(2), mdd:+(dd*100).toFixed(1)};
}
function yearly(ret, y0=2001){ const o={}; for(let y=y0;y<=2026;y++){ const s=stats(ret, y+'-01-01', y+'-12-31'); if(s) o[y]=s.tot; } return o; }
function bh(sym){ load(sym); return R[sym].map(v=>v||0); }
window.L={cal, idx, P, R, load, std, run, stats, yearly, bh, monthEnd, ds};
})();
'ok'
