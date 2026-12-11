"""Rasuwa Flood Response – UNICEF WASH: People Reached Dashboard (Streamlit)."""
import io
import re
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(page_title="Rasuwa Flood – UNICEF WASH Nepal", page_icon="💧", layout="wide")

PALIKAS = ["Gosaikunda", "Uttargaya", "Kalika", "Aamachhodingmo"]
PAL_COLORS = {"Gosaikunda": "#2E75B6", "Uttargaya": "#ED7D31", "Kalika": "#70AD47", "Aamachhodingmo": "#7F5FA8"}
GROUP_COLORS = {"Water": "#2E75B6", "Sanitation": "#70AD47", "Hygiene": "#ED7D31", "Other WASH": "#7F7F7F"}

# The 57 activities in the column N dropdown of the 5W template (same order)
ACTIVITIES = [
    "Emergency water provision - Water trucking", "Emergency water provision - Bottled/jar water",
    "Emergency water provision - Temporary water distribution point", "Emergency water provision - Mobile water treatment/purification",
    "Community water storage - Tank", "Community water storage - Bladder", "Community water storage - Reservoir / communal storage",
    "Household water treatment - Chlorination products", "Household water treatment - Filter / purifier",
    "Household water storage - Jerrycan", "Household water storage - Bucket / container with lid",
    "Household water storage - Other household water container", "Water treatment - System/source chlorination",
    "Water treatment - Tank chlorination", "Water treatment - Communal treatment",
    "Water-quality monitoring - Routine water-quality testing", "Water-quality monitoring - Free residual chlorine monitoring",
    "Water-quality monitoring - Microbiological testing", "Water supply system/source - New construction",
    "Water supply system/source - Repair", "Water supply system/source - Rehabilitation", "Water supply system/source - Reconstruction",
    "Water supply system/source - Extension / upgrade", "Water supply system/source - Solarization",
    "Water system operation & maintenance support", "Recharge pond construction / rehabilitation", "Rainwater harvesting system",
    "Groundwater recharge", "Water source / catchment protection", "Emergency sanitation - Temporary toilet",
    "Emergency sanitation - Portable toilet", "Emergency sanitation - Communal latrine", "Sanitation facility - New construction",
    "Sanitation facility - Repair / rehabilitation", "Sanitation facility - Reconstruction / upgrade",
    "Handwashing facility - Installation / rehabilitation", "Bathing facility - Installation / rehabilitation",
    "Desludging / faecal sludge management", "Solid waste collection and removal", "Solid waste disposal support",
    "Drainage cleaning / repair", "Environmental cleaning / disinfection", "Community clean-up / debris removal",
    "Vector control - Environmental management", "Vector control - Spraying / larval control",
    "Hygiene supplies - Standard hygiene kit", "Hygiene supplies - MHM / dignity kit",
    "Hygiene supplies - Household cleaning/hygiene package", "Hygiene supplies - Other essential hygiene items",
    "Hygiene promotion - General hygiene", "Hygiene promotion - Handwashing",
    "Hygiene promotion - Water safety / household water treatment", "Hygiene promotion - Cholera prevention",
    "Hygiene promotion - Food hygiene", "Hygiene promotion - MHM",
    "WASH communication materials - Production / distribution", "Other WASH activity - specify",
]


REF_PATH = Path(__file__).parent / "data" / "indicator_reference.csv"
REF = pd.read_csv(REF_PATH) if REF_PATH.exists() else pd.DataFrame(columns=["area", "parent_code", "parent", "code", "activity", "indicator", "unit"])
REF_BY_ACT = REF.set_index("activity").to_dict("index")


if len(REF):
    ACTIVITIES = REF["activity"].tolist()


def group_of(a: str) -> str:
    """WASH Area from the Nepal WASH Activity & Indicator Reference (25 Sep 2026)."""
    r = REF_BY_ACT.get(str(a))
    if r:
        return r["area"]
    return "Other WASH"


def code_of(a: str) -> str:
    r = REF_BY_ACT.get(str(a))
    return r["code"] if r else "–"


# --------------------------------------------------------------------------- data loading
COLS = {  # our name -> words that identify the column header in the 5W sheet
    "palika": ["MUNICIPALITY"], "ward": ["WARD"], "location": ["TYPE SPECIFIC LOCATION"],
    "activity": ["ACTIVITY"], "description": ["ACTIVITY DESCRIPTION"],
    "hh_reached": ["HOUSEHOLDS REACHED"], "people_targeted": ["PEOPLE TARGETED"],
    "people": ["TOTAL NUMBER OF BENEFICIARIES REACHED"],
    "girls": ["GIRLS"], "boys": ["BOYS"], "women": ["WOMEN (18"], "men": ["MEN  (18", "MEN (18"],
    "pwd": ["PEOPLE WITH DISABILITIES"], "status": ["ACTIVITY STATUS"], "start": ["ACTIVITY START DATE"],
    "act_indicator": ["ACTIVITY INDICATOR"], "act_unit": ["ACTIVITY INDICATOR UNIT"], "act_reached": ["ACTIVITY REACHED"],
    "items_dist": ["NUMBER OF RELIEF ITEMS DISTRIBUTED"],
    "notes": ["NOTES"], "gps": ["GPS LOCATION"], "remarks": ["REMARK"],
}


def _find_cols(header):
    h = [str(x).strip().upper() if x is not None else "" for x in header]
    out = {}
    for key, keys in COLS.items():
        for i, name in enumerate(h):
            if key == "activity" and name != "ACTIVITY":
                continue
            if key == "men" and name.startswith("WOMEN"):
                continue
            if any(name.startswith(k.upper()) for k in keys):
                out[key] = i
                break
    return out


def parse_date(v):
    """Dates in the 5W sheet come as real dates or typed text like 23/11/2026 or 13.09.2026."""
    if v is None or v is pd.NaT or (isinstance(v, float) and pd.isna(v)):
        return pd.NaT
    if isinstance(v, (pd.Timestamp,)) or hasattr(v, "year"):
        return pd.Timestamp(v).normalize()
    t = str(v).strip()
    for f in ("%d/%m/%Y", "%d.%m.%Y", "%d-%m-%Y", "%Y-%m-%d", "%Y/%m/%d", "%d %b %Y", "%d-%b-%Y"):
        try:
            return pd.Timestamp(pd.to_datetime(t, format=f))
        except (ValueError, TypeError):
            pass
    return pd.NaT


