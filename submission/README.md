# Submissions

- `FIH2026_Idea_Submission_FedShield_updated.pptx`: final idea submission deck (FinTech Innovation Hackathon 2026, Mangaluru). Personal email and phone number removed.
- `FIH2026_Idea_Submission_FedShield_v1.pptx`: first version of the same deck (contact details removed).
- `FedShield.pdf`: one-page summary.
- `nfpc_phase2_submission_24.csv`: our account-level mule scores for the NFPC Phase-2 test set (`account_id, is_mule, suspicious_start, suspicious_end`).

The FIH 2026 leaderboard files are not included (they are id-level files on licensed data). They can be rebuilt with
`fih26_pipeline/submissions/build_leaderboard_files.py`; all their scores are in `results/fih26_final.json`.
