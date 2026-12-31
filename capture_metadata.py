import csv, json, re, time
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent
class History(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows=[]; self.cells=[]; self.cell=None
    def finish_cell(self):
        if self.cell is not None:
            self.cells.append(''.join(self.cell).strip()); self.cell=None
    def finish_row(self):
        self.finish_cell()
        if len(self.cells)>=2 and re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d:[0-5]\d',self.cells[0]) and self.cells[1]:
            self.rows.append(self.cells[:2])
        self.cells=[]
    def handle_starttag(self, tag, attrs):
        if tag=='tr': self.finish_row()
        elif tag=='td': self.finish_cell(); self.cell=[]
    def handle_endtag(self, tag):
        if tag=='td': self.finish_cell()
        elif tag=='tr': self.finish_row()
    def handle_data(self,data):
        if self.cell is not None: self.cell.append(data)

def parse(html):
    p=History(); p.feed(html); p.close(); p.finish_row()
    if not p.rows: raise ValueError('No song history rows found')
    return p.rows

def fetch(url):
    for attempt in range(3):
        time.sleep(3)
        try:
            with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0','Accept':'text/html'}),timeout=20) as r:
                data=r.read(512001)
                if len(data)>512000: raise ValueError('Response too large')
                return parse(data.decode(r.headers.get_content_charset() or 'cp1252',errors='replace'))
        except (OSError, ValueError) as e:
            print(f'Attempt {attempt+1}: {e}',flush=True)
            if attempt==2: raise

def resolve(rows, now):
    result=[]; upper=now.replace(tzinfo=None)
    for clock,title in rows:
        stamp=datetime.combine(upper.date(),datetime.strptime(clock,'%H:%M:%S').time())
        if stamp>upper: stamp-=timedelta(days=1)
        result.append((stamp.isoformat(sep=' '),title)); upper=stamp
    return result

def main():
    cfg=json.loads((ROOT/'config.json').read_text()); rows=fetch(cfg['url'])
    observed=datetime.now(timezone.utc)
    zone=ZoneInfo(cfg['server_timezone'])
    resolved=resolve(rows,observed.astimezone(zone))
    state=ROOT/'state'/'last_snapshot.json'; state.parent.mkdir(exist_ok=True)
    previous=json.loads(state.read_text()) if state.exists() else None
    if previous and previous['server_timezone']!=cfg['server_timezone']:
        raise ValueError('Timezone changed: migrate existing archive and state before continuing')
    if previous and not set(map(tuple,previous['tracks'])) & set(resolved):
        print('WARNING: no overlap with previous snapshot; possible missing tracks or clock mismatch')
    added=0
    for month in sorted({stamp[:7] for stamp,title in resolved}):
        path=ROOT/'tracklists'/month[:4]/(month[5:]+'.csv'); path.parent.mkdir(parents=True,exist_ok=True)
        fields=['server_datetime','artist','title','raw_title','first_seen_utc']
        existing=[]
        if path.exists():
            with path.open(encoding='utf-8',newline='') as f: existing=list(csv.DictReader(f))
        keys={(r['server_datetime'],r['raw_title']) for r in existing}; new=[]
        for stamp,raw in reversed(resolved):
            if stamp[:7]!=month or (stamp,raw) in keys: continue
            artist,sep,title=raw.partition(' - ')
            new.append(dict(server_datetime=stamp,artist=artist if sep else '',title=title if sep else raw,raw_title=raw,first_seen_utc=observed.isoformat(timespec='seconds'))); keys.add((stamp,raw))
        if new:
            temp=path.with_suffix('.tmp')
            with temp.open('w',encoding='utf-8',newline='') as f:
                w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(sorted(existing+new,key=lambda r:r['server_datetime']))
            temp.replace(path); added+=len(new)
    snapshot={'server_timezone':cfg['server_timezone'],'tracks':resolved}
    if previous!=json.loads(json.dumps(snapshot)):
        temp=state.with_suffix('.tmp'); temp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n',encoding='utf-8'); temp.replace(state)
    print(f'Parsed {len(rows)} tracks; added {added}.')
if __name__=='__main__': main()
