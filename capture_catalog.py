import csv
import json
import time
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent
URL = 'https://www.radiostar.club/radio/radio-caprice-depressive-black-metal/tracks'
FIELDS = ['artist', 'title', 'artist_url']

class StructuredData(HTMLParser):
    def __init__(self):
        super().__init__(); self.active = False; self.parts = []; self.documents = []
    def handle_starttag(self, tag, attrs):
        if tag == 'script' and dict(attrs).get('type') == 'application/ld+json':
            self.active = True; self.parts = []
    def handle_data(self, data):
        if self.active: self.parts.append(data)
    def handle_endtag(self, tag):
        if tag == 'script' and self.active:
            self.documents.append(json.loads(''.join(self.parts))); self.active = False

def parse(html):
    parser = StructuredData(); parser.feed(html); parser.close()
    for doc in parser.documents:
        for node in doc.get('@graph', [doc]):
            if node.get('@type') != 'MusicPlaylist' or node.get('url') != URL: continue
            tracks = node['track']; count = int(node['numTracks'])
            if count <= 0 or len(tracks) != count: raise ValueError('Incomplete catalog')
            rows = [dict(artist=t['byArtist']['name'], title=t['name'], artist_url=t['byArtist']['url']) for t in tracks]
            if any(not all(isinstance(v, str) and v.strip() for v in r.values()) for r in rows): raise ValueError('Invalid track')
            return rows
    raise ValueError('Station playlist not found')

def fetch():
    for attempt in range(3):
        time.sleep(3)
        try:
            with urlopen(Request(URL, headers={'User-Agent':'RadioTracklistArchive/1.1','Accept':'text/html'}), timeout=40) as response:
                data = response.read(20_000_001)
                if len(data) > 20_000_000: raise ValueError('Response too large')
                return parse(data.decode('utf-8-sig'))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            print(f'Attempt {attempt+1}: {exc}', flush=True)
            if attempt == 2: raise

def write_csv(path, fields, rows):
    temp = path.with_suffix('.tmp')
    with temp.open('w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields); w.writeheader(); w.writerows(rows)
    temp.replace(path)

def merge(rows, root=ROOT):
    directory = root/'catalog'; directory.mkdir(exist_ok=True)
    path = directory/'tracks.csv'; existing = []
    if path.exists():
        with path.open(encoding='utf-8-sig', newline='') as f: existing = list(csv.DictReader(f))
    # Keep exact source variants, but do not add duplicate exact pairs.
    merged = {(r['artist'],r['title']):r for r in existing}
    for row in rows: merged.setdefault((row['artist'],row['title']),row)
    result = sorted(merged.values(), key=lambda r:(r['artist'].casefold(),r['title'].casefold(),r['artist'],r['title']))
    write_csv(path,FIELDS,result)
    counts = Counter(r['artist'] for r in result)
    write_csv(directory/'artists.csv',['artist','catalog_tracks'],[dict(artist=a,catalog_tracks=counts[a]) for a in sorted(counts,key=lambda a:(a.casefold(),a))])
    (directory/'tracks.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(f'Catalog: {len(rows)} retrieved; {len(result)} archived; {len(result)-len(existing)} added.')

if __name__ == '__main__': merge(fetch())