def ecoli_result(t: str) -> str:
    """Read the E. coli result from a remark: 'found', 'absent' or 'unknown'."""
    t = re.sub(r"e\s*[.\-]?\s*coli", "e coli", str(t).lower())
    t = t.replace("e.coli", "e coli").replace("e-coli", "e coli").replace("ecoli", "e coli")
    if "coli" not in t:
        return "absent" if re.search(r"all parameters? (was|were|are|is) (with)?in", t) and not re.search(r"exc?ep?t", t) else "unknown"
    if re.search(r"(exc?ep?t|expect)\w*\s+(for\s+)?e coli", t) or re.search(
            r"e coli[^.|]{0,40}(detected|present|positive|found|fail|not within|exceed|contamin)", t) and not re.search(
            r"e coli[^.|]{0,40}(not detected|not present|not found|absent|negative|nil|\b0\b)", t):
        return "found"
    if re.search(r"e coli[^.|]{0,40}(not detected|not present|not found|absent|negative|nil|\b0\b|within)", t):
        return "absent"
    return "unknown"


GENERIC = {"yojana", "dwss", "khanepani", "source", "water", "school", "ward", "spring", "system", "supply", "tank", "tanki",
           "storage", "sano", "thulo", "the", "and", "for", "with", "wsuc", "chlorination", "disinfection", "jibjibe",
           "jibejibe", "hospital", "khola", "community", "site"}


def site_words(t: str) -> set:
    return {w for w in re.findall(r"[a-z]{4,}", str(t).lower()) if w not in GENERIC}


@st.cache_data(show_spinner="Reading the 5W sheet…")
def load(file_bytes: bytes) -> pd.DataFrame:
    xl = pd.ExcelFile(io.BytesIO(file_bytes))
    sheet = next((s for s in xl.sheet_names if "5W" in s.upper()), xl.sheet_names[0])
    raw = pd.read_excel(xl, sheet_name=sheet, header=None)
    hdr_row = next(i for i in range(min(30, len(raw)))
                   if {"MUNICIPALITY", "ACTIVITY"} <= {str(x).strip().upper() for x in raw.iloc[i]})
    idx = _find_cols(raw.iloc[hdr_row].tolist())
    body = raw.iloc[hdr_row + 1:]
    df = pd.DataFrame({k: body.iloc[:, i].values for k, i in idx.items()})
    df["sheet_row"] = body.index + 1  # Excel row number
    df = df[df["palika"].notna() & (df["palika"].astype(str).str.strip() != "")].copy()
    df["palika"] = (df["palika"].astype(str).str.replace("Gaunpalika", "", regex=False)
                    .str.replace("Rural Municipality", "", regex=False).str.strip())
    df["activity"] = df["activity"].fillna("(activity not selected)").astype(str).str.strip()
    df["group"] = df["activity"].map(group_of)
    for c in ["hh_reached", "people_targeted", "people", "girls", "boys", "women", "men", "pwd", "act_reached", "items_dist"]:
        if c not in df:
            df[c] = 0
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    df["status"] = df.get("status", pd.Series("", index=df.index)).fillna("Not set").astype(str).str.strip()
    df["ward"] = df.get("ward", pd.Series("", index=df.index)).apply(
        lambda v: "?" if isinstance(v, pd.Timestamp) else ("" if pd.isna(v) else str(v)))
    df["start_raw"] = df.get("start", pd.Series("", index=df.index)).astype(str).str.strip()
    df["start"] = df.get("start", pd.Series(None, index=df.index)).map(parse_date)
    df["code"] = df["activity"].map(code_of)
    df["std_indicator"] = df["activity"].map(lambda a: REF_BY_ACT.get(a, {}).get("indicator", ""))
    df["std_unit"] = df["activity"].map(lambda a: REF_BY_ACT.get(a, {}).get("unit", ""))
    # output quantity for the standard indicator: Households -> households reached; otherwise ACTIVITY REACHED,
    # falling back to NUMBER OF RELIEF ITEMS DISTRIBUTED (kits, facilities, materials...)
    is_hh = df["std_unit"].str.strip().str.lower() == "households"
    other = df["act_reached"].where(df["act_reached"] > 0, df["items_dist"])
    df["output"] = df["hh_reached"].where(is_hh, other)
    for c in ["description", "location", "act_indicator"]:
        df[c] = df.get(c, pd.Series("", index=df.index)).fillna("").astype(str).str.strip()

    # --- repeated entries: same Palika, ward, activity, description, numbers and start date
    key = ["palika", "ward", "activity", "people", "hh_reached", "girls", "boys", "women", "men"]
    df["_desc"] = df["description"].str.lower().str.replace(r"\s+", " ", regex=True)
    df["_start"] = df["start"].astype(str)
    dup = df.duplicated(key + ["_desc", "_start"], keep="first") & (df["people"] > 0)
    # same numbers but a different named site = a real separate activity, keep it
    loc_norm = df["location"].str.lower().str.replace(r"[^a-z]", "", regex=True)
    first_loc = df.groupby(key + ["_desc", "_start"])["location"].transform(
        lambda s: s.str.lower().str.replace(r"[^a-z]", "", regex=True).iloc[0])
    different_site = (loc_norm != "") & (first_loc != "") & (loc_norm != first_loc)
    df["repeat"] = dup & ~different_site
    # entries the partner confirmed are separate activities even though they look identical (data/confirmed_not_repeats.csv)
    _nr = Path(__file__).parent / "data" / "confirmed_not_repeats.csv"
    if _nr.exists():
        for _, c in pd.read_csv(_nr, dtype=str).fillna("").iterrows():
            ok = ((df["palika"] == c["palika"]) & (df["code"] == c["code"])
                  & (df["people"] == float(c["people"])) & (df["_start"].str[:10] == c["start"]))
            df.loc[ok, "repeat"] = False
            # give each confirmed copy its own site key so it is counted as a separate place
            extra = df.index[ok][1:]
            df.loc[extra, "location"] = df.loc[extra, "location"] + " (separate site, row " + df.loc[extra, "sheet_row"].astype(str) + ")"
    first_row = df.groupby(key + ["_desc", "_start"])["sheet_row"].transform("first")
    df["repeat_of"] = first_row.where(df["repeat"])

    # --- water-quality rule: people served by a tested source count only when E. coli is absent,
    #     or when E. coli was found and that site has since been chlorinated (EW5).
    parts = [df[c].fillna("").astype(str) for c in ("notes", "gps", "remarks") if c in df]
    df["remark_text"] = (pd.concat(parts, axis=1).agg(" | ".join, axis=1) if parts else pd.Series("", index=df.index)).str.lower()
    df["ecoli"] = df["remark_text"].map(ecoli_result)
    is_test = df["code"].str.startswith("EW6")
    chl = df[df["code"].str.startswith("EW5")]
    df["chlorinated"] = False
    for i in df.index[is_test & (df["ecoli"] == "found")]:
        r = df.loc[i]
        same = chl[(chl["palika"] == r["palika"]) & (chl["ward"] == r["ward"])]
        site = site_words(r["location"])
        if any(site & (site_words(x["location"]) | site_words(x["description"])) for _, x in same.iterrows()):
            df.at[i, "chlorinated"] = True
    # sites the partner confirmed were chlorinated under a differently named chlorination entry (data/chlorination_links.csv)
    _lk = Path(__file__).parent / "data" / "chlorination_links.csv"
    if _lk.exists():
        for _, l in pd.read_csv(_lk, dtype=str).fillna("").iterrows():
            hit = (is_test & (df["ecoli"] == "found") & (df["palika"] == l["palika"])
                   & df["location"].astype(str).str.lower().str.contains(l["test_site"].lower(), regex=False))
            if (chl["location"].astype(str).str.lower().str.contains(l["chlorination_site"].lower(), regex=False)
                    & (chl["palika"] == l["palika"])).any():
                df.loc[hit, "chlorinated"] = True
    df["water_ok"] = ~is_test | (df["ecoli"] == "absent") | df["chlorinated"]

    # --- data quality notes
    br = df[["girls", "boys", "women", "men"]].sum(axis=1)
    notes = []
    for i, r in df.iterrows():
        n = []
        if r["repeat"]:
            n.append(f"Repeated entry – same as row {int(r['repeat_of'])}")
        if r["people"] == 0 and br[i] > 0:
            n.append("Total people reached is blank but the breakdown is filled")
        if r["people"] > 0 and r["girls"] + r["boys"] > 0 and r["women"] + r["men"] == r["people"]:
            n.append("Women + Men already equal the total, so girls/boys are counted twice")
        elif r["people"] > 0 and br[i] > r["people"]:
            n.append("Girls + Boys + Women + Men is more than the total")
        if r["code"].startswith("EW6") and not r["water_ok"]:
            n.append("E. coli found – not counted until this site is chlorinated" if r["ecoli"] == "found"
                     else "E. coli result not written in remarks – not counted until a result is added")
        if r["ward"] == "?":
            n.append("Ward number became a date")
        if r["activity"] == "(activity not selected)":
            n.append("Activity not selected")
        elif r["code"] == "OT1":
            n.append("Other WASH activity – agree an indicator with the WASH IMO; not counted in the indicator table")
        if r["std_indicator"] and r["act_indicator"] and r["act_indicator"].strip().lower() != str(r["std_indicator"]).strip().lower():
            n.append(f"Indicator doesn't match the reference – should be: {r['std_indicator']}")
        if r["std_indicator"] and r["people"] > 0 and r["output"] == 0:
            n.append(f"Output not entered ({r['std_unit']})")
        notes.append("; ".join(n))
    df["issue"] = notes
    return df.drop(columns=["_desc", "_start"])


