import io
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="CAT Risk Analytics Platform", page_icon="🌍", layout="wide")

st.title("🌍 CAT Risk Analytics Platform")
st.caption("Independent CAT modelling prototype • Version 0.1 • Property & Marine")

st.warning(
    "Prototype boundary: this version manages exposure data and applies transparent, user-entered "
    "scenario loss assumptions. It does not contain calibrated hazard footprints, event catalogues, "
    "vulnerability curves or validated catastrophe model results. Do not use its outputs for underwriting."
)

with st.sidebar:
    st.header("Scenario assumptions")
    st.write("Enter an illustrative damage / loss rate. These are user assumptions, not modelled hazard intensities.")
    peril = st.selectbox("Scenario peril", ["Earthquake", "Flood", "Windstorm", "Cyclone", "Marine accumulation", "Other"])
    rate_pct = st.slider("Ground-up loss rate (%)", 0.0, 100.0, 5.0, 0.5)
    st.divider()
    st.header("Financial treatment")
    st.caption("Per-record deductible and limit can be supplied in the uploaded file. Otherwise defaults apply.")
    default_deductible = st.number_input("Default deductible", min_value=0.0, value=0.0, step=1000.0)
    default_limit = st.number_input("Default limit (0 = no additional cap)", min_value=0.0, value=0.0, step=10000.0)

st.subheader("1. Upload exposure data")
st.markdown(
    "Upload a CSV or Excel file. The minimum required field is **TIV** (property) or **insured_value** "
    "(marine). Coordinates are optional but needed for the map."
)
uploaded = st.file_uploader("Choose exposure file", type=["csv", "xlsx"])

sample = pd.DataFrame([
    {"account_id":"PROP-001","lob":"Property","latitude":28.6139,"longitude":77.2090,"tiv":2500000,"occupancy":"Office","construction":"Concrete","deductible":25000,"limit":2000000},
    {"account_id":"PROP-002","lob":"Property","latitude":19.0760,"longitude":72.8777,"tiv":5000000,"occupancy":"Warehouse","construction":"Steel","deductible":50000,"limit":4000000},
    {"account_id":"MAR-001","lob":"Marine","latitude":18.9388,"longitude":72.8354,"insured_value":1200000,"cargo_type":"Electronics","deductible":10000,"limit":1000000},
    {"account_id":"MAR-002","lob":"Marine","latitude":13.0827,"longitude":80.2707,"insured_value":800000,"cargo_type":"Machinery","deductible":5000,"limit":750000},
])
if uploaded is None:
    st.info("No file uploaded. A small illustrative sample is loaded so you can explore the workflow.")
    df = sample.copy()
else:
    try:
        df = pd.read_csv(uploaded) if uploaded.name.lower().endswith(".csv") else pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"Could not read the file: {e}")
        st.stop()

df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
if "tiv" not in df.columns and "insured_value" not in df.columns:
    st.error("The file needs a 'tiv' or 'insured_value' column.")
    st.stop()

if "account_id" not in df.columns:
    df["account_id"] = [f"ROW-{i+1:04d}" for i in range(len(df))]
if "lob" not in df.columns:
    df["lob"] = "Unspecified"

df["exposure_value"] = pd.to_numeric(df["tiv"], errors="coerce") if "tiv" in df.columns else pd.NA
if "insured_value" in df.columns:
    marine_vals = pd.to_numeric(df["insured_value"], errors="coerce")
    if "tiv" in df.columns:
        df["exposure_value"] = df["exposure_value"].fillna(marine_vals)
    else:
        df["exposure_value"] = marine_vals

for col, default in [("deductible", default_deductible), ("limit", default_limit)]:
    if col not in df.columns:
        df[col] = default
    df[col] = pd.to_numeric(df[col], errors="coerce").fillna(default)

