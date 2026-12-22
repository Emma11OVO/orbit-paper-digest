'use strict';
const $=id=>document.getElementById(id);
const db=JSON.parse($('db').textContent);
const base=db.snapshot?'../':'./';
const now=new Date(Date.now()+8*3600000).toISOString().slice(0,10);
const day=db.snapshot?db.today:now;
const newItem=p=>!p.backfill&&p.first===day;
const bookmarks=new Set();
try{JSON.parse(localStorage.getItem('orbitSaved')||'[]').forEach(d=>bookmarks.add(d))}catch{}
const groups={core:'高度相关',algo:'算法借鉴',hil:'半物理线索'};
const names={core:groups.core,new:db.snapshot?'当日新增':'今日新增',algo:groups.algo,hil:groups.hil,all:'全部文献',saved:'我的收藏'};
const inTab=(p,t)=>t==='all'||(t==='new'?newItem(p):t==='saved'?bookmarks.has(p.doi):p.categories.includes(t));
let tab='core',page=1;
const size=10;
const make=(tag,txt,cl)=>{const el=document.createElement(tag);if(txt!=null)el.textContent=txt;if(cl)el.className=cl;return el};
function button(txt,fn){const b=make('button',txt);b.onclick=fn;return b}
$('stamp').textContent=(db.snapshot?'历史期刊  /  ':'最近更新  /  ')+db.time+'  北京时间';
$('stats').textContent='7 本期刊  ·  近 365 天检索 '+db.total.toLocaleString('en-US')+' 条  ·  入库 '+db.papers.length+' 篇';
$('rules').textContent='按期刊层级、相关性排序。每天北京时间 09:00 检索。新增按首次入库日统计，首次扩容补录的往期文献不计入。';
if(db.snapshot)link($('dates'),'返回最新一期','../index.html');
for(const d of db.dates) link($('dates'),d,base+'archive/'+d+'.html');
link($('dates'),'扩容前 · 原版 5 篇',base+'archive/legacy.html');
for(const [tier,issn,name] of db.journals)$('journal').add(new Option(name,name));
if(matchMedia('(max-width:930px)').matches)document.querySelector('aside details').open=false;
function nav(){
 $('tabs').replaceChildren();
 for(const [t,label] of Object.entries(names)){
  const b=button(label,()=>{tab=t;page=1;render()});
  b.classList.toggle('active',t===tab);
  b.setAttribute('aria-pressed',String(t===tab));
  b.append(make('span',db.papers.filter(p=>inTab(p,t)).length));
  $('tabs').append(b);
 }
}
function paper(p){
 const el=make('article');
 const head=make('div',null,'heading'),meta=make('div',null,'meta');
 meta.append(make('b','TIER '+p.tier),make('span',p.journal),make('span',p.date));
 if(newItem(p))meta.append(make('i','新增'));
 if(p.oa)meta.append(make('i','开放获取'));
 const star=button('',()=>{
  if(bookmarks.has(p.doi))bookmarks.delete(p.doi);else bookmarks.add(p.doi);
  try{localStorage.setItem('orbitSaved',JSON.stringify([...bookmarks]))}catch{}
  if(tab==='saved')render();else{sync();nav()}
 });
 function sync(){
  const on=bookmarks.has(p.doi);
  star.className=on?'star on':'star';star.textContent=on?'★':'☆';
  star.setAttribute('aria-label',on?'取消收藏':'收藏');star.setAttribute('aria-pressed',String(on))
 }
 sync();head.append(meta,star);el.append(head);
 const title=make('h2');link(title,p.zh||p.title,'https://doi.org/'+p.doi);el.append(title);
 if(p.zh)el.append(make('div',p.title,'en'));
 const chips=make('div',null,'chips');
 for(const c of p.categories)chips.append(make('span',groups[c],c));
 for(const k of p.tags.slice(0,3))chips.append(make('span',k));
 el.append(chips);
 if(p.summary)el.append(make('p',p.summary));
 if(p.abstract){
  const a=make('details');a.append(make('summary','查看英文摘要节选'),make('p',p.abstract+(p.abstract.length>=1200?'…':'')));el.append(a)
 }
 const actions=make('div',null,'actions');
 link(actions,'DOI 原文','https://doi.org/'+p.doi);
 addAccess(actions,p);
 actions.append(make('small',(p.manual?'题录复核':p.zh?'AI 导读':'规则筛选')+(p.abstract?'':' · 仅题名')+(p.backfill?' · 历史补录':' · '+p.first+' 收录')));
 el.append(actions);return el;
}
function go(n){page=n;render();$('tabs').scrollIntoView({block:'start'})}
function reset(){
 for(const id of ['q','tier','journal','start','end'])$(id).value='';
 $('oa').checked=false;$('sort').value='rank';page=1;render()
}
function render(){
 nav();
 const q=$('q').value.trim().toLowerCase(),tier=$('tier').value,j=$('journal').value,start=$('start').value,end=$('end').value;
 const filtered=q||tier||j||start||end||$('oa').checked;
 $('clear').hidden=!filtered;
 const rows=db.papers.filter(p=>inTab(p,tab)&&(!tier||p.tier===+tier)&&(!j||j===p.journal)&&(!start||p.date>=start)&&(!end||p.date<=end)&&(!$('oa').checked||p.oa)&&(!q||q.split(/\s+/).every(k=>[p.title,p.zh,p.summary,p.journal,p.doi,p.abstract,...p.tags].join(' ').toLowerCase().includes(k))));
 const order=$('sort').value;
 if(order!=='rank')rows.sort((a,b)=>order==='latest'?b.date.localeCompare(a.date):b.first.localeCompare(a.first)||b.date.localeCompare(a.date));
 const max=Math.max(1,Math.ceil(rows.length/size));page=Math.min(page,max);
 $('count').textContent=names[tab]+' · '+rows.length+' 篇'+(rows.length?'　 第 '+page+' / '+max+' 页':'');
 $('list').replaceChildren(...rows.slice((page-1)*size,page*size).map(paper));
 if(!rows.length){
  const box=make('div',null,'empty');
  const noUpdates=tab==='new'&&!filtered;
  box.append(make('p',filtered?'当前分类下没有匹配的论文。':noUpdates?(day>db.today?'今日早报尚未更新，当前显示最近一期。':(db.snapshot?'当日':'今日')+'暂无新增论文。'):tab==='saved'?'点击标题旁的星标收藏论文。':'暂无相关文献。'));
  box.append(button('浏览全部文献',()=>{tab='all';reset()}));$('list').append(box);
 }
 const pages=$('pagination');pages.replaceChildren();
 if(max>1){
  if(page>1)pages.append(button('上一页',()=>go(page-1)));
  for(let i=1;i<=max;i++){
   if(i>1&&i<max&&Math.abs(i-page)>1){if(Math.abs(i-page)===2)pages.append(make('span','…'));continue}
   const b=button(i,()=>go(i));if(i===page){b.className='current';b.setAttribute('aria-current','page')}pages.append(b)
  }
  if(page<max)pages.append(button('下一页',()=>go(page+1)));
 }
}
for(const id of ['q','tier','journal','start','end','oa','sort'])$(id).addEventListener('input',()=>{page=1;render()});
$('clear').onclick=$('reset').onclick=reset;
document.addEventListener('click',e=>{if(!$('archive').contains(e.target))$('archive').open=false});
$('toggle').onclick=()=>{
 const expanded=document.querySelector('aside').classList.toggle('expanded');
 $('toggle').textContent=expanded?'收起筛选 −':'展开筛选 ＋';
 $('toggle').setAttribute('aria-expanded',String(expanded));
};
render();