def fmt(n) -> str:
    return f"{int(round(n)):,}"


# --------------------------------------------------------------------------- styling
st.markdown("""
<style>
  .block-container {padding-top: 1.4rem; max-width: 1250px;}
  .kpi {background:#F3F7FC;border:1px solid #DCE6F2;border-radius:12px;padding:14px 16px;}
  .kpi .l {font-size:.78rem;color:#1B7A8C;font-weight:700;text-transform:uppercase;letter-spacing:.03em;}
  .kpi .v {font-size:2.1rem;font-weight:800;color:#1F3864;line-height:1.15;margin-top:2px;}
  .kpi .s {font-size:.78rem;color:#6b7280;}
  .story {background:#FFFBEA;border-left:5px solid #F2B705;border-radius:8px;padding:12px 16px;font-size:1.02rem;margin:6px 0 4px 0;}
  .pal {border-radius:12px;padding:14px 16px;color:white;min-height:150px;}
  .pal .n {font-size:1.05rem;font-weight:700;}
  .pal .big {font-size:1.9rem;font-weight:800;line-height:1.1;margin-top:4px;}
  .pal .sm {font-size:.82rem;opacity:.95;}
  h3 {margin-top: .6rem;}
</style>""", unsafe_allow_html=True)


def kpi(col, label, value, sub=""):
    col.markdown(f'<div class="kpi"><div class="l">{label}</div><div class="v">{value}</div><div class="s">{sub}</div></div>',
                 unsafe_allow_html=True)


def nice_table(t: pd.DataFrame, bold_last_col=True, bold_first_col=False):
    num_cols = list(t.columns)
    sty = t.style.format(lambda v: "–" if v == 0 else f"{v:,.0f}")
    body = t.index[:-1] if t.index[-1].startswith("TOTAL") else t.index
    shade_cols = num_cols[:-1] if bold_last_col and len(num_cols) > 1 else num_cols
    sty = sty.background_gradient(cmap="Blues", axis=None, subset=pd.IndexSlice[body, shade_cols])
    if bold_last_col:
        sty = sty.set_properties(subset=[num_cols[-1]], **{"font-weight": "bold"})
    if bold_first_col:
        sty = sty.set_properties(subset=[num_cols[0]], **{"font-weight": "bold"})
    return sty


# --------------------------------------------------------------------------- sidebar
st.sidebar.title("💧 Rasuwa WASH")
st.sidebar.caption("UNICEF WASH Nepal · Rasuwa Flood Response")
up = st.sidebar.file_uploader("Upload a newer 5W Excel file (optional)", type=["xlsx"],
                              help="Reads the 5W_Data_Entry sheet. Only used while this page is open.")
default = Path(__file__).parent / "data" / "rasuwa_5w.xlsx"
if up is not None:
    data_bytes, source = up.getvalue(), up.name
elif default.exists():
    data_bytes, source = default.read_bytes(), "Rasuwa 5W Data Entry (built in)"
else:
    st.title("Rasuwa Flood Response – UNICEF WASH Nepal")
    st.info("⬅️ Upload the 5W Data Entry Excel file in the sidebar to see the dashboard.")
    st.stop()

try:
    df_all = load(data_bytes)
except Exception as e:  # noqa: BLE001
    st.error(f"Could not read this file as a 5W sheet ({e}). Please upload the 5W Data Entry workbook.")
    st.stop()

st.sidebar.caption(f"Data: **{source}** · {len(df_all)} entries")
st.sidebar.divider()
statuses = sorted(df_all["status"].unique())
sel_status = st.sidebar.multiselect("Activity status", statuses, default=statuses)
drop_rep = st.sidebar.toggle("Leave out repeated entries", value=True,
                             help="Entries typed in twice (same Palika, ward, activity, description, date and numbers).")

df = df_all[df_all["status"].isin(sel_status)]
if drop_rep:
    df = df[~df["repeat"]]
n_rep = int(df_all["repeat"].sum())

# --------------------------------------------------------------------------- core numbers
mat = df.pivot_table(index="activity", columns="palika", values="people", aggfunc="sum", fill_value=0)
mat = mat.reindex(columns=PALIKAS, fill_value=0)
mat["Total"] = mat.sum(axis=1)
active = mat[mat["Total"] > 0].sort_values("Total", ascending=False)
total_reach = mat["Total"].sum()
hh = df["hh_reached"].sum()
acts_done = len(active)
pal_tot = mat[PALIKAS].sum()

