import json, os, re, time
import urllib.request as http
from pathlib import Path
from urllib.parse import urlencode
ROOT = Path(__file__).resolve().parent
C = json.loads((ROOT/'config.json').read_text(encoding='utf-8-sig'))
J = {i: (t, n) for t, i, n in C['journals']}

def fetch(start, end):
    # Preselect only the satellite domain. Methods and task terminology stay local.
    domain='satellite OR satellites OR multisatellite OR spacecraft OR constellation OR constellations OR LEO OR spaceborne OR cubesat OR nanosatellite OR "non terrestrial network" OR "earth observation" OR "low earth orbit" OR "space based" OR "inter satellite" OR "smallsat" OR multispacecraft OR SAGIN OR NTN OR "space air ground" OR 卫星'
    params = dict(filter=f"primary_location.source.issn:{'|'.join(J)},from_publication_date:{start},to_publication_date:{end},title_and_abstract.search:{domain}",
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


SPACE = r'(?:satellites?|multisatellites?|nanosatellites?|microsatellites?|smallsats?|cubesats?|spacecrafts?|multispacecraft|spaceborne|leo|meo|sagins?|ntns?|low earth orbit|non terrestrial networks?|earth observation|space based|space air ground|satelliteborne|mega constellations?|constellation based|orbital constellations?)'
OBJECT = r'(?:tasks?|missions?|observations?|imaging|targets?|jobs?|computations?|workloads?|subtasks?|payloads?|data collection|data processing|remote sensing|tracking|downlinks?|ground stations?|orbital transfer|on orbit service|debris removal|earth observation|swarm)'
ACTION = r'(?:assign(?:ment|ments|ing|ed)?|reassign\w*|allocat\w*|reallocat\w*|schedul(?:e|er|es|ers|ing|ed)|reschedul\w*|planning|replanning|dispatch\w*|orchestrat\w*|prioritiz\w*|migration|delegation|admission)'
EXPLICIT = r'\b(?:offload\w*|off loading|task (?:delivery|placement|execution|distribution|routing|coordination|selection|delegation|migration|sharing|orchestration|partition\w*|mapping|sequencing)|cooperative allocation|observation plans?|mission plans?|imaging plans?|task plans?|cooperative target tracking|cooperative observation|collaborative observation|tracking window optimization|observation window selection|swarm planning|collaborative planning|rolling scheduling|paired satellite surveillance|satellite surveillance scheduling|coordinated tasking|coordinated planning|multi satellite cooperative planning|cooperative tracking of (?:\w+ ){0,2}targets|satellite tasking|sensor tasking|imaging requests?|onboard scheduling|on board scheduling|service function chain placement|service migration|service placement)\b'
def topic(text):
    return bool(re.search(EXPLICIT,text)
        or re.search(r'\b'+OBJECT+r' (?:(?:re|joint|dynamic|resource|and transmission|and data transmission|time|window|request|access|execution|sequence|cooperative|collaborative|distributed|reliable|pre|online|adaptive|load|aware|oriented|based|efficient|data|relay) )?'+ACTION+r'\b',text)
        or re.search(r'\b'+ACTION+r' (?:(?:of|for|the|a|multiple|heterogeneous|satellite|satellites|remote sensing|time sensitive|on orbit|online|real time|computing|dynamic|independent|dependent|observation|user|workflow|multi|emergency|large scale|agile|ground|earth|concurrent|imaging|complex|different|multi satellite) ){0,5}'+OBJECT+r'\b',text))

def classify(head, body, hits):
    def space(s):
        return bool(re.search(r'\b'+SPACE+r'\b|卫星|星座',s))
    if not space(body) or (not space(head) and re.search(r'\b(?:construction|educational|train timetable|operating room|manufacturing|vehicular networks|autonomous driving|vehicle assisted|road networks)\b',head) and not re.search(r'\b(?:satellite|leo|spacecraft) (?:tasks?|edge computing|offloading)\b',body)):
        return []
    direct=bool(re.search(r'\b(?:(?:constellations?|satellites?|spacecraft|data relay satellite|satellite range|tt c access|satellite ground contact) (?:\w+ )?(?:scheduling|tasking|rescheduling)|scheduling of (?:a |the )?(?:multi beam )?(?:data relay )?satellites?|(?:multi|multiple) satellites? (?:cooperative |collaborative )?(?:tracking|planning)|(?:tasks?|targets?) (?:\w+ ){0,2}(?:assignment|allocation|scheduling|planning))\b',head))
    chinese=bool(re.search('任务分配|任务调度|任务规划|任务卸载|观测规划|观测调度',body))
    if not (topic(head) or direct or chinese):
        abstract=body[len(head):].strip()
        if not topic(abstract):
            return []
        if re.search(r'\b(?:students|educational|diffusion model|human factors|fragmentation|psychological|air mobility)\b',head):
            return []
        if not space(head) and not re.search(r'\b(?:edge computing|computing|scheduling|assignment|allocation|planning|offloading|orchestration|workloads?|task|tasks|ntn|sagin|satellite|constellations?|on orbit|space|starlink)\b',head):
            return []
    categories=['core']
    if hits['method']:categories.append('algo')
    if hits['hil']:categories.append('hil')
    return categories


def rank(rows, seen):
    unique = {}
    patterns={g:[(k,re.compile(r'\b'+normalize(k)+r's?\b')) for k in words] for g,words in C['keywords'].items()}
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
        hits = {g: [k for k,pattern in words if pattern.search(body)]
                for g,words in patterns.items()}
        categories = classify(head,body,hits)
        if not categories:
            continue
        score = sum(weight*(1+2*int(normalize(k) in head)) for g,weight in
                    [('group',3),('task',5),('hil',8)] for k in hits[g])
        links = list(dict.fromkeys(loc['pdf_url'] for loc in row.get('locations') or []
                                   if loc and loc.get('is_oa') and (loc.get('pdf_url') or '').startswith('https://')))
        score += 25 * int(topic(head)) + 8 * int(bool(hits["space"]))
        item = dict(titleMatch=bool(classify(head,head,hits)),doi=doi,title=title,abstract=abstract,tier=journal[0],journal=journal[1],
                    date=row['publication_date'],hits=hits,categories=categories,score=score,links=links,
                    oa=bool((row.get('open_access') or {}).get('is_oa') or links))
        if doi not in unique or unique[doi]['score'] < score:
            unique[doi] = item
    return sorted(unique.values(), key=lambda x:(x['tier'],-x['score'],-int(x['date'].replace('-','')),x['doi']))
