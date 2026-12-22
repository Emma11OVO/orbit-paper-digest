"""Generate static pages. Failed queries never replace the deployed edition."""
from papers import C, ROOT, fetch, rank, summarize
from datetime import datetime, timedelta, timezone
from html import escape
from urllib.parse import quote
import re
import shutil

def build():
    now = datetime.now(timezone(timedelta(hours=8)))
    end = now.date()
    start = end - timedelta(days=C['lookback_days'] - 1)
    rows = list(fetch(start,end))
    if not rows:
        raise RuntimeError('OpenAlex returned no records. Keeping the last deployment.')
    items = rank(rows,set())
    if not items:
        raise RuntimeError('No matches. Keeping the previous edition.')
    parts = [(ROOT/'header.html').read_text(encoding='utf8'),f"""
    <span id="period">{start} 至 {end} · 精选 {len(items)} 篇</span></div>
    <nav><span>最近更新 {now:%Y-%m-%d %H:%M}（北京时间）<br>每日 09:00 开始检索 · 近 {C['lookback_days']} 天</span>
    <button type="button">刷新页面</button></nav><main>"""]
    for i,p in enumerate(items,1):
        doi = p['doi']
        oa = next((u for u in p['links'] if re.fullmatch(r'https://[a-zA-Z0-9.-]+/[^?#\s]+',u)), '')
        tag = ' · HIL 线索' if p['hits']['hil'] else ''
        summary, excerpt = summarize(p,True)
        mode = '关键词导读' if excerpt else 'AI 导读'
        parts.append(f"""<article data-oa="{escape(oa)}">
        <b style="color:#087766">#{i:02} · TIER {p['tier']}{tag}</b>
        <div style="color:#566c7b;font-size:14px">{escape(p['journal'])} · {escape(p['date'])}</div>
        <h2>{escape(p['title'])}</h2><p>【{mode}】{escape(summary)}</p>""")
        if excerpt and p['abstract']:
            parts.append('<details><summary>英文摘要节选</summary><p>'+escape(excerpt)+'</p></details>')
        elif not p['abstract']:
            parts.append('<small>仅依据题名，未收录摘要。</small>')
        parts.append(f'<p><a href="https://doi.org/{quote(doi,safe="/")}" rel="noreferrer" target="_blank">DOI · {escape(doi)}</a></p></article>')
    parts.append('</main><small>来源 OpenAlex · HIL 标记仅表示命中相关关键词。</small></div><script src="links.js"></script></body></html>')
    page=''.join(parts)
    if re.search(r'X-Amz-|sk-[a-zA-Z0-9_-]{14,}|SMTP_AUTH_CODE',page,re.I):
        raise ValueError('Unexpected private data')
    dest=ROOT/'public'
    dest.mkdir(exist_ok=True)
    shutil.copyfile(ROOT/'links.js',dest/'links.js')
    archive = dest/'archive'
    archive.mkdir(exist_ok=True)
    (archive/f'{end}.html').write_text(
        page.replace('<nav>', '<nav><a href="../index.html">返回最新一期</a>').replace(
            'src="links.js"', 'src="../links.js"'), encoding='utf8')
    dates = sorted((p.stem for p in archive.glob('????-??-??.html')
                    if re.fullmatch(r'\d{4}-\d{2}-\d{2}', p.stem)), reverse=True)
    links = '　'.join(f'<a href="archive/{day}.html">{day}</a>' for day in dates)
    history = '<details style="margin:12px 0"><summary>按日期查看早报</summary>'+links+'</details>'
    (dest/'index.html').write_text(page.replace('<main>',history+'<main>'),encoding='utf8')
    print(start,end,len(rows),'records,',len(items),'papers')

if __name__=='__main__':
    build()
