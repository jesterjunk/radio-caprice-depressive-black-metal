import unittest, tempfile, json, csv
from pathlib import Path
from capture_catalog import parse, merge, URL

class CatalogTests(unittest.TestCase):
    def sample(self,count=1):
        return '<script type="application/ld+json">'+json.dumps({'@graph':[{'@type':'MusicPlaylist','url':URL,'numTracks':count,'track':[{'name':'A & B','byArtist':{'name':'Artist','url':'https://example.org'}}]}]})+'</script>'
    def test_parse(self): self.assertEqual(parse(self.sample())[0]['title'],'A & B')
    def test_incomplete(self):
        with self.assertRaises(ValueError): parse(self.sample(2))
    def test_merge(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); rows=parse(self.sample()); merge(rows,root); merge(rows,root)
            with (root/'catalog/tracks.csv').open(encoding='utf-8-sig') as f: self.assertEqual(len(list(csv.DictReader(f))),1)
