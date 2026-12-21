"""Retrieve public metadata only. Python 3.10+, standard library."""
import argparse, collections, datetime, json, os, re, time
from pathlib import Path
from urllib.parse import urlencode, quote
from urllib.request import urlopen, Request
import xml.etree.ElementTree as ET

def get(url, params=None, xml=False):
    if params:
        url += '?' + urlencode(params)
    for attempt in range(2):
        time.sleep(.4 + attempt*2)
        try:
            with urlopen(Request(url,headers={'User-Agent':'JournalSelector/1.0'}),timeout=18) as r:
                return ET.fromstring(r.read()) if xml else json.load(r)
        except Exception as e:
            if attempt:
                raise RuntimeError(str(getattr(e,'code',type(e).__name__))) from None

def norm(s):
    return re.sub(r'[\W_]+','',s.casefold())

def verify(row):
    doi=row['doi']
    if not doi:
        return 'missing'
    try:
        m=get('https://api.crossref.org/works/'+quote(doi,safe='/'))['message']
        title=(m.get('title') or [''])[0]
        journal=(m.get('container-title') or [''])[0]
        years=[m[k]['date-parts'][0][0] for k in ('published','published-print','published-online','issued') if m.get(k)]
        row['crossref']=dict(title=title,journal=journal,years=years,doi=m.get('DOI'),issn=m.get('ISSN',[]))
        checks=dict(doi=doi==str(m.get('DOI')).lower(),
            title=bool(norm(title)) and norm(title)==norm(row['title']),
            journal=bool(set(row['issn']) & set(m.get('ISSN',[]))) or bool(norm(journal)) and norm(journal)==norm(row['journal']),
            year=row['year'] in map(str,years))
        row['checks']=checks
        return 'matched' if all(checks.values()) else 'review'
    except Exception as e:
        return 'unavailable '+str(e)

def pubmed(q,n):
    base='https://eutils.ncbi.nlm.nih.gov/entrez/eutils/'
    s=get(base+'esearch.fcgi',dict(db='pubmed',term=q,retmode='json',retmax=n,sort='relevance'))['esearchresult']
    w=s.get('warninglist') or {}
    if w.get('quotedphrasesnotfound') or w.get('phrasesignored'):
        raise ValueError('Check journal abbreviation/ISSN or phrases: '+str(w))
    if s.get('errorlist') or s.get('ERROR'):
        raise ValueError(str(s.get('errorlist') or s.get('ERROR')))
    rows=[]
    if s['idlist']:
        root=get(base+'efetch.fcgi',dict(db='pubmed',id=','.join(s['idlist']),retmode='xml'),True)
        for x in root.findall('PubmedArticle'):
            def val(path):
                node=x.find(path)
                return ''.join(node.itertext()).strip() if node is not None else ''
            rows.append(dict(pmid=val('MedlineCitation/PMID'),doi=val("PubmedData/ArticleIdList/ArticleId[@IdType='doi']").lower(),
                title=val('.//ArticleTitle'),journal=val('.//Journal/Title'),
                issn=list(filter(None,[val('.//Journal/ISSN'),val('.//ISSNLinking')])),
                year=val('.//PubDate/Year') or val('.//PubDate/MedlineDate')[:4],
                types=[t.text for t in x.findall('.//PublicationType')],
                abstract=' '.join(''.join(t.itertext()) for t in x.findall('.//AbstractText'))))
    return dict(query=q,total=int(s['count']),warnings=s.get('warninglist'),translation=s.get('querytranslation'),requested=len(s['idlist']),rows=rows)

def openalex(q,start,end,n):
    p={'search':q,'filter':f'from_publication_date:{start},to_publication_date:{end},type:article,is_retracted:false','per_page':n}
    if os.getenv('OPENALEX_API_KEY'):
        p['api_key']=os.environ['OPENALEX_API_KEY']
    data=get('https://api.openalex.org/works',p)
    rows=[]
    for x in data['results']:
        j=(x.get('primary_location') or {}).get('source') or {}
        rows.append(dict(id=x['id'],title=x.get('title') or '',year=str(x.get('publication_year')),
            journal=j.get('display_name') or '',issn=j.get('issn') or [],
            doi=(x.get('doi') or '').lower().removeprefix('https://doi.org/')))
    return dict(query=q,total=data['meta']['count'],rows=rows)

def main():
    p=argparse.ArgumentParser()
    p.add_argument('query',help='public PubMed expression only')
    p.add_argument('--oa',help='public OpenAlex terms')
    p.add_argument('--journal',help='PubMed journal title or ISSN, applies only to PubMed')
    p.add_argument('--limit',type=int,default=40,choices=range(1,101),metavar='1..100')
    p.add_argument('--check',type=int,default=5,help='first N unique DOIs across sources')
    p.add_argument('--out',required=True)
    a=p.parse_args()
    end=datetime.date.today()
    start=end.replace(year=end.year-3,day=28 if (end.month,end.day)==(2,29) else end.day)
    date=f'("{start:%Y/%m/%d}"[dp] : "{end:%Y/%m/%d}"[dp])'
    filt=' NOT (review[pt] OR editorial[pt] OR comment[pt] OR retracted publication[pt] OR published erratum[pt] OR meta-analysis[pt])'
    scope=date+(f' AND "{a.journal}"[jour]' if a.journal else '')+filt
    out=dict(start=str(start),end=str(end),journal=a.journal,errors={})
    tasks={'pubmed':lambda:pubmed(f'({a.query}) AND '+scope,a.limit)}
    if a.journal:
        tasks['denominator']=lambda:pubmed(scope,0)
    if a.oa:
        tasks['openalex']=lambda:openalex(a.oa,start,end,a.limit)
    checked={}
    with Path(a.out).open('x',encoding='utf-8') as f:
        for key,task in tasks.items():
            try:
                data=out[key]=task()
                rows=data['rows']
                data['sample_counts']=dict(collections.Counter(r['journal'] for r in rows))
                for r in rows:
                    d=r['doi']
                    if not d or d in checked or len(checked)<a.check:
                        if d:
                            checked.setdefault(d,key)
                        r['status']=verify(r)
                    else:
                        r['status']='unchecked'
                print(key,data['total'],len(rows),collections.Counter(r['status'] for r in rows))
            except Exception as e:
                out['errors'][key]=str(e)
                print(key,'ERROR',str(e))
        if 'pubmed' in out and out.get('denominator',{}).get('total'):
            out['query_hits_per_10000']=round(10000*out['pubmed']['total']/out['denominator']['total'],2)
        json.dump(out,f,ensure_ascii=False,indent=2)
    if out['errors']:
        raise SystemExit(1)

if __name__=='__main__':
    main()

