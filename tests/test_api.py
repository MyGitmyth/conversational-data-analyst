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
