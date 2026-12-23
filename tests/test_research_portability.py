"""Public package-structure and output-preservation regression checks."""
import ast
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import run_research_extensions

ROOT=Path(__file__).resolve().parents[1]


class ResearchPortabilityTests(unittest.TestCase):
    def test_source_configuration_alias_not_shadowed_by_local_paths(self):
        tree=ast.parse((ROOT/'research/source_checks_2026_12_01/analyze.py').read_text())
        alias=next(n.names[0].asname for n in tree.body if isinstance(n,ast.Import) and n.names[0].name=='research_paths')
        main=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='main')
        locals_={n.id for n in ast.walk(main) if isinstance(n,ast.Name) and isinstance(n.ctx,ast.Store)}
        self.assertNotIn(alias,locals_)

    def test_relocated_script_hashes_match_manifest(self):
        rows=json.loads((ROOT/'research/relocation_manifest.json').read_text())
        self.assertEqual(len(rows),10)
        for row in rows:
            p=ROOT/'research'/row['stage']/'analyze.py'
            self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(),row['relocated_script_sha256'])

    def test_existing_research_output_is_preserved(self):
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'preserve.txt';marker.write_text('original')
            argv=['run_research_extensions.py','--input','missing.csv','--sofr-response','missing.json','--out',folder]
            with patch.object(sys,'argv',argv),self.assertRaises(FileExistsError):run_research_extensions.main()
            self.assertEqual(marker.read_text(),'original')

    def test_no_machine_specific_paths_or_live_network_calls_in_relocated_analysis(self):
        for p in (ROOT/'research').glob('*/analyze.py'):
            text=p.read_text();self.assertNotIn('/Users/',text)
            tree=ast.parse(text)
            for node in ast.walk(tree):
                if isinstance(node,ast.Call):
                    name=ast.unparse(node.func)
                    self.assertNotIn(name,['subprocess.run','requests.get','requests.post','urllib.request.urlopen'])


if __name__=='__main__':unittest.main()