# --------------------------------------------------------------------------- weekly indicators
import datetime as _dt



def indicator_rows(d: pd.DataFrame, code: str) -> pd.DataFrame:
    """Which 5W rows feed each weekly indicator – based on the reference codes."""
    d = d[d["water_ok"]]          # tested sources with E. coli (and not yet chlorinated) are not counted
    c, g = d["code"], d["group"]
    if code == "W2":            # Water area (EW1-EW6, WR1-WR3) – but NOT household supplies:
        # buckets/jerrycans (EW4) and Piyush/filters (EW3) count only under WASH supplies (W5)
        # a tested site that was later chlorinated is counted through the chlorination entry only (same people, 11 Dec 2026)
        return d[(g == "Water") & ~c.str.startswith(("EW3", "EW4")) & ~(c.str.startswith("EW6") & d["chlorinated"])]
    if code == "W3S":           # toilets, latrines, handwashing, bathing (ES1-ES5); environmental cleaning (EN) reported separately
        return d[c.str.startswith("ES")]
    if code == "W3M":           # hygiene promotion (HP1) + hygiene kits / MHM kits (HS1.1, HS1.2)
        return d[c.str.startswith("HP1") | c.isin(["HS1.1", "HS1.2"])]
    if code == "W4":            # children through sanitation & hygiene (schools, CFS, kits, sessions) – not water-scheme populations
        return d[(g != "Water") & (c != "OT1")]
    if code == "W5H":           # Hygiene area (HS, HP) + household water treatment (EW3, Piyush/filters)
        return d[(g == "Hygiene") | c.str.startswith("EW3")]
    if code == "W5S":           # supplies: hygiene supplies (HS1) + household water treatment (EW3); buckets (EW4) not added (4 Dec 2026)
        return d[c.str.startswith(("HS1", "EW3"))]
    return d.iloc[0:0]


def people_for(d: pd.DataFrame, code: str) -> pd.Series:
    """Number counted per row for this indicator."""
    if code == "W3M":
        # MHM = women only (agreed 30 Nov 2026): e.g. 500 hygiene kits with 200 women -> 200 for MHM
        return d["women"].clip(upper=d["people"]).where(d["people"] > 0, 0)   # total reached 0 -> not counted
    if code == "W4":
        return (d["girls"] + d["boys"]).clip(upper=d["people"]).where(d["people"] > 0, 0)
    return d["people"]


def indicator_value(d: pd.DataFrame, code: str) -> float:
    """Same families reported under several activities (kit + bucket + filter on the same day, same place,
    same number of people) are counted ONCE per indicator."""
    r = indicator_rows(d, code).copy()
    if r.empty:
        return 0.0
    r["_v"] = people_for(r, code)
    r["_loc"] = r["location"].str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    ev = r.groupby(["palika", "ward", "_loc", "start_raw", "people"], dropna=False)["_v"].max()
    return float(ev.sum())


SHORT = {
    "Water-quality monitoring": "Water-quality testing (E. coli not found)", "Water treatment": "Chlorination",
    "Water supply system/source": "Water supply repair/works", "Community water storage": "Community tanks",
    "Emergency water provision": "Emergency water", "Emergency sanitation": "Temporary toilets",
    "Sanitation facility": "Sanitation facilities", "Handwashing facility": "Handwashing stations",
    "Bathing facility": "Bathing spaces", "Hygiene supplies - Standard hygiene kit": "Hygiene kits",
    "Hygiene supplies - MHM / dignity kit": "MHM / dignity kits", "Hygiene supplies": "Other hygiene items",
    "Hygiene promotion": "Hygiene sessions", "WASH communication materials": "IEC materials",
    "Household water storage": "Buckets / jerrycans", "Household water treatment": "Piyush / filters",
}


def short_name(a: str) -> str:
    for k in sorted(SHORT, key=len, reverse=True):
        if str(a).startswith(k):
            return SHORT[k]
    return str(a).split(" - ")[0]


def indicator_breakdown(d: pd.DataFrame, code: str) -> list:
    """[(label, people)] of what each activity adds, with each group of same people credited once."""
    r = indicator_rows(d, code).copy()
    if r.empty:
        return []
    r["_v"] = people_for(r, code)
    r["_loc"] = r["location"].str.lower().str.replace(r"[^a-z0-9]", "", regex=True)
    r = r.sort_values("_v", ascending=False)
    r = r[~r.duplicated(["palika", "ward", "_loc", "start_raw", "people"], keep="first")]
    r["_lab"] = r["activity"].map(short_name)
    out = r.groupby("_lab")["_v"].sum()
    return [(k, v) for k, v in out.sort_values(ascending=False).items() if v > 0]


def remarks_html(d: pd.DataFrame, code: str) -> str:
    parts = [f"{lab} <b>{v:,.0f}</b>" for lab, v in indicator_breakdown(d, code)]
    txt = " + ".join(parts) if parts else "Nothing recorded yet"
    if code == "W2":
        held = d[d["code"].str.startswith("EW6") & ~d["water_ok"]]["people"].sum()
        if held:
            txt += f'<br><span class="held">Not counted: {held:,.0f} at sites where E. coli was found (until chlorinated)</span>'
    if code == "W3M":
        txt += '<br><span class="held">Women only</span>'
    return txt


tg_path = Path(__file__).parent / "data" / "targets.csv"
targets = pd.read_csv(tg_path) if tg_path.exists() else pd.DataFrame(columns=["code", "output", "indicator", "target", "how"])



from zoneinfo import ZoneInfo
today = _dt.datetime.now(ZoneInfo("Asia/Kathmandu")).date()
last_fri = today - _dt.timedelta(days=(today.weekday() - 4) % 7)   # reporting weeks run Friday to Friday
default_week = (last_fri - _dt.timedelta(days=7), last_fri)

st.title("Rasuwa Flood Response – UNICEF WASH Nepal")
st.caption("Key activities implemented and progress achieved · calculated from the 5W Data Entry sheet")

import json as _json
_pi_path = Path(__file__).parent / "data" / "project_info.json"
PI = _json.loads(_pi_path.read_text()) if _pi_path.exists() else {}
if PI:
    p_start, p_end = pd.Timestamp(PI["start"]).date(), pd.Timestamp(PI["end"]).date()
    total_days = (p_end - p_start).days + 1
    done_days = min(max((today - p_start).days + 1, 0), total_days)
    time_pct = done_days / total_days * 100
    st.markdown(f"""
<div class="about">
 <div class="about-title">{PI['title']}</div>
 <div class="about-grid">
  <div><span>Implementing partner</span><b>{PI['partner']}</b></div>
  <div><span>Supported by</span><b>{PI['donor']}</b></div>
  <div><span>Project period</span><b>{p_start:%d %b %Y} – {p_end:%d %b %Y}</b></div>
  <div><span>Location</span><b>{PI['district']} · {', '.join(PI['palikas'])}</b></div>
 </div>
 <div class="time">
  <div class="time-l">Time elapsed: <b>{done_days} of {total_days} days ({time_pct:.0f}%)</b> · {max(total_days - done_days, 0)} days left</div>
  <div class="tbar"><div style="width:{time_pct:.0f}%"></div></div>
 </div>
</div>""", unsafe_allow_html=True)
    with st.expander("About this response – objective and approach"):
        st.markdown(f"**Objective:** {PI['objective']}")
        st.markdown("**How we respond:**\n" + "\n".join(f"- {x}" for x in PI["approach"]))
        st.caption(f"Source: {PI['pd_reference']}. Aamachhodingmo is listed as Parbati Kunda in the PD.")
