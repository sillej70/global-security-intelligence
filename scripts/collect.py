#!/usr/bin/env python3
"""Collect public RSS/Atom headlines into a static JSON feed for GitHub Pages.

This collector deliberately stores headlines and short publisher excerpts only.
It does not attempt to validate allegations or infer precise incident locations.
"""
import json, os, re, hashlib, html, time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse
import requests
import feedparser

ROOT = Path(__file__).resolve().parents[1]
FEEDS = json.loads((ROOT / 'feeds.json').read_text(encoding='utf-8'))
OUT = ROOT / 'data' / 'events.json'
HEADERS = {'User-Agent': 'GlobalSecurityIntelligence/0.1 (+https://github.com; public OSINT RSS collector)'}
MAX_AGE_DAYS = int(os.getenv('MAX_AGE_DAYS', '30'))
MAX_PER_FEED = int(os.getenv('MAX_PER_FEED', '30'))

COUNTRIES = {
 'ukraine': (48.5, 31.2, 'Ukraine'), 'kyiv': (50.45, 30.52, 'Ukraine'), 'odesa': (46.48, 30.73, 'Ukraine'), 'kharkiv': (49.99, 36.23, 'Ukraine'),
 'poland': (52.1, 19.4, 'Europe'), 'warsaw': (52.23, 21.01, 'Europe'), 'czech republic': (49.8, 15.5, 'Europe'), 'czechia': (49.8, 15.5, 'Europe'), 'prague': (50.08, 14.43, 'Europe'),
 'germany': (51.16, 10.45, 'Europe'), 'berlin': (52.52, 13.4, 'Europe'), 'france': (46.2, 2.2, 'Europe'), 'paris': (48.86, 2.35, 'Europe'), 'united kingdom': (55.0, -3.4, 'Europe'), 'britain': (55.0, -3.4, 'Europe'), 'london': (51.5, -0.12, 'Europe'),
 'estonia': (58.7, 25.0, 'Europe'), 'latvia': (56.9, 24.6, 'Europe'), 'lithuania': (55.2, 23.9, 'Europe'), 'finland': (64.0, 26.0, 'Europe'), 'sweden': (60.1, 18.6, 'Europe'), 'norway': (60.5, 8.5, 'Europe'), 'romania': (45.9, 24.9, 'Europe'), 'moldova': (47.0, 28.5, 'Europe'), 'belarus': (53.7, 27.9, 'Europe'), 'russia': (60.0, 90.0, 'Europe'),
 'israel': (31.0, 34.8, 'Middle East'), 'gaza': (31.4, 34.4, 'Middle East'), 'iran': (32.4, 53.7, 'Middle East'), 'lebanon': (33.9, 35.9, 'Middle East'), 'syria': (35.0, 38.5, 'Middle East'),
 'china': (35.9, 104.2, 'Asia-Pacific'), 'taiwan': (23.7, 121.0, 'Asia-Pacific'), 'japan': (36.2, 138.2, 'Asia-Pacific'), 'south korea': (36.5, 127.9, 'Asia-Pacific'), 'north korea': (40.3, 127.5, 'Asia-Pacific'),
 'united states': (39.8, -98.6, 'Americas'), 'usa': (39.8, -98.6, 'Americas'), 'canada': (56.1, -106.3, 'Americas'),
}
EUROPE_TERMS = ['europe','nato','poland','czech','germany','france','britain','uk ','united kingdom','baltic','estonia','latvia','lithuania','finland','sweden','norway','romania','moldova','belarus','ukraine','russia','brussels','eu ', 'european']
CYBER = ['cyber','ransomware','malware','phishing','data breach','data leak','hacked','hacking','ddos','vulnerability','zero-day','zero day','botnet','apt','infostealer','exploit','credential']
DRONES = ['drone','uav','uas','unmanned','shahed','geran','fpv','counter-uas','counter drone','anti-drone','loitering munition']
UKRAINE = ['ukraine','ukrainian','russia-ukraine','russian invasion','donetsk','kherson','zaporizhzhia','crimea','kursk region']
MASS_SHOOTINGS = ['mass shooting','mass shootings','school shooting','school shootings','active shooter','shooting rampage','multiple people shot','gun attack','fusillade','schiesserei','schießerei','tiroteo','tiroteio']
CATEGORIES = {
 'travel':['travel','tourism','tourist','airport disruption','travel warning','evacuation abroad'],
 'transport':['railway','railroad','train','metro','public transport','airport','aviation','flight disruption','port closure','shipping','traffic'],
 'hybrid_threats':['hybrid threat','hybrid warfare','disinformation','influence operation','foreign interference','electronic warfare','jamming','gps spoofing','counter-uas','counter drone','drone','uav','uas','shahed','geran','cyber-enabled','critical infrastructure'],
 'conflict':['war','armed conflict','frontline','battle','military operation','invasion','airstrike','missile strike','shelling','artillery','donetsk','kherson','zaporizhzhia','crimea','kursk region','ukraine','russia-ukraine'],
 'crime':['crime','criminal','murder','homicide','robbery','burglary','kidnap','fraud','organized crime','gang','smuggling','drug trafficking'],
 'cyber':['cyber','ransomware','malware','phishing','data breach','data leak','hacked','hacking','ddos','vulnerability','zero-day','zero day','botnet','apt','infostealer','exploit','credential'],
 'soft_targets':['mass shooting','mass shootings','school shooting','school shootings','active shooter','shooting rampage','multiple people shot','attack on school','attack on hospital','crowd','public event','shopping centre','shopping mall'],
 'migration':['migration','migrant','refugee','asylum seeker','border crossing','human trafficking'],
 'unrest':['riot','protest','demonstration','civil unrest','clashes','violent protest','strike action','curfew'],
 'personal_protection':['personal safety','public safety','protective security','security warning','hostage','missing person','kidnapping threat'],
 'natural_hazards':['earthquake','flood','wildfire','forest fire','storm','hurricane','cyclone','tsunami','volcanic','landslide','extreme weather'],
 'sabotage':['sabotage','arson','explosion','railway sabotage','undersea cable','power grid attack','infrastructure attack'],
 'espionage':['espionage','spy','spying','intelligence operation','surveillance operation','espionage case','state-sponsored spying'],
 'terrorism':['terrorism','terrorist','terror attack','bombing','jihadist','extremist attack'],
 'health':['outbreak','epidemic','pandemic','public health','health emergency','disease outbreak']
}
PHYSICAL = ['explosion','attack','arson','railway','power grid','critical infrastructure','airspace','incursion','intercept','missile','strike','bombing','shooting','border']
CONFIRMED_HINTS = ['announced','confirmed','statement','officially','according to police','according to the ministry','according to the government','advisory','security alert','cert-eu','cisa','cert.pl','ncsc']

