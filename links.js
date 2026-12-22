const main=document.querySelector('main');
const vpn='https://webvpn.xju.edu.cn:8040/';
const ids=new Map(Object.entries({
 '10.1016/j.ast.2026.114575':'S1270963826029470',
 '10.1016/j.cja.2026.104589':'S1000936126005273',
 '10.1016/j.ast.2026.114225':'S127096382602599X',
 '10.1016/j.ast.2026.114143':'S1270963826025186',
 '10.1016/j.asr.2026.12.035':'S0273117726016789'
}));
function routes(doi,id){
 if(doi.startsWith('10.1016/')&&/^S[0-9]{15}[0-9X]$/.test(id)){
  const base='https://www-sciencedirect-com-443.webvpn.xju.edu.cn:8040/science/article/pii/'+id;
  return [base+'/pdf',base];
 }
 if(doi.startsWith('10.1109/')&&/^\d{6,10}$/.test(id)){
  const base='https://ieeexplore-ieee-org-443.webvpn.xju.edu.cn:8040/';
  return [base+'stamp/stamp.jsp?tp=&arnumber='+id,base+'document/'+id];
 }
 return [];
}
async function resolvePaper(doi){
 if(ids.has(doi))return ids.get(doi);
 if(!/^10\.(1016|1109)\/[a-z0-9._-]+$/i.test(doi))return;
 try{
  const res=await fetch('https://api.crossref.org/works/'+doi,{referrerPolicy:'no-referrer',signal:AbortSignal.timeout(9000)});
  if(!res.ok)return;
  const m=(await res.json()).message;
  if(m.DOI.toLowerCase()!==doi)return;
  const url=m.resource?.primary?.URL||'';
  const id=doi.startsWith('10.1109/')?url.match(/(?:document\/|arnumber=|arnumber\/)(\d{6,10})(?:\D|$)/i)?.[1]:
   (m['alternative-id']||[]).find(x=>/^S\d{15}[\dX]$/.test(x))||url.match(/pii\/(S\d{15}[\dX])/i)?.[1];
  if(id)ids.set(doi,id);
  return id;
 }catch{return}
}
function link(parent,label,href){
 const a=document.createElement('a');a.href=href;a.target='_blank';a.rel='noopener noreferrer';a.textContent=label;parent.append(a);
}
async function addAccess(el,p){
 const doi=el.querySelector('a[href^="https://doi.org/"]')?.href.slice(16).toLowerCase();
 if(!doi||el.querySelector('.access'))return;
 const row=document.createElement('div');row.className='access';el.append(row);
 const id=await resolvePaper(doi);
 const [pdf,detail]=routes(doi,id);
 if(pdf){link(row,'新大 VPN · 阅读 PDF',pdf);link(row,'校内详情',detail)}
 else link(row,'新疆大学 WebVPN',vpn);
 if(doi==='10.1016/j.asr.2026.12.035')link(row,'开放版 PDF','https://www.sciencedirect.com/science/article/pii/S0273117726016789/pdf');
 else if(doi==='10.1016/j.ast.2026.114575')link(row,'SSRN 预印本','https://doi.org/10.2139/ssrn.6962140');
 else if(p?.oaLink&&/^https:\/\/[a-z0-9.-]+\/[^?#]+$/i.test(p.oaLink))link(row,'开放版 PDF',p.oaLink);
}
const style=document.createElement('style');
style.textContent='.access{display:flex;flex-wrap:wrap;gap:9px;margin-top:14px}.access a{font-size:14px;font-weight:600;text-decoration:none;border-radius:6px;padding:7px 13px;color:#075f58;background:#e5f3ef}.access a:first-child{background:#08685b;color:white}.access a:hover{box-shadow:0 0 0 2px #68bdac}.guide{font-size:14px;padding:12px 16px;background:#eff6fa;color:#25485c}.guide a{font-weight:bold}';
document.head.append(style);
const guide=document.createElement('div');guide.className='guide';
link(guide,'登录新疆大学 WebVPN',vpn);
guide.append('　校外请先在同一浏览器登录。若 PDF 未打开，请从「校内详情」选择全文。访问范围以学校订阅为准。');
main.before(guide);
for(const el of main.children)addAccess(el,{oaLink:el.dataset.oa});
document.querySelector('button').onclick=()=>location.reload();
