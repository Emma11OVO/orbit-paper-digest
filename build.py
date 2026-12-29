"""Static daily edition. The public registry is keyed by normalized DOI."""
import json, re, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from papers import ROOT, C, rank, fetch

OUT=ROOT/'public'
DATA=OUT/'library.json'
def clean_link(url):
    return re.fullmatch(r'https://[a-zA-Z0-9.-]+/[^?#\s]+',url) is not None

def guide(x):
    hits=x['hits']
    text=(x['title']+' '+x['abstract']).lower()
    if any(k in text for k in ('offload','computing','computation','workload')):
        focus='卫星计算任务的分配与执行'
        question='任务在星上、星间和地面节点间如何划分，以及传输时间是否计入时延'
    elif any(k in text for k in ('observ','imaging','tracking','sensing')):
        focus='卫星观测任务的规划与调度'
        question='观测窗口发生冲突时，如何选择目标并安排卫星执行顺序'
    else:
        focus='卫星任务的分配与调度'
        question='资源不足或任务动态到达时，调度方案如何调整'
    method='、'.join(hits['method'][:2])
    evidence='题名' if x['titleMatch'] else '摘要线索'
    clues='方法关键词包括 '+method if method else '具体求解方法需查阅原文'
    return f"根据{evidence}，本文涉及{focus}。{clues}。阅读时可关注{question}。"

def merge(items,previous,review,today):
    papers={x['doi']:x for x in previous.get('papers',[])}
    expanded=len(previous.get('journals',[]))<len(C['journals'])
    for p in papers.values():
        if expanded and not p.get('legacy'):
            p['legacy']=True
            p['categories']=['history']
    bootstrap=not previous
    original=set()
    if bootstrap:
        original.update(re.findall(r'href="https://doi.org/([^"]+)',(OUT/'archive/2026-12-22.html').read_text(encoding='utf8')))
    for x in items:
        doi=x['doi']
        prior=papers.get(doi)
        ai=review.get(doi)
        if ai and ai[0]=='skip':
            ai=None
        cats=list(x['categories'])
        first=prior['first'] if prior else ('2026-12-21' if doi in original else today)
        archive=prior['backfill'] if prior else (bootstrap or (expanded and x['date']<today)) and doi not in original
        p={k:x[k] for k in ['doi','date','title','tier','score','journal','oa']}
        p.update(titleMatch=x['titleMatch'],manual=bool(ai and len(ai)>3),first=first,backfill=archive,categories=cats,zh=ai[1] if ai else '',
                 summary=ai[2] if ai else guide(x),abstract=x['abstract'][:1200],
                 oaLink=next((u for u in x['links'] if clean_link(u)),''),
                 tags=list(dict.fromkeys(x['hits']['hil']+x['hits']['method']+x['hits']['task']+x['hits']['group']))[:10])
        papers[doi]=p
    return sorted(papers.values(),key=lambda p:(p['tier'],-p['score'],-int(p['date'].replace('-','')),p['doi']))

def build():
    now=datetime.now(timezone(timedelta(hours=8)))
    end=now.date()
    start=end-timedelta(days=C['lookback_days']-1)
    today=end.isoformat()
    rows=json.loads(Path(sys.argv[1]).read_text(encoding='utf8')) if len(sys.argv)>1 else list(fetch(start,end))
    old=json.loads(DATA.read_text(encoding='utf8')) if DATA.exists() else {}
    if not rows or len(rows)<(old.get('total',0)*0.7 if old.get('domainFilter') else 1):
        raise ValueError('Incomplete OpenAlex data. Last deployment retained.')
    items=rank(rows,set())
    review=json.loads((ROOT/'review.json').read_text(encoding='utf8'))
    if not items: raise ValueError('Empty candidate set')
    papers=merge(items,old,review,today)
    withdrawn={(r.get('doi') or '').lower().split('doi.org/')[-1] for r in rows if r.get('is_retracted')}
    papers=[p for p in papers if p['doi'] not in withdrawn]
    archives=OUT/'archive'
    edition=archives/(today+'.html')
    oldpage=archives/'2026-12-22.html'
    if not (archives/'legacy.html').exists():
        (archives/'legacy.html').write_bytes(oldpage.read_bytes())
    dates=sorted(set([today]+[f.stem for f in archives.glob('????-??-??.html')]),reverse=True)
    data=dict(domainFilter=True,today=today,time=now.strftime('%Y-%m-%d %H:%M'),start=str(start),total=len(rows),papers=papers,dates=dates,journals=C['journals'])
    raw=json.dumps(data,ensure_ascii=False,separators=(',',':'))
    if re.search(r'X-Amz-|\bsk-[a-zA-Z0-9_-]{14,}|SMTP_AUTH_CODE',raw,re.I):raise ValueError('Unexpected sensitive data')
    DATA.write_text(raw,encoding='utf8')
    html=(ROOT/'template.html').read_text(encoding='utf8')
    def render(base,d):
        content=json.dumps(d,ensure_ascii=False,separators=(',',':')).replace('<',r'\u003c')
        return html.replace('@@base@@',base).replace('@@data@@',content)
    (OUT/'index.html').write_text(render('./',data),encoding='utf8')
    edition.write_text(render('../',{**data,'papers':[x for x in papers if x['date']>=str(start)],'snapshot':True}),encoding='utf8')
    print(len(rows),'records',len(items),'candidates',len(papers),'retained')
if __name__=='__main__':build()
