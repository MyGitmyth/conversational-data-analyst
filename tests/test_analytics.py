import unittest,tempfile,sqlite3
from pathlib import Path
from data_analyst.analytics import *
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup);self.db=Path(self.t.name)/"orders.sqlite3";seed(self.db)
    def ask(self,q):return execute(self.db,plan_question(q))
    def test_revenue(self):self.assertEqual(self.ask("total revenue")["rows"][0]["value"],1050)
    def test_orders(self):self.assertEqual(self.ask("count orders")["rows"][0]["value"],7)
    def test_by_region(self):self.assertEqual(self.ask("revenue by region")["rows"],[{"dimension":"east","value":450},{"dimension":"west","value":450},{"dimension":"central","value":150}])
    def test_region(self):self.assertEqual(self.ask("sales in east")["rows"][0]["value"],450)
    def test_dates(self):self.assertEqual(self.ask("revenue 2026-01-01 to 2026-01-31")["rows"][0]["value"],250)
    def test_aov(self):self.assertEqual(self.ask("average order value")["rows"][0]["value"],150)
    def test_month(self):self.assertEqual(len(self.ask("units by month")["rows"]),3)
    def test_invalid_metric(self):
        with self.assertRaises(ValueError):plan_question("calculate profit")
    def test_write_rejected(self):
        with self.assertRaises(ValueError):plan_question("drop orders")
    def test_injection_field(self):
        with self.assertRaises(ValueError):validate({"metric":"revenue","group_by":"region; DROP TABLE orders"})
    def test_parameters_bound(self):
        result=self.ask("revenue east")
        self.assertIn("region=?",result["sql"]);self.assertEqual(result["parameters"][0],"east")
    def test_invalid_date(self):
        with self.assertRaises(ValueError):plan_question("sales 2026-02-30 to 2026-03-01")
    def test_unknown_extra_field(self):
        with self.assertRaises(ValueError):validate({"metric":"revenue","sql":"DELETE FROM orders"})
    def test_seed_idempotent(self):
        seed(self.db);self.assertEqual(self.ask("count orders")["rows"][0]["value"],7)
if __name__=="__main__":unittest.main()
