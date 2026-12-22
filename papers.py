import json, os, re, time
import urllib.request as http
from pathlib import Path
from urllib.parse import urlencode
ROOT = Path(__file__).resolve().parent
C = json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
J = {i: (t, n) for t, i, n in C['journals']}

def fetch(start, end):
    params = dict(filter=f"primary_location.source.issn:{'|'.join(J)},from_publication_date:{start},to_publication_date:{end}",
                  select='doi,title,publication_date,primary_location,abstract_inverted_index,locations,open_access,is_retracted',
                  per_page=100, page=1)
    if os.getenv('OPENALEX_API_KEY'):
        params['api_key'] = os.environ['OPENALEX_API_KEY']
    client = http.build_opener(http.ProxyHandler({})) if C.get('openalex_direct') else http.build_opener()
    while True:
        for attempt in range(3):
            try:
                with client.open('https://api.openalex.org/works?'+urlencode(params), timeout=35) as r:
                    page = json.load(r)
                break
            except Exception as err:
                if attempt == 2:
                    raise RuntimeError(f"OpenAlex {type(err).__name__} {getattr(err,'code','')}，检查代理、配额及 API Key") from None
                time.sleep(2**attempt)
        if not page['results']:
            if params['page'] * params['per_page'] <= page['meta']['count']:
                raise RuntimeError('Incomplete page')
            break
        yield from page['results']
        if params['page'] * params['per_page'] >= page['meta']['count']:
            break
        params['page'] += 1


def normalize(s):
    return re.sub(r'[\W_]+', ' ', s.casefold()).strip()


def classify(head, body, hits):
    def has(pattern, text=body):
        return bool(re.search(r'\b(?:'+pattern+r')\b', text))
    space = bool(hits['space']) or has('(?:leo|meo|geo|orbital|earth observation|navigation) constellations?|spaceborne|inter satellite')
    group = bool(hits['group']) or has('multi satellites?|multi spacecraft|satellite clusters?|swarms? of satellites|spacecraft formations?|fractionated spacecraft')
    task = bool(hits['task']) or has('(?:cooperative|distributed|collaborative|dynamic|observation|tracking|target|mission|resource|task|sensor|multi task) (?:allocation|assignment|planning|scheduling|dispatch|replanning)|swarm planning|orbital transfer scheduling|tasking|task replanning|task distribution|mission assignment|observation sequence|scheduling|scheduler')
    specific = has('(?:task|tasks|missions?|imaging|earth observation|observations?|targets?|tracking|debris removal|remote sensing|tasking|orbital transfer|satellites? scheduling|swarm planning|observation windows?)')
    method = bool(hits['method']) or has('proximal policy optimization|ant colony|genetic programming|deep q|multi objective optimization|combinatorial optimization|consensus based bundle|hungarian algorithm|milp|deep rl|actor critic|game theoretic|multiagent')
    core = space and group and task and specific
    adjacent = (space and task and (specific or method or has('scheduling|resource allocation',head))) or (
        method and has('(?:tasks?|targets?|mission|sensor|resource) (?:allocation|assignment|scheduling|planning|offloading)|multi agent scheduling|distributed scheduling',head))
    hil = bool(hits['hil']) and space
    if not (core or adjacent or hil):
        return []
    categories = []
    if core:
        categories.append('core')
    if adjacent and (not core or method):
        categories.append('algo')
    if hil:
        categories.append('hil')
    return categories


def rank(rows, seen):
    unique = {}
    for row in rows:
        doi = re.sub(r'^https?://(?:dx\.)?doi\.org/', '', (row.get('doi') or '').strip().lower())
        if not re.fullmatch(r'10\.\d{4,9}/\S+', doi) or doi in seen or row.get('is_retracted'):
            continue
        source = (row.get('primary_location') or {}).get('source') or {}
        journal = next((J[i] for i in [source.get('issn_l'), *(source.get('issn') or [])] if i in J), None)
        if not journal or not row.get('title'):
            continue
        index = row.get('abstract_inverted_index') or {}
        abstract = ' '.join(w for _, w in sorted((p,w) for w,positions in index.items() for p in positions))
        title = row['title']
        head = normalize(title)
        body = head+' '+normalize(abstract)
        hits = {g: [k for k in words if re.search(r'\b'+normalize(k)+r's?\b', body)]
                for g,words in C['keywords'].items()}
        categories = classify(head,body,hits)
        if not categories:
            continue
        score = sum(weight*(1+2*int(normalize(k) in head)) for g,weight in
                    [('group',3),('task',5),('method',2),('hil',8)] for k in hits[g])
        links = list(dict.fromkeys(loc['pdf_url'] for loc in row.get('locations') or []
                                   if loc and loc.get('is_oa') and (loc.get('pdf_url') or '').startswith('https://')))
        item = dict(doi=doi,title=title,abstract=abstract,tier=journal[0],journal=journal[1],
                    date=row['publication_date'],hits=hits,categories=categories,score=score,links=links,
                    oa=bool((row.get('open_access') or {}).get('is_oa') or links))
        if doi not in unique or unique[doi]['score'] < score:
            unique[doi] = item
    return sorted(unique.values(), key=lambda x:(x['tier'],-x['score'],-int(x['date'].replace('-','')),x['doi']))
