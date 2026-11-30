# Rasuwa Flood Response – UNICEF WASH Nepal Dashboard

Streamlit dashboard that tracks **weekly WASH progress against targets** and **people reached by each activity, by Palika**
(Gosaikunda, Uttargaya, Kalika, Aamachhodingmo), calculated from the 5W Data Entry sheet.

## What's in this repo
| File | What it is |
|---|---|
| `app.py` | The dashboard |
| `data/rasuwa_5w.xlsx` | The 5W Data Entry workbook the dashboard reads (replace it to update the numbers – keep the same file name) |
| `data/targets.csv` | PD indicator targets (W1–W6), how each is calculated; partner-reported ones have an `achieved_manual` column |
| `data/project_info.json` | Project facts from the PD (title, partner, period, Palikas, objective, approach) |
| `data/pd_activities.csv` | PD workplan activities with planned quantities |
| `data/cluster_weekly.csv` + `data/cluster_weekly_info.json` | Weekly WASH Result Update (Bhotekoshi Floods) by Palika, as submitted – edit these to update that table |
| `data/indicator_reference.csv` | Nepal WASH Activity & Indicator Reference (25 Sep 2026): codes, standard indicators, units |
| `requirements.txt` | Python packages |
| `.streamlit/config.toml` | Theme |

## How the indicators are counted
- Activities are mapped to indicators by their reference codes (e.g. W2 water access = tanks, trucking, treatment, chlorination, repairs, testing; buckets/jerrycans/Piyush/filters count only under WASH supplies).
- MHM counts women only; WASH supplies counts each person once even if they got a kit, a bucket and Piyush.
- The same families reported under several activities (same Palika, ward, place, date and number of people) count once.
- Repeated 5W entries are left out.
- Water-quality testing (EW6) counts only where the remarks say E. coli was not found, or the site has since been chlorinated (EW5).
- "This week" = activity start date within the Friday-to-Friday reporting week.

## Run locally
```
pip install -r requirements.txt
streamlit run app.py
```
