import sys; sys.path.insert(0, r"D:/datasets/analysis")
from common import *
import pyarrow.parquet as pq, csv, collections
c = con()
rows=[]; schema=[]
for ds, d in DS.items():
    files = [f for f in glob.glob(f"{ROOT}/{d}/**/*", recursive=True) if os.path.isfile(f)]
    tables = collections.defaultdict(list)
    for f in files:
        rel = os.path.relpath(f, f"{ROOT}/{d}").replace("\\","/")
        with open(f,'rb') as fh: head=fh.read(4)
        fmt = "parquet" if head==b"PAR1" else ("zip" if head[:2]==b"PK" else os.path.splitext(f)[1][1:] or "other")
        t = re.sub(r"/part-\d+\.parquet$","",rel); t=re.sub(r"/month=[^/]+","",t); t=re.sub(r"/bank_id=[^/]+","",t)
        t = re.sub(r"-\d{3}\.parquet$","-*.parquet",t)
        tables[(t,fmt)].append(f)
    for (t,fmt),fs in sorted(tables.items()):
        size=sum(os.path.getsize(f) for f in fs); nrows=None; ncol=None; comp=""
        if fmt=="parquet":
            md=[pq.ParquetFile(f) for f in fs]; nrows=sum(m.metadata.num_rows for m in md)
            s=md[0].schema_arrow; ncol=len(s); comp=md[0].metadata.row_group(0).column(0).compression
            for fld in s: schema.append([ds,t,fld.name,str(fld.type)])
        rows.append([ds,DS[ds],t,fmt,comp,len(fs),round(size/1e6,1),nrows,ncol])
with open(f"{ROOT}/reports/tables/inventory.csv","w",newline="") as fh:
    w=csv.writer(fh); w.writerow(["dataset","folder","table","format","compression","n_files","size_mb","rows","n_cols"]); w.writerows(rows)
with open(f"{ROOT}/reports/tables/schemas.csv","w",newline="") as fh:
    w=csv.writer(fh); w.writerow(["dataset","table","column","type"]); w.writerows(schema)
for r in rows: print(r)
