"""FIH26 member network: 5 synthetic banks (RBIH FinTech Hackathon 2026 data), served next to NFPC/AML/BAF.

prepare.py  builds serving artefacts from the frozen FIH26 contract + trained models (local, federated, fed+PSI, pooled)
api.py      /api/fih26/* endpoints: each bank login sees only its own accounts; admin/RBI see aggregates only
"""
BANKS = {   # bank_id -> display profile (fictional banks of the synthetic dataset)
    "BNK_1HVW7FN4W8": {"user": "sahyadri", "name": "Sahyadri Bank", "short": "Sahyadri", "kind": "Public-sector bank", "mono": "SH"},
    "BNK_39NSYXAQ6V": {"user": "meridian", "name": "Meridian Bank", "short": "Meridian", "kind": "Private bank", "mono": "MR"},
    "BNK_3KC40AK69X": {"user": "unnati", "name": "Unnati Small Finance Bank", "short": "Unnati SFB", "kind": "Small finance bank", "mono": "UN"},
    "BNK_0D317PCJEW": {"user": "deccan", "name": "Deccan Urban Co-operative Bank", "short": "Deccan UCB", "kind": "Urban co-operative bank", "mono": "DC"},
    "BNK_1DKTCR5W5B": {"user": "swift", "name": "Swift Payments Bank", "short": "Swift PB", "kind": "Payments bank", "mono": "SW"},
}
METRIC_BANK = {"BNK_1HVW7FN4W8": "A_Sahyadri", "BNK_39NSYXAQ6V": "B_Meridian", "BNK_3KC40AK69X": "C_Unnati",
               "BNK_0D317PCJEW": "D_Deccan", "BNK_1DKTCR5W5B": "E_Swift"}
SNAPS = {"T1": "2024-09-30", "T2": "2024-11-30", "T3": "2025-05-31", "T4": "2025-12-31"}   # v2 contract; "T4" = today (contract T5)
MODELS = {"L": "Your bank alone", "F": "FedShield federated", "FP": "FedShield + PSI cross-bank", "R1": "Pooled (reference only)"}
