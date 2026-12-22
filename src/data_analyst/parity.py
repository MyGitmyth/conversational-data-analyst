"""Independent DuckDB execution of the validated plan over a bounded SQLite snapshot."""
import sqlite3
import tempfile
from pathlib import Path
from .analytics import Plan, compile_sql, execute

def verify(path: Path, plan: Plan, max_rows=10000):
    import duckdb
    if not 1<=max_rows<=100000: raise ValueError("Invalid snapshot limit")
    sql,params=compile_sql(plan)
    # A single read-only source transaction supplies the exact same rows to both engines.
    source=sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)
    try:
        source.execute("BEGIN")
        rows=source.execute("SELECT id,order_date,region,product,units,amount_cents,status FROM orders LIMIT ?",(max_rows+1,)).fetchall()
    finally:
        source.close()
    if len(rows)>max_rows: raise ValueError("Verification snapshot exceeds bounded row limit")
    schema="CREATE TABLE orders(id BIGINT PRIMARY KEY,order_date VARCHAR,region VARCHAR,product VARCHAR,units BIGINT,amount_cents BIGINT,status VARCHAR)"
    with tempfile.TemporaryDirectory() as temp:
        copy=Path(temp)/"snapshot.sqlite"
        with sqlite3.connect(copy) as db:
            db.execute(schema);db.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)",rows)
        expected=execute(copy,plan)
    engine=duckdb.connect(":memory:",config={"enable_external_access":"false","threads":"1","memory_limit":"256MB"})
    try:
        engine.execute(schema)
        if rows: engine.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?)",rows)
        cursor=engine.execute(sql,params)
        columns=[d[0] for d in cursor.description]
        actual=[dict(zip(columns,row)) for row in cursor.fetchall()]
        if plan.metric in {"revenue","average_order_value"}:
            for row in actual:
                if row["value"] is not None: row["value"]=round(row["value"]/100,2)
        return {"matched":expected["rows"]==actual,"snapshot_rows":len(rows),
                "sqlite_rows":expected["rows"],"duckdb_rows":actual,"sql":sql,"parameters":params,
                "duckdb_version":duckdb.__version__}
    finally:
        engine.close()
