# AD Computer Account Hygiene

Tools for finding stale, orphaned, and pre-created Active Directory computer accounts so they can be reviewed and cleaned up.

The tools also find UAC 4128 accounts, which are potential "pre-Windows 2000" (pre2k) computer accounts. These accounts were pre-created with **Assign this computer account as a pre-Windows 2000 computer**, so their password defaults to the lowercase computer name without the trailing `$`. That makes them a credential and privilege-escalation risk.

The workflow has two steps:

1. **`ExportComputerAccounts.ps1`** exports every AD computer account, with hygiene flags, to a CSV.
2. **`ADComputerDashboard.py`** is a Streamlit dashboard for filtering, visualizing, and exporting review lists from that CSV.

>  **Discovery only.** Nothing here changes Active Directory. A high review score does **not** mean an account is safe to disable or delete. Validate every candidate (CMDB, SCCM/Intune, owners, change control) before you act.

---

## Repository contents

| File | Purpose |
|------|---------|
| `ExportComputerAccounts.ps1` | Queries AD and writes `AD_Computer_Account_Inventory.csv` |
| `ADComputerDashboard.py` | Streamlit dashboard that reads the CSV |
| `readme.md` | This file |

---

## Prerequisites

### Export script
- Windows PowerShell 5.1+ on a domain-joined machine
- RSAT **ActiveDirectory** module (`Import-Module ActiveDirectory`)
- An account with read access to computer objects in the domain

### Dashboard
- Python 3.9+
- Packages: `pandas`, `numpy`, `streamlit`, `plotly`

```shell
pip install pandas numpy streamlit plotly
```

---

## Usage

### 1. Export the inventory

From this folder, run:

```powershell
.\ExportComputerAccounts.ps1
```

The script writes `AD_Computer_Account_Inventory.csv` to the current directory and prints a summary:

- Total computer accounts
- Inactive 60+ days or no recorded logon
- Exact UAC 4128
- Potential pre-created candidates

### 2. Launch the dashboard

Keep the CSV in the same folder as the script, then run:

```powershell
python -m streamlit run ADComputerDashboard.py --server.address 127.0.0.1 --server.port 8501
```

Open <http://127.0.0.1:8501> in a browser. Binding to `127.0.0.1` keeps the dashboard local to your machine. That matters because the CSV contains directory data.

To use a CSV from somewhere else, change `CSV_PATH` at the top of `ADComputerDashboard.py`.

---

## Exported fields

Besides standard attributes (name, DNS host name, IP address, OS, dates, description, location, ManagedBy, SPNs, DN, GUID, SID), the export adds these computed flags:

| Field | Meaning |
|-------|---------|
| `DaysInactive` | Days since `LastLogonDate` (blank if never recorded) |
| `Inactive60Days` | 60+ days inactive **or** no recorded logon |
| `NoRecordedLastLogon` | `LastLogonDate` is empty |
| `NoOperatingSystem` | `OperatingSystem` is empty |
| `NoPasswordLastSet` | `PasswordLastSet` is empty |
| `PasswordNotRequired` | UAC flag `32` (PASSWD_NOTREQD) is set |
| `WorkstationTrustAccount` | UAC flag `4096` (WORKSTATION_TRUST_ACCOUNT) is set |
| `ExactUAC4128` | `userAccountControl` is exactly `4128` (4096 + 32) |
| `PotentialPreCreatedCandidate` | PASSWD_NOTREQD + workstation trust, no logon, no password set, and no OS. This usually means an account was pre-staged but never joined. |
| `OrganizationalPath` | Parent OU/container taken from the DN |

> **Note:** `LastLogonDate` comes from `lastLogonTimestamp`, which replicates with a lag of up to about 14 days. Treat inactivity values as approximate.

---

## Dashboard features

### Sidebar filters
- Account state (enabled/disabled)
- Activity status (**default:** inactive 45+ days plus no recorded logon)
- Review bucket
- Exact UAC 4128
- Potential pre-created candidate
- Operating system (**default:** Windows client OSes; server OSes are excluded)
- Minimum review score
- Free-text search across name, DNS name, OU, description, GUID, and DN

### Activity status
`Active under 45 days`, `Inactive 45-59`, `60-89`, `90-179`, `180-364`, `365+ days`, and `No recorded logon`.

### Review buckets (highest priority first)
| Bucket | Rule |
|--------|------|
| A: Strong pre-created candidate | `PotentialPreCreatedCandidate` |
| B: UAC 4128, no logon | Exact 4128 and no recorded logon |
| C: UAC 4128, inactive 60+ days | Exact 4128 and 60+ days inactive |
| D: UAC 4128 review | Exact 4128 |
| E: Inactive 365+ days | 365+ days inactive |
| F: Inactive 60+ days | 60+ days inactive |
| G: Lower priority | Everything else |

### Review score (0-120, used for sorting only)
| Condition | Points |
|-----------|--------|
| Exact UAC 4128 | +30 |
| No recorded logon | +25 |
| Password not required | +20 |
| Inactive 365+ / 180+ / 60+ days | +20 / +15 / +10 |
| No password last set | +15 |
| No operating system | +10 |

### Views
- KPI tiles: total, enabled, inactive 60+/no logon, UAC 4128, pre-created candidates, no recorded logon
- Charts: activity status, review bucket, top operating systems, inactivity histogram, inactivity vs. score scatter, top OUs
- **Pre-created account review** table, downloadable as `AD-Computer-PreCreated-Review.csv`
- **Full drill-down** table, downloadable as `AD-Computer-Accounts-Filtered.csv`

---

## References

- [Diving into Pre-Created Computer Accounts (TrustedSec)](https://www.trustedsec.com/blog/diving-into-pre-created-computer-accounts): background on pre2k accounts and why UAC 4128 matters
- [Pre2k (PatchPot)](https://patchpot.com/pre2k/): pre-Windows 2000 computer account reference

---