else:
    time_pct = None

# --- last weekly report: copy of the 5W as it was when the last weekly update was sent
LR_PATH = Path(__file__).parent / "data" / "rasuwa_5w_last_report.xlsx"
LR_DATE_PATH = Path(__file__).parent / "data" / "last_report_date.txt"
df_last = None
if LR_PATH.exists() and up is None:
    _l = load(LR_PATH.read_bytes())
    _l = _l[_l["status"].isin(sel_status)]
    df_last = _l[~_l["repeat"]] if drop_rep else _l
last_report_date = pd.Timestamp(LR_DATE_PATH.read_text().strip()).date() if LR_DATE_PATH.exists() else default_week[0]
modes = ["New since last report", "By activity start date"] if df_last is not None else ["By activity start date"]
mode = st.radio("How to count *This week*", modes, horizontal=True,
                help="New since last report = cumulative now minus cumulative in the 5W copy saved at the last weekly report "
                     f"({last_report_date:%d %b}), so activities done earlier but entered this week are included. "
                     "By activity start date = only activities that started inside the chosen dates.")
since_last = mode.startswith("New")
if since_last:
    wk_start, wk_end = last_report_date, today
    in_week = pd.Series(False, index=df.index)
else:
    wk = st.date_input("Reporting week (by activity start date)", value=default_week, format="DD/MM/YYYY")
    wk_start, wk_end = (wk if isinstance(wk, (list, tuple)) and len(wk) == 2 else default_week)
    in_week = df["start"].between(pd.Timestamp(wk_start), pd.Timestamp(wk_end))
week_label = f"This week ({wk_start:%d %b} – {wk_end:%d %b})"


def week_value(code: str, palika=None, fn=None) -> float:
    """This-week figure: new since last report (cumulative now minus then) or by activity start date."""
    fn = fn or indicator_value
    d = df if palika is None else df[df["palika"] == palika]
    if since_last:
        b = df_last if palika is None else df_last[df_last["palika"] == palika]
        return max(fn(d, code) - fn(b, code), 0.0)
    return fn(d[in_week[d.index]], code)

OUT_COLORS = {"W2": ("#E4E0F0", "#1F6E9C"), "W3S": ("#E9E9E9", "#9C6B00"), "W3M": ("#E9E9E9", "#9C6B00"),
              "W4": ("#CFE8F3", "#6B3FA0"), "W5H": ("#D5EEDD", "#2E7D4F"), "W5S": ("#D5EEDD", "#2E7D4F")}
if "source" not in targets:
    targets["source"] = "5W"
manual_t = targets[targets["source"] == "manual"]
targets = targets[targets["source"] != "manual"].reset_index(drop=True)
mark = f'<div class="mark" style="left:{time_pct:.0f}%" title="Time elapsed"></div>' if time_pct is not None else ""
rows, export = [], []
for _, t in targets.iterrows():
    cum = indicator_value(df, t["code"])
    wkv = week_value(t["code"])
    pct = cum / t["target"] * 100 if t["target"] else 0
    bg, fg = OUT_COLORS.get(t["code"], ("#F3F4F6", "#1F3864"))
    bar_c = "#2CA02C" if pct >= 100 else ("#1B7A8C" if pct >= 50 else "#F2B705")
    rows.append(
        f'<tr style="background:{bg}"><td style="color:{fg};font-weight:700">{t["output"]}</td>'
        f'<td style="font-weight:600">{t["indicator"]}</td><td class="r">{int(t["target"]):,}</td>'
        f'<td class="r big">{cum:,.0f}</td><td class="r">{wkv:,.0f}</td>'
        f'<td><div class="bar"><div style="width:{min(pct, 100):.0f}%;background:{bar_c}"></div>{mark}</div>'
        f'<div class="pct">{pct:.0f}%</div></td><td class="rem">{remarks_html(df, t["code"])}</td></tr>')
    export.append({"Output": t["output"], "Indicator": t["indicator"], "Target": int(t["target"]),
                   "Cumulative data": round(cum), week_label: round(wkv), "% of target": round(pct, 1),
                   "Remarks (what is counted)": " + ".join(f"{lab} {v:,.0f}" for lab, v in indicator_breakdown(df, t["code"]))})

st.markdown("""
<style>
 table.ind {width:100%;border-collapse:collapse;font-size:.95rem}
 table.ind th {background:#4B3577;color:#fff;text-align:left;padding:9px 10px;font-weight:700}
 table.ind td {padding:10px;border-bottom:2px solid #fff;vertical-align:middle}
 table.ind td.r, table.ind th.r {text-align:right}
 table.ind td.big {font-size:1.25rem;font-weight:800;color:#1F3864}
 .bar {position:relative;background:#ffffffaa;border-radius:6px;height:12px;width:100%;min-width:90px;overflow:hidden;border:1px solid #c9c9c9}
 .bar div {height:100%}
 .bar .mark {position:absolute;top:-2px;width:2px;height:16px;background:#C00000}
 .about {background:#F3F7FC;border:1px solid #DCE6F2;border-radius:12px;padding:14px 18px;margin:4px 0 14px 0}
 .about-title {font-weight:800;color:#1F3864;font-size:1.05rem;margin-bottom:8px}
 .about-grid {display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:8px 18px}
 .about-grid span {display:block;font-size:.72rem;color:#1B7A8C;font-weight:700;text-transform:uppercase;letter-spacing:.03em}
 .about-grid b {font-size:.92rem;color:#1F2937}
 .time {margin-top:10px} .time-l {font-size:.85rem;color:#374151;margin-bottom:4px}
 .tbar {background:#E5E7EB;border-radius:6px;height:8px;overflow:hidden} .tbar div {height:100%;background:#C00000}
 .pct {font-size:.8rem;font-weight:700;margin-top:2px}
 table.ind td.rem {font-size:.76rem;color:#374151;line-height:1.35;background:#ffffff99}
 table.ind td.rem b {color:#1F3864}
 table.ind .held {color:#B45309;font-size:.72rem}
 .ind-wrap {border-radius:10px;overflow-x:auto;border:1px solid #ddd}
</style>""", unsafe_allow_html=True)
st.markdown(
    '<div class="ind-wrap"><table class="ind"><tr><th>Output</th><th>Indicator</th><th class="r">Target</th>'
    f'<th class="r">Cumulative data</th><th class="r">This week<br><span style="font-weight:400;font-size:.8rem">{wk_start:%d %b} – {wk_end:%d %b}</span></th><th style="min-width:120px">Progress</th><th style="min-width:230px">Remarks – what is counted</th></tr>'
    + "".join(rows) + "</table></div>", unsafe_allow_html=True)