def clean_text(value):
    value = html.unescape(re.sub(r'<[^>]+>', ' ', value or ''))
    return re.sub(r'\s+', ' ', value).strip()

def entry_date(entry):
    for key in ('published_parsed','updated_parsed','created_parsed'):
        val = entry.get(key)
        if val:
            return datetime.fromtimestamp(time.mktime(val), timezone.utc)
    return datetime.now(timezone.utc)

def categorize(text, default):
    s=text.lower()
    # Prioritize the most specific KACU-style category to avoid generic matches.
    priority=('terrorism','sabotage','cyber','espionage','soft_targets','natural_hazards','health','unrest','migration','crime','transport','travel','personal_protection','conflict','hybrid_threats')
    for category in priority:
        if any(term in s for term in CATEGORIES[category]):
            return category
    if any(k in s for k in UKRAINE) or any(k in s for k in ('war','invasion','frontline','military operation')):
        return 'conflict'
    return default if default in CATEGORIES else 'hybrid_threats'

def locate(text, default_region):
    s=text.lower()
    for key,(lat,lon,region) in COUNTRIES.items():
        if re.search(r'(?<![a-z])'+re.escape(key)+r'(?![a-z])',s):
            return lat,lon, ('Ukraine' if key in ('ukraine','kyiv','odesa','kharkiv') else region), key.title()
    if any(x in s for x in EUROPE_TERMS): return 51.2,10.4,'Europe','Europe (approx.)'
    region=default_region or 'Global'
    regional_centres={'Europe':(51.2,10.4),'Ukraine':(48.5,31.2),'Middle East':(31.5,39.0),'Asia-Pacific':(30.0,110.0),'Americas':(15.0,-75.0)}
    if region in regional_centres:
        lat,lon=regional_centres[region]
        return lat,lon,region,region+' (approx.)'
    return None,None,region,'Global'

def confidence(source_type, text):
    s=text.lower()
    if source_type=='official' or any(x in s for x in CONFIRMED_HINTS): return 'confirmed'
    return 'reported'

def item_id(url, title):
    return hashlib.sha256((url or title).encode('utf-8')).hexdigest()[:16]

def fetch_feed(feed):
    try:
        r=requests.get(feed['url'],headers=HEADERS,timeout=22)
        r.raise_for_status()
        parsed=feedparser.parse(r.content)
        if parsed.bozo and not parsed.entries:
            print(f"WARN feed parse: {feed['name']}: {parsed.bozo_exception}")
        items=[]
        for entry in parsed.entries[:MAX_PER_FEED]:
            title=clean_text(entry.get('title',''))
            url=entry.get('link','')
            if not title or not url.startswith(('http://','https://')): continue
            summary=clean_text(entry.get('summary') or entry.get('description') or '')[:600]
            published=entry_date(entry)
            if published < datetime.now(timezone.utc)-timedelta(days=MAX_AGE_DAYS): continue
            source_title=clean_text(entry.get('source',{}).get('title') or feed['name'])
            text=f'{title} {summary}'
            category=categorize(text,feed.get('default_category'))
            lat,lon,region,area=locate(text,feed.get('region','Global'))
            tags=[]
            for label,terms in [('mass shooting',MASS_SHOOTINGS),('sabotage',['sabotage']),('ransomware',['ransomware']),('critical infrastructure',['critical infrastructure']),('airspace',['airspace']),('UAS',['drone','uav','uas']),('electronic warfare',['electronic warfare','jamming']),('NATO',['nato'])]:
                if any(term in text.lower() for term in terms): tags.append(label)
            items.append({'id':item_id(url,title),'title':title,'summary':summary,'url':url,'source':source_title,'feed':feed['name'],'published_at':published.isoformat(),'category':category,'confidence':confidence(feed.get('type'),text),'region':region,'area':area,'lat':lat,'lon':lon,'tags':tags,'source_type':feed.get('type','media')})
        print(f"OK {feed['name']}: {len(items)} items")
        return items
    except Exception as e:
        print(f"WARN {feed['name']}: {e}")
        return []