df["exposure_value"] = pd.to_numeric(df["exposure_value"], errors="coerce")
df["validation_status"] = "OK"
df.loc[df["exposure_value"].isna() | (df["exposure_value"] < 0), "validation_status"] = "Check exposure value"
if {"latitude", "longitude"}.issubset(df.columns):
    df["latitude"] = pd.to_numeric(df["latitude"], errors="coerce")
    df["longitude"] = pd.to_numeric(df["longitude"], errors="coerce")
    bad_geo = df["latitude"].isna() | df["longitude"].isna() | ~df["latitude"].between(-90,90) | ~df["longitude"].between(-180,180)
    df.loc[bad_geo, "validation_status"] = "Check coordinates / exposure"
else:
    df["latitude"], df["longitude"] = pd.NA, pd.NA

st.subheader("2. Exposure portfolio")
c1, c2, c3, c4 = st.columns(4)
c1.metric("Records", f"{len(df):,}")
c2.metric("Total exposure", f"{df['exposure_value'].sum(skipna=True):,.0f}")
c3.metric("Property records", f"{(df['lob'].astype(str).str.lower() == 'property').sum():,}")
c4.metric("Marine records", f"{(df['lob'].astype(str).str.lower() == 'marine').sum():,}")
st.dataframe(df, use_container_width=True, hide_index=True)

issues = df[df["validation_status"] != "OK"]
if len(issues):
    st.error(f"{len(issues)} record(s) need data review.")
else:
    st.success("Basic exposure checks passed. This is not a full data-quality certification.")

st.subheader("3. Illustrative scenario loss calculation")
valid = df[df["exposure_value"].notna() & (df["exposure_value"] >= 0)].copy()
valid["ground_up_loss"] = valid["exposure_value"] * rate_pct / 100.0
valid["loss_after_deductible"] = (valid["ground_up_loss"] - valid["deductible"]).clip(lower=0)
valid["gross_loss"] = valid.apply(
    lambda r: min(r["loss_after_deductible"], r["limit"]) if r["limit"] > 0 else r["loss_after_deductible"],
    axis=1
)
valid["scenario"] = peril

a, b, c = st.columns(3)
a.metric("Ground-up loss", f"{valid['ground_up_loss'].sum():,.0f}")
b.metric("Gross loss after terms", f"{valid['gross_loss'].sum():,.0f}")
c.metric("Loss rate", f"{rate_pct:.1f}%")

st.dataframe(
    valid[["account_id","lob","exposure_value","ground_up_loss","deductible","limit","gross_loss"]],
    use_container_width=True, hide_index=True
)
csv = valid.to_csv(index=False).encode("utf-8")
st.download_button("Download scenario results (CSV)", csv, "cat_scenario_results.csv", "text/csv")

st.subheader("4. Geographic exposure view")
geo = valid.dropna(subset=["latitude","longitude"])
if len(geo):
    fig = px.scatter_geo(
        geo, lat="latitude", lon="longitude", color="lob",
        size="exposure_value", hover_name="account_id",
        hover_data={"exposure_value":":,.0f","latitude":False,"longitude":False},
        projection="natural earth", title="Exposure locations (bubble size = exposure value)"
    )
    fig.update_layout(height=480, margin=dict(l=0,r=0,t=45,b=0))
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Add valid latitude and longitude columns to display the exposure map.")

st.subheader("5. Next development modules")
st.markdown("""
- **Data model:** standardise property locations, marine risks, policy terms and currencies.
- **Geocoding & GIS:** address cleansing, coordinate quality, accumulation views and hazard overlays.
- **Hazard engine:** licensed or open, documented hazard datasets and event footprints.
- **Vulnerability engine:** defensible damage functions by occupancy, construction, cargo and vessel characteristics.
- **Financial engine:** policy terms, occurrence / aggregate limits, reinsurance and currency handling.
- **Validation:** benchmark tests, model documentation, uncertainty treatment and audit trail.
""")
st.caption("All monetary values are shown in the currency supplied by the user. Currency conversion is not performed.")
