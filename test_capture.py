import unittest
from datetime import datetime
from capture_metadata import parse, resolve
class Tests(unittest.TestCase):
    def test_malformed(self):
        self.assertEqual(parse('<tr><td>02:49:46</td><td>A - B &amp; C<td>Current Song</td></tr><tr><td>02:43:32</td><td>D - E</tr>'),[['02:49:46','A - B & C'],['02:43:32','D - E']])
    def test_midnight(self):
        self.assertEqual(resolve([['00:01:00','A'],['23:59:00','B']],datetime(2026,12,30,0,2)),[('2026-12-30 00:01:00','A'),('2026-12-29 23:59:00','B')])
    def test_empty(self):
        with self.assertRaises(ValueError): parse('<html>error</html>')