def ai_enrich(events):
    api_key=os.getenv('OPENAI_API_KEY')
    if not api_key or not events: return events
    model=os.getenv('OPENAI_MODEL') or 'gpt-4.1-mini'
    # Limit API use to the newest 25 items. The model must distinguish sourced fact from inference.
    enriched=0
    for event in events:
        if event.get('translated_excerpt_en') or enriched >= 25:
            continue
        enriched += 1
        payload={k:event.get(k) for k in ('title','summary','source','category','region','published_at')}
        prompt=("You are an OSINT editor. Analyze this public news-feed item using ONLY the supplied text. "
          "Do not add facts, speculate about attribution, infer casualty counts, or provide tactical/operational details. "
          "If information is unverified, say so. Return JSON with keys excerpt_en, excerpt_cs, significance_en, significance_cs, confidence_note_en, confidence_note_cs. "
          "excerpt_en and excerpt_cs must be faithful translations of the supplied publisher excerpt, concise but preserving its meaning; if the excerpt is empty, return empty strings. "
          "Each significance and confidence note must be one concise sentence. Do not claim independent verification.\n\nITEM:\n"+json.dumps(payload,ensure_ascii=False))
        try:
            resp=requests.post('https://api.openai.com/v1/responses',headers={'Authorization':f'Bearer {api_key}','Content-Type':'application/json'},json={'model':model,'input':prompt,'store':False},timeout=50)
            if not resp.ok:
                print(f"WARN AI API HTTP {resp.status_code}: {resp.text[:1200]}")
                resp.raise_for_status()
            data=resp.json()
            output=data.get('output_text','')
            if not output:
                for block in data.get('output',[]):
                    for c in block.get('content',[]):
                        if c.get('type')=='output_text': output+=c.get('text','')
            parsed=json.loads(output.strip().removeprefix('```json').removesuffix('```').strip())
            event['translated_excerpt_en']=parsed.get('excerpt_en','')
            event['translated_excerpt_cs']=parsed.get('excerpt_cs','')
            event['ai_summary_en']=event.get('ai_summary_en','')
            event['ai_summary_cs']=event.get('ai_summary_cs','')
            event['ai_summary']=parsed.get('significance_en','')
            event['ai_significance_en']=parsed.get('significance_en','')
            event['ai_significance_cs']=parsed.get('significance_cs','')
            event['ai_confidence_note_en']=parsed.get('confidence_note_en','')
            event['ai_confidence_note_cs']=parsed.get('confidence_note_cs','')
            event['ai_model']=model
        except Exception as e:
            print(f"WARN AI enrichment {event['id']}: {e}")
    return events

def main():
    gathered=[]
    for feed in FEEDS: gathered.extend(fetch_feed(feed))
    unique={}
    for e in gathered:
        old=unique.get(e['id'])
        if old is None or len(e.get('summary',''))>len(old.get('summary','')): unique[e['id']]=e
    events=sorted(unique.values(),key=lambda x:x['published_at'],reverse=True)
    # Preserve existing AI annotations so scheduled runs do not repeatedly spend API tokens on old items.
    if OUT.exists():
        try:
            previous=json.loads(OUT.read_text(encoding='utf-8')).get('events',[])
            old_by_id={item.get('id'):item for item in previous}
            ai_fields=('translated_excerpt_en','translated_excerpt_cs','ai_summary_en','ai_summary_cs','ai_summary','ai_significance_en','ai_significance_cs','ai_confidence_note_en','ai_confidence_note_cs','ai_model')
            for event in events:
                old=old_by_id.get(event['id'],{})
                for field in ai_fields:
                    if old.get(field): event[field]=old[field]
        except Exception as e:
            print(f'WARN could not reuse previous AI annotations: {e}')
    events=ai_enrich(events)
    generated=datetime.now(timezone.utc).isoformat()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({'generated_at':generated,'event_count':len(events),'sources_total':len(FEEDS),'events':events},ensure_ascii=False,indent=2),encoding='utf-8')
    print(f"Wrote {len(events)} unique events to {OUT}")

if __name__=='__main__': main()