if time_pct is not None:
    st.caption(f"The red line in each bar marks time elapsed ({time_pct:.0f}% of the project period): bars to the right of it are ahead of schedule.")
# ---- Weekly cluster update table (calculated from the 5W; the csv only lists the indicator rows)
_cw_path = Path(__file__).parent / "data" / "cluster_weekly.csv"
_cwi_path = Path(__file__).parent / "data" / "cluster_weekly_info.json"
if _cw_path.exists():
    cw = pd.read_csv(_cw_path, dtype={"verification": str}).fillna({"verification": ""})
    cwi = _json.loads(_cwi_path.read_text()) if _cwi_path.exists() else {}
    as_of = f"{wk_end:%d %b}"

    def _n(v):
        return "–" if pd.isna(v) else f"{float(v):,.0f}"

    CW_ORDER = ["Gosaikunda", "Aamachhodingmo", "Kalika", "Uttargaya"]   # same order as the weekly update sheet
    head1 = "".join(f'<th colspan="2" class="pal-h">{p} RM</th>' for p in CW_ORDER) + '<th colspan="2" class="pal-h tot">Rasuwa total</th>'
    head2 = "".join(f'<th class="r">This week</th><th class="r">Cumulative</th>' for _ in CW_ORDER + ["total"])
    CW_CODE = {"water": "W2", "sanitation": "W3S", "hygiene promotion": "W5H"}

    def cw_value(dp: pd.DataFrame, ind: str) -> float:
        low = ind.lower()
        code = next((v for k, v in CW_CODE.items() if k in low), None)
        if code:
            return indicator_value(dp, code)
        if "capacity" in low:
            tr = dp[dp["code"] == "OT1"]
            return float((tr["people"].where(tr["people"] > 0, tr["girls"] + tr["boys"] + tr["women"] + tr["men"])).sum())
        return 0.0

    def cw_remarks(ind: str) -> list:
        """One remark per Palika (same order as CW_ORDER), plus one for the Rasuwa total."""
        low = ind.lower()
        code = next((v for k, v in CW_CODE.items() if k in low), None)
        cells = []
        for p in CW_ORDER:
            dp = df[df["palika"] == p]
            if code:
                parts = [f"{lab} <b>{v:,.0f}</b>" for lab, v in indicator_breakdown(dp, code)]
                tot = indicator_value(dp, code)
            elif "capacity" in low:
                tr = dp[dp["code"] == "OT1"]
                n = (tr["people"].where(tr["people"] > 0, tr["girls"] + tr["boys"] + tr["women"] + tr["men"])).sum()
                parts = [f"Training / orientation <b>{n:,.0f}</b>"] if n else []
                tot = n
            else:
                parts, tot = [], 0
            txt = f"<b>{p} = {tot:,.0f}</b><br>" + (" + ".join(parts) if parts else "Nothing in the 5W yet")
            if code == "W2":
                held = dp[~dp["water_ok"]]["people"].sum()
                if held:
                    txt += f'<br><span class="hold">E. coli found: {held:,.0f} people not counted until chlorinated</span>'
            cells.append(txt)
        return cells

    body = ""
    for ind in cw["indicator"].drop_duplicates():
        cells, tot_w, tot_c = "", 0.0, 0.0
        for p in CW_ORDER:
            dp = df[df["palika"] == p]
            tw, cu = week_value(ind, p, cw_value), cw_value(dp, ind)
            tot_w += tw
            tot_c += cu
            cells += f'<td class="r">{_n(tw)}</td><td class="r big">{_n(cu)}<div class="ver">5W</div></td>'
        cells += f'<td class="r tot">{_n(tot_w)}</td><td class="r big tot">{_n(tot_c)}</td>'
        body += f'<tr><td class="ind-n" rowspan="2">{ind}</td>{cells}</tr>'
        rem = cw_remarks(ind)
        totals = " + ".join(f"{p} {cw_value(df[df['palika'] == p], ind):,.0f}" for p in CW_ORDER)
        body += ("<tr>" + "".join(f'<td class="cw-rem" colspan="2">{r}</td>' for r in rem)
                 + f'<td class="cw-rem tot" colspan="2"><b>Rasuwa = {tot_c:,.0f}</b><br>{totals}</td></tr>')
    st.markdown(f"#### {cwi.get('title', 'Weekly WASH Result Update')}")
    st.markdown("""<style>
 table.cw {width:100%;border-collapse:collapse;font-size:.86rem}
 table.cw th {background:#4B3577;color:#fff;padding:6px 7px;font-size:.78rem;font-weight:700;border:1px solid #6b5a92;text-align:left}
 table.cw th.r {text-align:right} table.cw th.pal-h {text-align:center;background:#3B2A66}
 table.cw td {padding:8px;border:1px solid #E5E0EE;background:#F7E8EA;vertical-align:middle}
 table.cw td.r {text-align:right;font-size:1.05rem;color:#4B5563} table.cw td.big {font-size:1.7rem;font-weight:800;color:#1F3864;line-height:1.1}
 table.cw td.ind-n {font-weight:700;font-size:.95rem;background:#F3EAF0;min-width:170px}
 table.cw .ver {font-size:.62rem;font-weight:400;color:#4B5563;text-align:right;margin-top:3px;line-height:1.25}
 table.cw .tot {background:#EDE7F6}
 table.cw td.cw-rem {font-size:.66rem;color:#6B7280;line-height:1.35;background:#FFFFFF;padding:4px 7px 6px 7px}
 table.cw .rem-l {font-weight:700;color:#4B3577}
 table.cw td.cw-rem {vertical-align:top}
 table.cw .hold {color:#B91C1C}
 table.cw td.cw-rem b {color:#4B5563;font-weight:600}
 .cw-wrap {overflow-x:auto;border-radius:10px;border:1px solid #ddd}
</style>""", unsafe_allow_html=True)
    st.markdown(f'<div class="cw-wrap"><table class="cw"><tr><th rowspan="2">Indicator</th>{head1}</tr><tr>{head2}</tr>{body}</table></div>',
                unsafe_allow_html=True)
    st.caption(f"Means of verification: 5W Data Entry sheet. All numbers are calculated from the 5W with the same counting rules as the table above, "
               f"so the Rasuwa totals match it. This week = {wk_start:%d %b} – {wk_end:%d %b}"
               f"{' (new or updated since the last weekly report)' if since_last else ' (by activity start date)'}; cumulative = all 5W entries. "
               "The row under each indicator shows, Palika by Palika, which activities make up that number.")
    st.write("")

