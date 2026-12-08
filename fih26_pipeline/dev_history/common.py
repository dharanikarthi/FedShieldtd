import duckdb, os, glob, re
ROOT = r"D:/datasets"
DS = {"D1":"archive (8)","D2-A":"archive (2)","D2-B":"archive (4)","D2-C":"archive (1)",
      "D2-D":"archive","D2-E":"archive (3)","D3":"archive (7)","D4":"archive (6)","D5":"archive (5)"}
BANK = {"BNK_1HVW7FN4W8":"A_Sahyadri_PSB","BNK_39NSYXAQ6V":"B_Meridian_Pvt","BNK_3KC40AK69X":"C_Unnati_SFB",
        "BNK_0D317PCJEW":"D_Deccan_UCB","BNK_1DKTCR5W5B":"E_Swift_PB"}
def p(ds, rel): return f"{ROOT}/{DS[ds]}/{rel}".replace("\\","/")
def con():
    c = duckdb.connect()
    c.execute("SET memory_limit='4GB'; SET threads=4; SET preserve_insertion_order=false;")
    c.execute(f"SET temp_directory='{ROOT}/analysis/tmp'")
    return c
