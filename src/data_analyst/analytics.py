"""Constrained semantic planning: user/model text never becomes raw SQL."""
from dataclasses import dataclass,asdict
from datetime import date
from pathlib import Path
import json,re,sqlite3
METRICS={"revenue":"SUM(amount_cents)","orders":"COUNT(*)","units":"SUM(units)","average_order_value":"AVG(amount_cents)"}
DIMENSIONS={"region":"region","product":"product","month":"substr(order_date,1,7)"}
REGIONS={"east","west","central"}
PRODUCTS={"analytics","storage","support"}
@dataclass(frozen=True)
class Plan:
    metric:str
    group_by:str|None=None
    region:str|None=None
    product:str|None=None
    start:str|None=None
    end:str|None=None
    limit:int=20

def validate(payload:dict)->Plan:
    if not isinstance(payload,dict):raise ValueError("Plan must be an object")
    allowed=set(Plan.__dataclass_fields__)
    if set(payload)-allowed:raise ValueError("Unsupported plan fields")
    if 'metric' not in payload or any(payload.get(k) is not None and not isinstance(payload[k],str) for k in ('metric','group_by','region','product','start','end')):
        raise ValueError('Invalid plan fields')
    p=Plan(**payload)
    if p.metric not in METRICS or p.group_by not in {*DIMENSIONS,None}:raise ValueError("Unsupported metric or dimension")
    if p.region not in {*REGIONS,None} or p.product not in {*PRODUCTS,None}:raise ValueError("Unsupported filter value")
    if type(p.limit) is not int or not 1<=p.limit<=100:raise ValueError("Limit must be 1–100")
    for d in [p.start,p.end]:
        if d is not None:
            if not isinstance(d,str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",d):raise ValueError("Date must be YYYY-MM-DD")
            date.fromisoformat(d)
    if p.start and p.end and p.start>p.end:raise ValueError("Dates are reversed")
    return p

def plan_question(question:str)->Plan:
    if not question.strip() or len(question)>2000:raise ValueError("Enter a bounded question")
    s=question.lower()
    metric=None
    if "average order" in s or "aov" in s:metric="average_order_value"
    elif re.search(r"\b(revenue|sales)\b",s):metric="revenue"
    elif re.search(r"\b(units|quantity)\b",s):metric="units"
    elif re.search(r"\b(orders|transactions)\b",s):metric="orders"
    if not metric:raise ValueError("Clarify metric: revenue, orders, units, or average order value")
    choices=[x for x in DIMENSIONS if re.search(r"\bby "+x+r"\b",s)]
    if len(choices)>1:raise ValueError("Choose a single grouping dimension")
    dates=re.findall(r"\b\d{4}-\d{2}-\d{2}\b",s)
    if len(dates) not in (0,2):raise ValueError("Specify both start and end dates")
    region=[x for x in REGIONS if re.search(r"\b"+x+r"\b",s)]
    product=[x for x in PRODUCTS if re.search(r"\b"+x+r"\b",s)]
    if len(region)>1 or len(product)>1:raise ValueError("Choose one region/product filter")
    # Reject ambiguous requests instead of silently ignoring unsupported conditions.
    if re.search(r"\b(delete|drop|update|insert|refunds|profit|margin|customer|customers)\b",s):
        raise ValueError("Request includes unsupported operation or metric")
    return validate({"metric":metric,"group_by":choices[0] if choices else None,"region":region[0] if region else None,"product":product[0] if product else None,"start":dates[0] if dates else None,"end":dates[1] if dates else None})

def compile_sql(p:Plan)->tuple[str,list]:
    p=validate(asdict(p))
    group=DIMENSIONS.get(p.group_by)
    sql="SELECT "+(group+" AS dimension, " if group else "")+METRICS[p.metric]+" AS value FROM orders WHERE status='completed'"
    args=[]
    for column,value,op in [("region",p.region,"="),("product",p.product,"="),("order_date",p.start,">="),("order_date",p.end,"<=")]:
        if value is not None:
            sql+=f" AND {column}{op}?";args.append(value)
    if group:sql+=f" GROUP BY {group} ORDER BY value DESC, dimension"
    sql+=" LIMIT ?";args.append(p.limit)
    return sql,args

def seed(path:Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS orders(id INTEGER PRIMARY KEY,order_date TEXT,region TEXT,product TEXT,units INTEGER,amount_cents INTEGER,status TEXT);
        """)
        db.executemany("INSERT OR IGNORE INTO orders VALUES(?,?,?,?,?,?,?)",[
          (1,"2026-01-02","east","analytics",2,20000,"completed"),(2,"2026-01-12","west","storage",1,5000,"completed"),
          (3,"2026-02-03","east","support",3,15000,"completed"),(4,"2026-02-20","central","analytics",1,10000,"completed"),
          (5,"2026-03-01","west","analytics",4,40000,"completed"),(6,"2026-03-02","east","storage",2,10000,"completed"),
          (7,"2026-03-15","west","support",2,10000,"cancelled"),(8,"2026-03-21","central","support",1,5000,"completed")])

def execute(path:Path,p:Plan)->dict:
    sql,args=compile_sql(p)
    uri=path.resolve().as_uri()+"?mode=ro"
    db=sqlite3.connect(uri,uri=True,timeout=2)
    try:
        db.execute("PRAGMA query_only=ON")
        def authorize(action,a,b,source,trigger):
            if action==sqlite3.SQLITE_SELECT:return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_READ and a=="orders":return sqlite3.SQLITE_OK
            if action==sqlite3.SQLITE_FUNCTION and b in {"sum","count","avg","substr"}:return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY
        db.set_authorizer(authorize)
        calls=0
        def progress():
            nonlocal calls
            calls+=1
            return int(calls>500)
        db.set_progress_handler(progress,1000)
        cursor=db.execute(sql,args)
        rows=[dict(zip([d[0] for d in cursor.description],row)) for row in cursor]
        currency=p.metric in {"revenue","average_order_value"}
        for row in rows:
            if currency and row["value"] is not None:row["value"]=round(row["value"]/100,2)
        return {"status":"ok","plan":asdict(p),"sql":sql,"parameters":args,"rows":rows,"unit":"USD" if currency else "count","definition":"Completed orders only; USD converted from integer cents.", "chart":{"type":"bar" if p.group_by else "number","dimension":p.group_by,"metric":p.metric}}
    finally:db.close()

PLAN_SCHEMA={
    "type":"object","additionalProperties":False,
    "properties":{
        "metric":{"enum":[*METRICS,None]},
        "group_by":{"enum":[*DIMENSIONS,None]},
        "region":{"enum":[*sorted(REGIONS),None]},
        "product":{"enum":[*sorted(PRODUCTS),None]},
        "start":{"type":["string","null"]},"end":{"type":["string","null"]},
        "limit":{"type":"integer","minimum":1,"maximum":100}
    },
    "required":["metric","group_by","region","product","start","end","limit"]
}
class OllamaPlanner:
    """Optional local model returns a typed plan, never executable SQL."""
    def __init__(self,model="qwen3:4b"):self.model=model
    def plan(self,question):
        from urllib.request import Request,urlopen
        body={"model":self.model,"stream":False,"format":PLAN_SCHEMA,"think":False,
              "messages":[{"role":"system","content":"Map the question to an analytics plan: revenue is total sales, orders is count of completed orders, units is quantity, average_order_value is average sales per order. Set group_by only for a requested grouping. Set region/product only for explicit filters. Copy explicit ISO dates; use null for unused filters/dimensions. Use limit 20 unless requested. Use null metric if unsupported. Never generate SQL."},{"role":"user","content":question}],
              "options":{"temperature":0,"num_predict":250}}
        req=Request("http://127.0.0.1:11434/api/chat",data=json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        with urlopen(req,timeout=60) as response:payload=json.loads(json.load(response)["message"]["content"])
        return validate(payload)