if len(manual_t):
    st.markdown("**Other PD indicators** (reported by the partner – not in the 5W sheet)")
    mt = manual_t.copy()
    mt["Achieved"] = mt["achieved_manual"].apply(lambda v: f"{float(v):,.0f}" if str(v).strip() not in ("", "nan") else "Not reported yet")
    mt = mt.rename(columns={"output": "Output", "indicator": "Indicator", "target": "Target"})[["Output", "Indicator", "Target", "Achieved"]]
    st.dataframe(mt, use_container_width=True, hide_index=True)

exp_df = pd.DataFrame(export)
c1, c2 = st.columns([2, 3])
xbuf = io.BytesIO()
with pd.ExcelWriter(xbuf, engine="openpyxl") as xw:
    exp_df.to_excel(xw, index=False, sheet_name="Progress")
c1.download_button("⬇️ Download for weekly report (Excel)", xbuf.getvalue(),
                   f"Rasuwa_WASH_progress_{wk_end:%d%b%Y}.xlsx")
with st.expander("How each indicator is calculated"):
    st.markdown("\n".join(f"- **{t['output']} – {t['indicator']}**: {t['how']}" for _, t in targets.iterrows()))
    st.markdown("- **Water-quality testing (EW6)**: people served by a tested source are counted only when the remarks say "
                "E. coli was **not** found (e.g. *all parameters within NDWQS standard*). If E. coli was found "
                "(e.g. *…standard except e coli*), they are **not counted until that site is chlorinated** (an EW5 chlorination "
                "entry for the same Palika, ward and site). Entries with no result written are not counted either.")
    st.markdown("- When the same families are reported under several activities (for example hygiene kit, bucket and Piyush "
                "given on the same day, at the same place, to the same number of people), they are **counted once** per indicator.\n"
                "- *This week* uses the activity start date. Repeated entries are left out. Targets are in `data/targets.csv`.")
    undated = int(df["start"].isna().sum())
    if undated:
        st.caption(f"{undated} entries have no readable start date: they count in Cumulative but cannot be placed in a week.")

with st.expander("Indicators by Palika (cumulative)"):
    pp = pd.DataFrame({p: [indicator_value(df[df["palika"] == p], c) for c in targets["code"]] for p in PALIKAS},
                      index=[f'{o} – {i}' for o, i in zip(targets["output"], targets["indicator"])])
    pp["Target"] = targets["target"].values
    st.dataframe(pp.style.format("{:,.0f}"), use_container_width=True)

st.divider()
# --- Palika cards
st.markdown("### Progress by Palika")
cols = st.columns(4)
for c, p in zip(cols, PALIKAS):
    a = mat[p]
    d = df[df["palika"] == p]
    top = a.idxmax() if a.sum() else "–"
    top_short = top if len(top) < 42 else top[:40] + "…"
    c.markdown(
        f'<div class="pal" style="background:{PAL_COLORS[p]}"><div class="n">{p}</div>'
        f'<div class="big">{fmt(a.sum())}</div><div class="sm">people reached</div>'
        f'<div class="sm" style="margin-top:8px">✅ {int((a > 0).sum())} activities · 🏠 {fmt(d["hh_reached"].sum())} households<br>'
        f'⭐ {top_short}</div></div>', unsafe_allow_html=True)

st.write("")
tabs = st.tabs(["📊 People reached by activity", "📐 Activity indicators", "📋 PD workplan", "🏘️ One Palika in detail", "⚠️ Data check"])

# --------------------------------------------------------------------------- tab 1: the main view
with tabs[0]:
    show_empty = st.toggle("Show all dropdown activities (including those with nobody reached yet)", value=False)
    base = mat if show_empty else active
    if show_empty:
        order = [a for a in ACTIVITIES if a in base.index] + [a for a in base.index if a not in ACTIVITIES]
        base = base.reindex(order)

    long = active[PALIKAS].reset_index().melt(id_vars="activity", var_name="Palika", value_name="People")
    long = long[long["People"] > 0]
    fig = px.bar(long, y="activity", x="People", color="Palika", orientation="h", color_discrete_map=PAL_COLORS,
                 category_orders={"activity": active.index.tolist(), "Palika": PALIKAS},
                 hover_data={"People": ":,"})
    tot_lbl = active["Total"]
    fig.add_trace(go.Scatter(x=tot_lbl.values, y=tot_lbl.index, mode="text", text=[f"  {v:,.0f}" for v in tot_lbl.values],
                             textposition="middle right", showlegend=False, hoverinfo="skip"))
    fig.update_layout(height=max(380, 34 * len(active) + 110), yaxis_title=None, xaxis_title="People reached",
                      legend=dict(orientation="h", y=1.02, x=0, title=None), margin=dict(l=10, r=40, t=40, b=10), bargap=0.3)
    fig.update_xaxes(range=[0, tot_lbl.max() * 1.15 if len(tot_lbl) else 1])
    st.plotly_chart(fig, use_container_width=True)

    tbl = base[PALIKAS + ["Total"]].copy()
    tbl.index = [f"{code_of(a)}  {a}" for a in tbl.index]
    tbl.index.name = "Activity"
    tbl.loc["TOTAL"] = tbl.sum()
    st.dataframe(nice_table(tbl), use_container_width=True, height=min(36 * (len(tbl) + 1) + 4, 760))
    st.download_button("⬇️ Download this table (CSV)", tbl.to_csv().encode(), "rasuwa_people_reached_by_activity.csv")
    st.caption("Note: one distribution is often reported as several activities (for example hygiene kit + bucket for the same families), "
               "so the TOTAL row can count the same person more than once. Each activity's own number is accurate.")

