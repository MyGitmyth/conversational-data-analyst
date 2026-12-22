import json,tempfile
from pathlib import Path
from data_analyst.analytics import seed,execute,plan_question
cases=[("total revenue",1050),("count orders",7),("revenue east",450),("average order value",150),("revenue 2026-01-01 to 2026-01-31",250),("units",14),("sales central",150)]
with tempfile.TemporaryDirectory() as d:
    db=Path(d)/"orders.sqlite3";seed(db)
    rows=[]
    for q,expected in cases:
        answer=execute(db,plan_question(q))["rows"][0]["value"]
        rows.append({"question":q,"expected":expected,"actual":answer,"passed":answer==expected})
    print(json.dumps(rows,indent=2))
    assert all(x["passed"] for x in rows)
