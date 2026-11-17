from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'test.sqlite'
        self.connection=app.initialize_database(self.path)
        self.connection.row_factory=sqlite3.Row

    def tearDown(self):
        self.connection.close();self.tmp.cleanup()

    def pack(self,ident,built='2026-01-12T09:00:00'):
        self.connection.execute('INSERT INTO packs VALUES (?,?,?)',(ident,built,'TEST'))

    def inspection(self,ident,stage,attempt,result):
        self.connection.execute('INSERT INTO inspections(pack_id,stage,attempt_no,inspected_at,result,defect_code) VALUES (?,?,?,?,?,?)',(ident,stage,attempt,f'2026-01-12T10:{attempt:02d}:00',result,'DEFECT' if result=='FAIL' else None))

    def test_retests_do_not_inflate_production_denominator(self):
        for ident in ('A','B'):self.pack(ident)
        for stage in app.REQUIRED_STAGES:
            self.inspection('A',stage,1,'PASS')
            self.inspection('B',stage,1,'FAIL' if stage=='weld' else 'PASS')
        self.inspection('B','weld',2,'FAIL');self.inspection('B','weld',3,'PASS')
        result=app.summarize(self.connection)
        stats=result['summary']
        self.assertEqual(stats['completed_packs'],2)
        self.assertEqual(stats['inspection_events'],8)
        self.assertEqual(stats['first_pass_yield_pct'],50)
        self.assertEqual(stats['final_pass_yield_pct'],100)
        self.assertEqual(stats['retested_packs'],1)
        self.assertEqual(result['defects'][0]['failed_events'],2)
        self.assertEqual(result['defects'][0]['affected_packs'],1)

    def test_missing_stage_never_counts_as_pass(self):
        self.pack('PENDING');self.inspection('PENDING','assembly',1,'PASS')
        result=app.summarize(self.connection)
        self.assertEqual(result['summary']['completed_packs'],0)
        self.assertIsNone(result['summary']['first_pass_yield_pct'])
        self.assertEqual(result['pack_summary'][0]['state'],'PENDING')
        self.assertEqual(result['pack_summary'][0]['missing_stages'],['weld','eol'])

    def test_numeric_attempt_order_and_latest_failure(self):
        self.pack('A')
        for stage in app.REQUIRED_STAGES:self.inspection('A',stage,1,'PASS')
        self.inspection('A','weld',3,'FAIL')
        self.inspection('A','weld',2,'PASS')
        result=app.summarize(self.connection)
        self.assertEqual(result['summary']['first_pass_yield_pct'],100)
        self.assertEqual(result['summary']['final_pass_yield_pct'],0)
        self.assertEqual(result['pack_summary'][0]['state'],'FAIL')

    def test_date_cohort_inclusive(self):
        self.pack('A','2026-01-12T23:59:59');self.pack('B','2026-01-13T00:00:00')
        result=app.summarize(self.connection,'2026-01-12','2026-01-12')
        self.assertEqual([p['pack_id'] for p in result['pack_summary']],['A'])
        with self.assertRaises(ValueError):app.summarize(self.connection,'2026-01-15','2026-01-01')

    def test_cell_trace_join_and_unique_assignment(self):
        self.pack('A');self.pack('B')
        self.connection.execute('INSERT INTO cells VALUES (?,?,?,?,?)',('C1','L1','2026-01-10',3.3,1.6))
        self.connection.execute('INSERT INTO pack_cells VALUES (?,?,?)',('A','C1',1))
        trace=app.pack_trace(self.connection,'A')
        self.assertEqual(trace['cells'][0]['lot_id'],'L1')
        with self.assertRaises(sqlite3.IntegrityError):self.connection.execute('INSERT INTO pack_cells VALUES (?,?,?)',('B','C1',1))

    def test_trace_filenames_do_not_allow_traversal(self):
        name=app.trace_filename('../../A/한글')
        self.assertNotIn('/',name);self.assertNotIn('..',name)
        self.assertNotEqual(name,app.trace_filename('../../A/다름'))

    def test_demo_metrics_and_read_only_source(self):
        demo=app.seed_demo(Path(self.tmp.name)/'demo.sqlite')
        reader=app.open_read_only(demo)
        try:
            stats=app.summarize(reader)['summary']
            self.assertEqual(stats['total_packs'],24)
            self.assertEqual(stats['completed_packs'],22)
            self.assertEqual(stats['first_pass_packs'],15)
            self.assertEqual(stats['final_pass_packs'],20)
            self.assertEqual(stats['pending_pipeline_packs'],2)
            self.assertEqual(stats['retested_packs'],5)
            with self.assertRaises(sqlite3.OperationalError):reader.execute("DELETE FROM packs")
        finally:reader.close()


if __name__=='__main__':unittest.main()
