import os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
try:
    from fastapi.testclient import TestClient
    from data_analyst.api import app
    HAS_API=True
except ImportError:HAS_API=False
@unittest.skipUnless(HAS_API,"API extra not installed")
class APITests(unittest.TestCase):
    def test_query_and_unsupported(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{"ANALYTICS_DB":str(Path(d)/"data.sqlite3")}):
            with TestClient(app) as c:
                r=c.post("/ask",json={"question":"total revenue"})
                self.assertEqual(r.status_code,200);self.assertEqual(r.json()["rows"][0]["value"],1050)
                self.assertEqual(c.post("/ask",json={"question":"delete orders"}).status_code,400)
    def test_catalog_and_model_disabled(self):
        with patch.dict(os.environ,{"ENABLE_OLLAMA":"0"}):
            with TestClient(app) as c:
                self.assertIn("Query business metrics",c.get("/").text)
                self.assertIn("revenue",c.get("/catalog").json()["metrics"])
                self.assertEqual(c.post("/ask",json={"question":"revenue","mode":"ollama"}).status_code,503)

class StructuredModelContract(unittest.TestCase):
    def test_schema_sent_and_validated(self):
        from data_analyst.analytics import OllamaPlanner,PLAN_SCHEMA
        import json
        from io import BytesIO
        plan={"metric":"revenue","group_by":None,"region":None,"product":None,"start":None,"end":None,"limit":20}
        response=BytesIO(json.dumps({"message":{"content":json.dumps(plan)}}).encode())
        with patch("urllib.request.urlopen",return_value=response) as req:
            self.assertEqual(OllamaPlanner().plan("total revenue").metric,"revenue")
            self.assertEqual(json.loads(req.call_args.args[0].data)["format"],PLAN_SCHEMA)
    def test_explicit_query_scope_overrides_invented_filters(self):
        from data_analyst.analytics import ground_plan,Plan
        invented=Plan("revenue","region","east","support","2023-01-01","2023-12-31",10)
        self.assertEqual(ground_plan("total revenue",invented),Plan("revenue"))
        self.assertEqual(ground_plan("revenue in the east",invented),Plan("revenue",region="east"))
        with self.assertRaises(ValueError):ground_plan("total orders",invented)
        with self.assertRaises(ValueError):ground_plan("delete orders",Plan("orders"))
        with self.assertRaises(ValueError):ground_plan("tell me a joke",invented)
