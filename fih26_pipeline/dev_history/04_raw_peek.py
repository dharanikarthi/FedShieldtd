import sys, re; sys.path.insert(0, r"D:/datasets/analysis")
from common import *
import pandas as pd
c=con(); c.execute("SET memory_limit='2GB'"); T=f"{ROOT}/reports/tables"
pd.set_option('display.width',250)
RAW={"A_ledger":("D2-A","raw_export/ledger"),"A_upi":("D2-A","raw_export/upi_switch_log"),
     "B_txn":("D2-B","raw_export/transactions"),"B_upi":("D2-B","raw_export/upi_txn"),"B_bal":("D2-B","raw_export/daily_balance"),
     "C_ledger":("D2-C","raw_export/ledger"),"D_ledger":("D2-D","raw_export/ledger"),"E_hub":("D2-E","raw_export/hub_log")}
def mask(s):
    if not isinstance(s,str): return s
    return re.sub(r"[A-Za-z0-9]", lambda m:"#" if m.group().isdigit() else "x", s[:2]) + "*"*max(0,len(s)-2) if len(s)>4 else s
PII=re.compile(r"acct|acno|account|vpa|cif|cust|rrn|ref|name|narr|desc|partic|remark|voucher|ifsc|jrnl|user",re.I)
rows=[]
for k,(ds,rel) in RAW.items():
    path=f"{ROOT}/{DS[ds]}/{rel}/*.parquet"
    df=c.execute(f"select * from read_parquet('{path}') using sample 5 rows").df()
    shown=df.copy()
    for col in shown.columns:
        if PII.search(col): shown[col]=shown[col].map(mask)
    print(f"\n##### {k}\n", shown.to_string(max_colwidth=28))
    # low-cardinality columns: distinct values on first file only
    first=sorted(glob.glob(path))[0].replace("\\","/")
    for col in df.columns:
        if PII.search(col) and col not in ("dr_cr","leg_dir"): continue
        r=c.execute(f"select approx_count_distinct(\"{col}\"), avg((\"{col}\" is null)::int)*100, min(\"{col}\")::varchar, max(\"{col}\")::varchar from (select \"{col}\" from '{first}' limit 2000000)").fetchone()
        top=""
        if r[0]<=40:
            top="; ".join(f"{a}={b}" for a,b in c.execute(f"select \"{col}\"::varchar, count(*) from (select \"{col}\" from '{first}' limit 2000000) group by 1 order by 2 desc limit 25").fetchall())
        rows.append([k,col,str(df[col].dtype),r[0],round(r[1],2),r[2],r[3],top])
pd.DataFrame(rows,columns=["table","column","dtype","approx_distinct","null_pct","min","max","top_values(first 2M rows)"]).to_csv(f"{T}/raw_column_profile.csv",index=False)
print(pd.DataFrame(rows).to_string(max_colwidth=120))