# --------------------------------------------------------------------------- tab 2: activity indicators (reference)
with tabs[1]:
    st.markdown("Each activity's **standard indicator and unit** from the *Nepal WASH Activity & Indicator Reference "
                "(25 Sep 2026)*, with the output achieved in each Palika.")
    out = df[df["code"] != "–"].pivot_table(index="activity", columns="palika", values="output", aggfunc="sum", fill_value=0)
    out = out.reindex(columns=PALIKAS, fill_value=0)
    out["Total achieved"] = out.sum(axis=1)
    ppl = df.groupby("activity")["people"].sum()
    n_rows = df.groupby("activity").size()
    n_blank = df[(df["output"] == 0) & (df["people"] > 0)].groupby("activity").size()
    acts_here = [a for a in ACTIVITIES if a in n_rows.index]
    show_all_ind = st.toggle("Show all 57 reference activities", value=False, key="all_ind")
    lst = ACTIVITIES if show_all_ind else acts_here
    recs = []
    for a in lst:
        r = REF_BY_ACT.get(a, {})
        o = out.loc[a] if a in out.index else pd.Series(0, index=PALIKAS + ["Total achieved"])
        recs.append({"Code": r.get("code", ""), "Activity": a,
                     "Standard indicator": r.get("indicator", ""), "Unit": r.get("unit", ""),
                     "Total achieved": o["Total achieved"], **{p: o[p] for p in PALIKAS},
                     "People reached": ppl.get(a, 0), "Entries missing output": int(n_blank.get(a, 0))})
    ind = pd.DataFrame(recs)
    numc = PALIKAS + ["Total achieved", "People reached", "Entries missing output"]
    st.dataframe(
        ind.style.format({c: (lambda v: "–" if v == 0 else f"{v:,.0f}") for c in numc})
        .background_gradient(cmap="Blues", axis=None, subset=PALIKAS)
        .set_properties(subset=["Total achieved"], **{"font-weight": "bold"})
        .map(lambda v: "color:#C00000;font-weight:700" if isinstance(v, (int, float)) and v > 0 else "", subset=["Entries missing output"]),
        use_container_width=True, hide_index=True, height=min(36 * (len(ind) + 1) + 4, 760),
        column_config={"Activity": st.column_config.TextColumn(width="medium"),
                       "Standard indicator": st.column_config.TextColumn(width="large")})
    st.download_button("⬇️ Download (CSV)", ind.to_csv(index=False).encode(), "rasuwa_activity_indicators.csv", key="dl_ind")
    st.caption("Achieved = Households reached when the unit is Households; otherwise ACTIVITY REACHED, or NUMBER OF RELIEF ITEMS "
               "DISTRIBUTED when that is blank. Red numbers = entries with people reached but no output filled in the 5W sheet.")
    area = df[df["code"] != "OT1"].groupby(["group", "palika"])["people"].sum().reset_index()
    fig = px.bar(area, x="group", y="people", color="palika", barmode="group", color_discrete_map=PAL_COLORS,
                 category_orders={"group": ["Water", "Sanitation", "Hygiene"], "palika": PALIKAS},
                 labels={"group": "WASH Area", "people": "People reached (sum of activities)", "palika": "Palika"},
                 title="People reached by WASH Area and Palika")
    fig.update_layout(height=380, margin=dict(t=60, b=10))
    st.plotly_chart(fig, use_container_width=True)

# --------------------------------------------------------------------------- tab: PD workplan
with tabs[2]:
    wp_path = Path(__file__).parent / "data" / "pd_activities.csv"
    if wp_path.exists():
        wp = pd.read_csv(wp_path, dtype=str).fillna("")
        st.markdown("Activities planned in the Programme Document for the Rasuwa flood response, with how many 5W entries "
                    "have been recorded so far for the related activity codes.")

        def n_entries(codes: str) -> str:
            cs = [c.strip() for c in codes.split(",") if c.strip()]
            if not cs:
                return "Reported by partner"
            n = int(df["code"].apply(lambda x: any(str(x).startswith(c) for c in cs)).sum())
            return f"{n} entries" if n else "Not started in 5W"

        wp["5W progress"] = wp["related_codes"].apply(n_entries)
        wp["Planned"] = wp["planned"].astype(float).map(lambda v: f"{v:,.0f}") + " " + wp["unit"]
        for out in wp["output"].unique():
            st.markdown(f"**{out}**")
            st.dataframe(wp[wp["output"] == out][["activity", "Planned", "related_codes", "5W progress"]]
                         .rename(columns={"activity": "Activity", "related_codes": "Related activity codes"}),
                         use_container_width=True, hide_index=True,
                         column_config={"Activity": st.column_config.TextColumn(width="large")})
        st.caption("Source: Programme Document NPL/PCA2023402/PD2025645 (amendment 3) and its detailed workplan budget. "
                   "Planned quantities are from the PD; 5W progress counts entries, not quantities.")

# --------------------------------------------------------------------------- tab 3: one Palika
with tabs[3]:
    p = st.radio("Palika", PALIKAS, horizontal=True, label_visibility="collapsed")
    d = df[df["palika"] == p]
    a = mat[p][mat[p] > 0].sort_values(ascending=False)
    c1, c2, c3 = st.columns(3)
    kpi(c1, "People reached", fmt(a.sum()), "through all activities")
    kpi(c2, "Activities delivered", f"{len(a)}")
    kpi(c3, "Households reached", fmt(d["hh_reached"].sum()))
    st.write("")
    if len(a):
        fig = px.bar(x=a.values, y=a.index, orientation="h", text=[f"{v:,.0f}" for v in a.values],
                     color_discrete_sequence=[PAL_COLORS[p]], labels={"x": "People reached", "y": ""})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_layout(height=max(300, 36 * len(a) + 90), margin=dict(l=10, r=50, t=20, b=10),
                          title=f"People reached by activity – {p}")
        fig.update_yaxes(autorange="reversed")
        st.plotly_chart(fig, use_container_width=True)
        g = d.groupby("activity")[["people", "hh_reached", "girls", "boys", "women", "men", "pwd"]].sum()
        g = g.loc[a.index]
        g.columns = ["People reached", "Households", "Girls (<18)", "Boys (<18)", "Women (18+)", "Men (18+)", "People with disabilities"]
        g.index.name = "Activity"
        g.loc["TOTAL"] = g.sum()
        st.dataframe(nice_table(g[["People reached", "Households", "Girls (<18)", "Boys (<18)", "Women (18+)", "Men (18+)", "People with disabilities"]],
                                bold_last_col=False, bold_first_col=True),
                     use_container_width=True, height=min(36 * (len(g) + 1) + 4, 600))
        n_double = int(d["issue"].str.contains("counted twice").sum())
        if n_double:
            st.caption(f"⚠️ In {n_double} entries here, Women + Men already equal the total, so girls/boys are counted twice "
                       "in the breakdown columns. The People reached column is not affected.")
    else:
        st.info(f"No people reached recorded for {p} with the current filters.")

# --------------------------------------------------------------------------- tab 4: data check
with tabs[4]:
    st.write(f"**{n_rep} repeated entries** found in the sheet" +
             (" – they are left out of all numbers above." if drop_rep else " – currently **included** (see sidebar)."))
    iss = df_all[df_all["issue"] != ""].sort_values(["repeat", "sheet_row"], ascending=[False, True])
    iss = iss[["sheet_row", "palika", "ward", "activity", "people", "issue"]]
    iss.columns = ["Excel row", "Palika", "Ward", "Activity", "People reached", "What to fix in the 5W sheet"]
    st.dataframe(iss, use_container_width=True, hide_index=True, height=min(36 * (len(iss) + 1) + 4, 600))

st.caption("UNICEF WASH Nepal · Rasuwa Flood Response · built from the 5W Data Entry sheet")
