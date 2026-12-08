import pandas as pd, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
T="D:/datasets/reports/tables"; F="D:/datasets/reports/figs"
N={"BNK_1HVW7FN4W8":"A Sahyadri","BNK_39NSYXAQ6V":"B Meridian","BNK_3KC40AK69X":"C Unnati","BNK_0D317PCJEW":"D Deccan","BNK_1DKTCR5W5B":"E Swift"}
m=pd.read_csv(f"{T}/txn_month.csv"); m["bank"]=m.bank.map(N)
p=m.pivot(index="month",columns="bank",values="n").sort_index()/1e6
ax=p.plot(figsize=(10,4.5),marker="o",ms=3); ax.axvline(list(p.index).index("2025-09")+.5,color="grey",ls="--")
ax.text(list(p.index).index("2025-09")+.7,p.values.max()*.95,"train_end 2025-09-30",fontsize=8,color="grey")
ax.set_ylabel("transactions (millions)"); ax.set_title("Harmonised transactions per month per bank (D1)"); plt.tight_layout(); plt.savefig(f"{F}/txn_per_month.png",dpi=120); plt.close()
mb=pd.read_csv(f"{T}/mule_per_bank.csv"); mb["bank"]=mb.bank_id.map(N); mb=mb.sort_values("pct")
fig,ax=plt.subplots(figsize=(7,3.5)); ax.barh(mb.bank,mb.pct,color="#4a6fa5")
for i,(r,n) in enumerate(zip(mb.pct,mb.mule_accts)): ax.text(r,i,f" {r:.2f}% (n={n})",va="center",fontsize=8)
ax.set_xlabel("mule-flagged accounts, % of accounts"); ax.set_title("Mule rate per bank (D1 labels_train)"); plt.tight_layout(); plt.savefig(f"{F}/mule_rate_per_bank.png",dpi=120); plt.close()
fm=pd.read_csv(f"{T}/mule_flag_month.csv"); fr=pd.read_csv(f"{T}/fraud_report_month.csv")
fig,ax=plt.subplots(1,2,figsize=(11,3.5)); ax[0].bar(fm.m,fm.n,color="#4a6fa5"); ax[0].set_title("Mule flags by flag_date month"); ax[0].tick_params(axis="x",rotation=90,labelsize=7)
ax[1].bar(fr.m,fr.n,color="#c0504d"); ax[1].set_title("Reported fraud txns by report month"); ax[1].tick_params(axis="x",rotation=90,labelsize=7)
plt.tight_layout(); plt.savefig(f"{F}/label_timelines.png",dpi=120); plt.close()
s=pd.read_csv(f"{T}/mule_vs_status.csv").sort_values("mule_pct")
fig,ax=plt.subplots(figsize=(7,3.2)); ax.barh(s.status,s.mule_pct,color="#c0504d"); ax.set_xlabel("% mule"); ax.set_title("Mule rate by account status in 2025-12-31 snapshot (leak)")
plt.tight_layout(); plt.savefig(f"{F}/leak_status_vs_mule.png",dpi=120); plt.close()
c=pd.read_csv(f"{T}/txn_chan.csv"); c["bank"]=c.bank.map(N); cp=c.groupby(["bank","channel_std"]).n.sum().unstack(0); cp=cp/cp.sum()*100
ax=cp.T.plot(kind="barh",stacked=True,figsize=(10,4),colormap="tab20"); ax.set_xlabel("% of transactions"); ax.legend(fontsize=7,ncol=2,bbox_to_anchor=(1,1)); ax.set_title("Channel mix per bank")
plt.tight_layout(); plt.savefig(f"{F}/channel_mix.png",dpi=120); plt.close()
s=pd.read_csv(f"{T}/txn_summ.csv"); a=pd.read_csv(f"{T}/accounts_per_bank.csv")
prof=a.merge(mb[["bank_id","mule_accts","pct"]],on="bank_id").merge(s[["bank","n","min_ts","max_ts","pct_credit","pct_bal_null","pct_system","ts_prec"]],left_on="bank_id",right_on="bank")
prof.insert(1,"name",prof.bank_id.map(N)); prof.drop(columns=["bank"]).rename(columns={"n":"txns","pct":"mule_pct"}).to_csv(f"{T}/per_bank_profile.csv",index=False)
print(prof.drop(columns=["bank"]).to_string())
