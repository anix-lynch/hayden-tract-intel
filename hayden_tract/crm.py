from __future__ import annotations

from pathlib import Path

import pandas as pd

CRM_COLUMNS = [
    "Company",
    "Applied",
    "Interview",
    "Recruiter",
    "LinkedIn Contact",
    "Status",
    "Last Contact",
    "Notes",
    "Priority",
]


def write_crm_csv(crm_rows: list[dict], out_path: Path) -> None:
    df = pd.DataFrame(
        [
            {
                "Company": r["company"],
                "Applied": r["applied"],
                "Interview": r["interview"],
                "Recruiter": r["recruiter"],
                "LinkedIn Contact": r["linkedin_contact"],
                "Status": r["status"],
                "Last Contact": r["last_contact"],
                "Notes": r["notes"],
                "Priority": r["priority"],
            }
            for r in crm_rows
        ],
        columns=CRM_COLUMNS,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(out_path, index=False)
