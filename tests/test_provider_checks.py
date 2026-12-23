"""Public synthetic boundary checks; no private provider histories required."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import numpy as np
import pandas as pd
import provider_checks as p


def write_fixture(path,date1904=False,formula=False):
    # Only a synthetic workbook fixture is generated, not a user workbook.
    ns='http://schemas.openxmlformats.org/spreadsheetml/2006/main'
    with ZipFile(path,'w') as z:
        z.writestr('xl/workbook.xml',f'<workbook xmlns="{ns}" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><workbookPr date1904="{int(date1904)}"/><sheets><sheet name="Data" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr('xl/sharedStrings.xml',f'<sst xmlns="{ns}"><si><t>date</t></si><si><t>value</t></si></sst>')
        f='<f>1+2</f>' if formula else ''
        z.writestr('xl/worksheets/sheet1.xml',f'<worksheet xmlns="{ns}"><sheetData><row r="1"><c r="A1" t="s"><v>0</v></c><c r="B1" t="s"><v>1</v></c></row><row r="2"><c r="A2"><v>46243</v></c><c r="B2">{f}<v>39</v></c></row></sheetData></worksheet>')


class ProviderChecksTests(unittest.TestCase):
    def test_exact_equality_and_rounding_are_distinct(self):
        a=np.array([10.,20,30,40]);same=p.pair_record('a','b',a,a)
        almost=p.pair_record('a','b',a,a+np.array([.001,-.001,.002,-.002]))
        self.assertEqual(same['classification'],'Exact retained values')
        self.assertEqual(round(almost['pearson'],2),1.)
        self.assertEqual(almost['classification'],'Not identical')

    def test_chart_never_classified_as_exact_source(self):
        result=p.pair_record('a','CoinGlass chart',[1,2,3],[1,2,3])
        self.assertTrue(result['approximate']);self.assertEqual(result['classification'],'Approximate chart comparison')

    def test_empty_and_constant_pairs_are_not_evidence_of_equality(self):
        self.assertEqual(p.pair_record('a','b',[],[])['classification'],'No overlap')
        self.assertTrue(np.isnan(p.pair_record('a','b',[1,1],[2,2])['pearson']))

    def test_fixed_cutoff_excludes_future_and_nonfinite(self):
        row=dict(id='x',date_format='ISO',date_column='date',value_column='value',approximate=False)
        frame=pd.DataFrame({'date':['2026-08-25','2026-08-26','2026-08-27','2026-08-24'],'value':[1,2,3,np.inf]})
        selected,excluded,_=p.retained(frame,row)
        self.assertEqual(selected.value.tolist(),[1,2]);self.assertEqual(excluded,2)

    def test_conflicting_duplicates_rejected(self):
        row=dict(id='x',date_format='ISO',date_column='date',value_column='value')
        with self.assertRaisesRegex(ValueError,'Conflicting'):
            p.retained(pd.DataFrame({'date':['2026-01-01']*2,'value':[1,2]}),row)
        selected,_,duplicates=p.retained(pd.DataFrame({'date':['2026-01-01']*2,'value':[1,1]}),row)
        self.assertEqual(len(selected),1);self.assertEqual(duplicates,1)

    def test_invalid_value_rejected(self):
        with self.assertRaises(ValueError):p.retained(pd.DataFrame({'date':['2026-01-01'],'value':['bad']}),dict(id='x',date_format='ISO',date_column='date',value_column='value'))

    def test_chart_filter_requires_observed_image_estimate(self):
        row=dict(id='chart',date_format='%d/%m/%Y',date_column='date',value_column='value',approximate=True)
        frame=pd.DataFrame({'date':['01/01/2026','02/01/2026'],'value':[1,2],'Num_Image_Estimates':[0,1]})
        selected,excluded,_=p.retained(frame,row)
        self.assertEqual(selected.value.tolist(),[2]);self.assertEqual(excluded,1)
        with self.assertRaises(ValueError):p.retained(frame.drop(columns='Num_Image_Estimates'),row)

    def test_excel_epochs_and_formula_rejection(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'fixture.xlsx';write_fixture(path)
            frame=p.read_short_xlsx(path,'date','value')
            self.assertEqual(frame.date.iloc[0],pd.Timestamp('2026-08-09'));self.assertEqual(frame.value.iloc[0],39)
            write_fixture(path,date1904=True)
            self.assertEqual(p.read_short_xlsx(path,'date','value').date.iloc[0]-frame.date.iloc[0],pd.Timedelta(days=1462))
            write_fixture(path,formula=True)
            with self.assertRaisesRegex(ValueError,'Formula'):p.read_short_xlsx(path,'date','value')
        self.assertEqual(p.excel_date(1),pd.Timestamp('1900-01-01'))
        with self.assertRaises(ValueError):p.excel_date(60)

    def test_output_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            marker=Path(folder)/'keep';marker.write_text('original')
            with self.assertRaises(FileExistsError):p.main(['--manifest','missing.json','--input','missing.csv','--out',folder])
            self.assertEqual(marker.read_text(),'original')

    def test_manifest_missing_inputs_bad_hash_and_duplicate_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);(root/'research').mkdir();source=root/'private.csv';source.write_text('synthetic')
            a=root/'a.csv';a.write_text('date,value\n2026-01-01,1\n');b=root/'b.csv';b.write_bytes(a.read_bytes())
            expected={'files':[dict(id=n,kind='provider',sha256=p.sha(a)) for n in ['a','b']]}
            (root/'research/provider_inputs_expected.json').write_text(json.dumps(expected));manifest=root/'manifest.json'
            with patch.object(p,'PACKAGE',root),patch.object(p,'INPUT_SHA',p.sha(source)):
                manifest.write_text(json.dumps({'files':{'a':'a.csv'}}))
                with self.assertRaisesRegex(ValueError,'Missing'):p.preflight(manifest,source)
                manifest.write_text(json.dumps({'files':{'a':'a.csv','b':'a.csv'}}))
                with self.assertRaisesRegex(ValueError,'distinct'):p.preflight(manifest,source)
                manifest.write_text(json.dumps({'files':{'a':'a.csv','b':'b.csv'}}));p.preflight(manifest,source)
                b.write_text('changed')
                with self.assertRaisesRegex(ValueError,'SHA-256'):p.preflight(manifest,source)


if __name__=='__main__':unittest.main()
