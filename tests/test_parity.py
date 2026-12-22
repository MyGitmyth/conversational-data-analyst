import unittest,tempfile
from pathlib import Path
from importlib.util import find_spec
from data_analyst.analytics import seed,plan_question
@unittest.skipUnless(find_spec("duckdb"),"optional DuckDB extra")
class ParityTests(unittest.TestCase):
    def test_cross_engine(self):
        from data_analyst.parity import verify
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/"analytics.sqlite";seed(p)
            for question in ("Total revenue","Show revenue by region","Show orders by month","Average order value for east","Units for analytics","Revenue between 2026-08-01 and 2026-08-31"):
                with self.subTest(question=question):
                    r=verify(p,plan_question(question))
                    self.assertTrue(r["matched"],r)
                    self.assertEqual(r["snapshot_rows"],8)
            with self.assertRaises(ValueError):verify(p,plan_question("Total revenue"),max_rows=2)
    def test_reject_unsupported(self):
        from fastapi.testclient import TestClient
        from data_analyst.api import app
        with TestClient(app) as client:
            self.assertEqual(client.post("/verify",json={"question":"DROP TABLE orders"}).status_code,400)
