"""Check deterministic output and catch mismatched public snapshots or translations."""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent


class CompanyPageBuildTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.build_root = Path(temp.name)
        for source in HERE.iterdir():
            if source.name in ('build.py', 'template.html') or source.suffix == '.md':
                shutil.copy2(source, self.build_root / source.name)

    def build(self):
        return subprocess.run([sys.executable, str(self.build_root / 'build.py')],
                              capture_output=True, text=True)

    def test_rebuild_matches_version_and_both_track_tables(self):
        result = self.build()
        self.assertEqual(result.returncode, 0, result.stderr)
        generated = (self.build_root / 'index.html').read_text()
        self.assertEqual(generated, (HERE / 'index.html').read_text())
        source = (self.build_root / 'Track-Record.md').read_text()
        rows = [line for line in source.splitlines() if re.match(r'^\| \d+ \|', line)]
        active = sum(line.endswith('| Ongoing |') for line in rows)
        self.assertIn(f'<b>{len(rows)}</b>', generated)
        self.assertIn(f'<b>{active}</b>', generated)
        track = generated.split('<section id="track">')[1].split('</section>')[0]
        self.assertEqual(track.count('<tr>'), 2 * (len(rows) + 1))

    def test_mismatching_bilingual_credential_expiry_stops_build(self):
        cert = self.build_root / 'Certifications-ZH.md'
        cert.write_text(cert.read_text().replace('2028 年 10 月 31 日', '2028 年 11 月 1 日', 1))
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('certification numbers, dates or statuses differ', result.stderr)

    def test_missing_chinese_section_stops_build(self):
        copy = self.build_root / '公司简介_中文.md'
        copy.write_text(copy.read_text().split('## 关于我们')[0])
        result = self.build()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('missing a translated section', result.stderr)


if __name__ == '__main__':
    unittest.main()
