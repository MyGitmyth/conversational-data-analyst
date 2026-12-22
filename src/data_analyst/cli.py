import argparse,json
from pathlib import Path
from .analytics import seed,execute,plan_question,OllamaPlanner
def main():
    p=argparse.ArgumentParser();p.add_argument("question");p.add_argument("--db",type=Path,default=Path(".cache/orders.sqlite3"));p.add_argument("--ollama",action="store_true")
    a=p.parse_args();seed(a.db);plan=OllamaPlanner().plan(a.question) if a.ollama else plan_question(a.question)
    print(json.dumps(execute(a.db,plan),indent=2))
if __name__=="__main__":main()
