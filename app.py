
import io
import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(
    page_title="T-Risk Analytics Platform",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 T-Risk Analytics Platform")
st.caption("CAT Risk Analytics | Version 0.3 | Property & Marine")

st.warning(
    "Learning prototype: Scenario losses use user-defined loss rates. "
    "This platform does not contain calibrated hazard footprints, "
    "event catalogues or validated vulnerability functions. "
    "Outputs are not suitable for underwriting."
)

# ==================================================
# 1. SIDEBAR
# ==================================================

with st.sidebar:
    st.header("Scenario assumptions")

    peril = st.selectbox(
        "Scenario peril",
        [
            "Earthquake",
            "Flood",
            "Windstorm",
            "Cyclone",
            "Marine accumulation",
            "Other"
        ]
    )

    rate_pct = st.slider(
        "Ground-up loss rate (%)",
        0.0, 100.0, 5.0, 0.5
    )

    st.divider()
    st.header("Financial treatment")

    default_deductible = st.number_input(
        "Default deductible",
        min_value=0.0,
        value=0.0,
        step=1000.0
    )

    default_limit = st.number_input(
        "Default limit (0 = no cap)",
        min_value=0.0,
        value=0.0,
        step=10000.0
    )

# ==================================================
# 2. SAMPLE DATA
# ==================================================

sample = pd.DataFrame([
    {
        "account_id": "PROP-001",
        "lob": "Property",
        "latitude": 28.6139,
        "longitude": 77.2090,
        "tiv": 2500000,
        "occupancy": "Office",
        "construction": "Concrete",
        "deductible": 25000,
        "limit": 2000000
    },
    {
        "account_id": "PROP-002",
        "lob": "Property",
        "latitude": 19.0760,
        "longitude": 72.8777,
        "tiv": 5000000,
        "occupancy": "Warehouse",
        "construction": "Steel",
        "deductible": 50000,
        "limit": 4000000
    },
    {
        "account_id": "PROP-003",
        "lob": "Property",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "tiv": 3500000,
        "occupancy": "Retail",
        "construction": "Masonry",
        "deductible": 25000,
        "limit": 3000000
    },
    {
        "account_id": "MAR-001",
        "lob": "Marine",
        "latitude": 18.9388,
        "longitude": 72.8354,
        "insured_value": 1200000,
        "cargo_type": "Electronics",
        "deductible": 10000,
        "limit": 1000000
    },
    {
        "account_id": "MAR-002",
        "lob": "Marine",
        "latitude": 13.0827,
        "longitude": 80.2707,
        "insured_value": 800000,
        "cargo_type": "Machinery",
        "deductible": 5000,
        "limit": 750000
    }
])

# ==================================================
# 3. EXPOSURE UPLOAD
# ==================================================

st.subheader("1. Upload Exposure Portfolio")

uploaded = st.file_uploader(
    "Upload CSV or Excel exposure file",
    type=["csv", "xlsx"]
)

if uploaded is None:
    st.info("Using illustrative sample exposure data.")
    df = sample.copy()

else:
    try:
        if uploaded.name.lower().endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)

    except Exception as e:
        st.error(f"File reading error: {e}")
        st.stop()

df.columns = [
    str(c).strip().lower().replace(" ", "_")
    for c in df.columns
]

if "tiv" not in df.columns and "insured_value" not in df.columns:
    st.error("Required field: tiv or insured_value.")
    st.stop()

if "account_id" not in df.columns:
    df["account_id"] = [
        f"ROW-{i+1:04d}" for i in range(len(df))
    ]

if "lob" not in df.columns:
    df["lob"] = "Unspecified"

# Optional columns

optional_columns = [
    "tiv",
    "insured_value",
    "occupancy",
    "construction",
    "cargo_type",
    "latitude",
    "longitude",
    "deductible",
    "limit"
]

for col in optional_columns:
    if col not in df.columns:
        df[col] = pd.NA

# ==================================================
# 4. DATA STANDARDISATION
# ==================================================

df["tiv"] = pd.to_numeric(
    df["tiv"], errors="coerce"
)

df["insured_value"] = pd.to_numeric(
    df["insured_value"], errors="coerce"
)

df["exposure_value"] = df["tiv"].fillna(
    df["insured_value"]
)

df["lob"] = (
    df["lob"]
    .fillna("Unspecified")
    .astype(str)
)

for col, default in [
    ("deductible", default_deductible),
    ("limit", default_limit)
]:
    df[col] = pd.to_numeric(
        df[col], errors="coerce"
    ).fillna(default)

for col in ["latitude", "longitude"]:
    df[col] = pd.to_numeric(
        df[col], errors="coerce"
    )

# ==================================================
# 5. DATA VALIDATION
# ==================================================

df["validation_status"] = "OK"

invalid_exposure = (
    df["exposure_value"].isna()
    | (df["exposure_value"] < 0)
)

df.loc[
    invalid_exposure,
    "validation_status"
] = "Check exposure value"

invalid_geo = (
    df["latitude"].notna()
    & ~df["latitude"].between(-90, 90)
) | (
    df["longitude"].notna()
    & ~df["longitude"].between(-180, 180)
)

df.loc[
    invalid_geo,
    "validation_status"
] = "Check coordinates"

# A coordinate pair must be complete.

incomplete_geo = (
    df["latitude"].isna()
    != df["longitude"].isna()
)

df.loc[
    incomplete_geo
    & (df["validation_status"] == "OK"),
    "validation_status"
] = "Incomplete coordinates"

# ==================================================
# 6. EXPOSURE PORTFOLIO
# ==================================================

st.subheader("2. Exposure Portfolio")

valid = df[
    df["exposure_value"].notna()
    & (df["exposure_value"] >= 0)
].copy()

property_mask = valid["lob"].str.lower().str.contains(
    "property", na=False
)

marine_mask = valid["lob"].str.lower().str.contains(
    "marine", na=False
)

property_tiv = valid.loc[
    property_mask, "exposure_value"
].sum()

marine_value = valid.loc[
    marine_mask, "exposure_value"
].sum()

total_exposure = valid["exposure_value"].sum()

average_exposure = (
    total_exposure / len(valid) if len(valid) else 0
)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Portfolio Exposure", f"{total_exposure:,.0f}")
c2.metric("Property TIV", f"{property_tiv:,.0f}")
c3.metric("Marine Exposure", f"{marine_value:,.0f}")
c4.metric("Insured Records", f"{len(valid):,}")

c5, c6, c7 = st.columns(3)

c5.metric("Average Exposure", f"{average_exposure:,.0f}")
c6.metric("Property Records", f"{property_mask.sum():,}")
c7.metric("Marine Records", f"{marine_mask.sum():,}")

st.caption(
    "Amounts use the currency supplied in the uploaded file. "
    "No currency conversion is performed."
)

with st.expander("View uploaded exposure records"):
    st.dataframe(
        df,
        use_container_width=True,
        hide_index=True
    )

# ==================================================
# 7. LINE OF BUSINESS ANALYSIS
# ==================================================

st.subheader("3. Line of Business Analysis")

lob_summary = (
    valid.groupby("lob", dropna=False)["exposure_value"]
    .agg(["sum", "count", "mean"])
    .reset_index()
)

lob_summary.columns = [
    "Line of Business",
    "Total Exposure",
    "Records",
    "Average Exposure"
]

left, right = st.columns(2)

with left:
    fig_lob = px.bar(
        lob_summary,
        x="Line of Business",
        y="Total Exposure",
        title="Exposure by Line of Business",
        text_auto=".2s"
    )
    st.plotly_chart(fig_lob, use_container_width=True)

with right:
    fig_pie = px.pie(
        lob_summary,
        names="Line of Business",
        values="Total Exposure",
        title="Portfolio Exposure Distribution"
    )
    st.plotly_chart(fig_pie, use_container_width=True)

st.dataframe(
    lob_summary,
    use_container_width=True,
    hide_index=True
)

# ==================================================
# 8. OCCUPANCY ANALYSIS
# ==================================================

st.subheader("4. Occupancy Analysis")

occupancy_data = valid.copy()

occupancy_data["occupancy"] = (
    occupancy_data["occupancy"]
    .fillna("Not specified")
)

occ_summary = (
    occupancy_data.groupby("occupancy")["exposure_value"]
    .sum()
    .reset_index()
    .sort_values("exposure_value", ascending=False)
)

fig_occ = px.bar(
    occ_summary,
    x="occupancy",
    y="exposure_value",
    title="Exposure by Occupancy",
    text_auto=".2s"
)

st.plotly_chart(fig_occ, use_container_width=True)

# ==================================================
# 9. CONSTRUCTION ANALYSIS
# ==================================================

st.subheader("5. Construction Analysis")

construction_data = valid.copy()

construction_data["construction"] = (
    construction_data["construction"]
    .fillna("Not specified")
)

construction_summary = (
    construction_data.groupby("construction")["exposure_value"]
    .sum()
    .reset_index()
    .sort_values("exposure_value", ascending=False)
)

fig_construction = px.bar(
    construction_summary,
    x="construction",
    y="exposure_value",
    title="Exposure by Construction Type",
    text_auto=".2s"
)

st.plotly_chart(fig_construction, use_container_width=True)

# ==================================================
# 10. TOP 10 ACCOUNTS
# ==================================================

st.subheader("6. Top 10 Accounts by Exposure")

top_accounts = (
    valid.groupby("account_id")["exposure_value"]
    .sum()
    .reset_index()
    .sort_values("exposure_value", ascending=False)
    .head(10)
)

fig_top = px.bar(
    top_accounts,
    x="account_id",
    y="exposure_value",
    title="Top 10 Accounts",
    text_auto=".2s"
)

st.plotly_chart(fig_top, use_container_width=True)

st.dataframe(
    top_accounts,
    use_container_width=True,
    hide_index=True
)

# ==================================================
# 11. GEOGRAPHIC EXPOSURE ANALYSIS
# ==================================================

st.subheader("7. Geographic Exposure Analysis")

geo = valid.dropna(
    subset=["latitude", "longitude"]
).copy()

geo = geo[
    geo["latitude"].between(-90, 90)
    & geo["longitude"].between(-180, 180)
].copy()

if len(geo) > 0:

    fig_map = px.scatter_geo(
        geo,
        lat="latitude",
        lon="longitude",
        color="lob",
        size="exposure_value",
        hover_name="account_id",
        hover_data={
            "exposure_value": ":,.0f",
            "latitude": False,
            "longitude": False
        },
        projection="natural earth",
        title="Geographic Exposure Distribution"
    )

    fig_map.update_layout(
        height=480,
        margin=dict(l=0, r=0, t=45, b=0)
    )

    st.plotly_chart(
        fig_map,
        use_container_width=True
    )

else:
    st.info(
        "Valid latitude and longitude are required for mapping."
    )

# ==================================================
# 12. DISTANCE-BASED ACCUMULATION ENGINE
# ==================================================

st.subheader("8. Geographic Accumulation Engine")

st.caption(
    "Version 0.3 | Haversine distance-based exposure screening"
)

if len(geo) > 0:

    radius_km = st.selectbox(
        "Select accumulation radius",
        [5, 10, 25, 50],
        index=1,
        format_func=lambda x: f"{x} km"
    )

    st.info(
        "Each geocoded account acts as a reference point. "
        "The engine calculates the exposure of all accounts "
        "within the selected distance."
    )

    if len(geo) > 2000:

        st.warning(
            "This prototype supports up to 2,000 geocoded "
            "records for distance analysis. Reduce your dataset."
        )

    else:

        earth_radius_km = 6371.0

        latitudes = np.radians(
            geo["latitude"].to_numpy(dtype=float)
        )

        longitudes = np.radians(
            geo["longitude"].to_numpy(dtype=float)
        )

        exposure_values = geo[
            "exposure_value"
        ].to_numpy(dtype=float)

        cluster_results = []

        for i in range(len(geo)):

            lat1 = latitudes[i]
            lon1 = longitudes[i]

            dlat = latitudes - lat1
            dlon = longitudes - lon1

            a = (
                np.sin(dlat / 2) ** 2
                + np.cos(lat1)
                * np.cos(latitudes)
                * np.sin(dlon / 2) ** 2
            )

            a = np.clip(a, 0, 1)

            distance = (
                2 * earth_radius_km
                * np.arcsin(np.sqrt(a))
            )

            nearby = distance <= radius_km

            cluster_results.append({
                "Reference Account": str(
                    geo.iloc[i]["account_id"]
                ),
                "Latitude": float(
                    geo.iloc[i]["latitude"]
                ),
                "Longitude": float(
                    geo.iloc[i]["longitude"]
                ),
                "Radius (km)": radius_km,
                "Accounts Within Radius": int(
                    nearby.sum()
                ),
                "Accumulated Exposure": float(
                    exposure_values[nearby].sum()
                )
            })

        accumulation = pd.DataFrame(cluster_results)

        accumulation = accumulation.sort_values(
            "Accumulated Exposure",
            ascending=False
        ).reset_index(drop=True)

        highest_cluster = accumulation.iloc[0]

        m1, m2, m3 = st.columns(3)

        m1.metric(
            "Highest Cluster Exposure",
            f"{highest_cluster['Accumulated Exposure']:,.0f}"
        )

        m2.metric(
            "Accounts Within Cluster",
            int(highest_cluster["Accounts Within Radius"])
        )

        m3.metric(
            "Selected Radius",
            f"{radius_km} km"
        )

        st.markdown("#### Highest Exposure Clusters")

        st.dataframe(
            accumulation.head(10),
            use_container_width=True,
            hide_index=True
        )

        fig_cluster = px.bar(
            accumulation.head(10),
            x="Reference Account",
            y="Accumulated Exposure",
            title="Top 10 Geographic Accumulation Clusters",
            text_auto=".2s"
        )

        st.plotly_chart(
            fig_cluster,
            use_container_width=True
        )

        accumulation_csv = accumulation.to_csv(
            index=False
        ).encode("utf-8")

        st.download_button(
            "Download Geographic Accumulation Report",
            accumulation_csv,
            "geographic_accumulation_report.csv",
            "text/csv"
        )

        st.caption(
            "Method: Haversine great-circle distance. "
            "Clusters can overlap because every account acts "
            "as a reference point. Do not sum cluster totals. "
            "This is an exposure concentration screening metric, "
            "not a hazard footprint or correlated-loss model."
        )

else:

    st.info(
        "Upload valid latitude and longitude to run accumulation analysis."
    )

# ==================================================
# 13. DATA QUALITY
# ==================================================

st.subheader("9. Exposure Data Quality")

issues = df[
    df["validation_status"] != "OK"
]

q1, q2 = st.columns(2)

q1.metric(
    "Records Requiring Review",
    len(issues)
)

q2.metric(
    "Records Passing Basic Checks",
    len(df) - len(issues)
)

if len(issues):

    st.warning("Review the following records.")

    st.dataframe(
        issues,
        use_container_width=True,
        hide_index=True
    )

else:

    st.success("All records passed the basic checks.")

# ==================================================
# 14. SCENARIO LOSS CALCULATION
# ==================================================

st.subheader("10. Illustrative Scenario Loss Calculation")

valid["ground_up_loss"] = (
    valid["exposure_value"] * rate_pct / 100
)

valid["loss_after_deductible"] = (
    valid["ground_up_loss"] - valid["deductible"]
).clip(lower=0)

valid["gross_loss"] = valid.apply(
    lambda r: min(
        r["loss_after_deductible"],
        r["limit"]
    ) if r["limit"] > 0
    else r["loss_after_deductible"],
    axis=1
)

valid["scenario"] = peril

a, b, c = st.columns(3)

a.metric(
    "Ground-up Loss",
    f"{valid['ground_up_loss'].sum():,.0f}"
)

b.metric(
    "Gross Loss After Terms",
    f"{valid['gross_loss'].sum():,.0f}"
)

c.metric(
    "Assumed Loss Rate",
    f"{rate_pct:.1f}%"
)

st.dataframe(
    valid[
        [
            "account_id",
            "lob",
            "exposure_value",
            "ground_up_loss",
            "deductible",
            "limit",
            "gross_loss"
        ]
    ],
    use_container_width=True,
    hide_index=True
)

# ==================================================
# 15. DOWNLOAD REPORTS
# ==================================================

st.subheader("11. Download Reports")

summary_csv = lob_summary.to_csv(
    index=False
).encode("utf-8")

scenario_csv = valid.to_csv(
    index=False
).encode("utf-8")

d1, d2 = st.columns(2)

with d1:

    st.download_button(
        "Download Portfolio Summary",
        summary_csv,
        "portfolio_summary.csv",
        "text/csv"
    )

with d2:

    st.download_button(
        "Download Scenario Results",
        scenario_csv,
        "cat_scenario_results.csv",
        "text/csv"
    )

# ==================================================
# 16. DEVELOPMENT ROADMAP
# ==================================================

st.subheader("12. Upcoming Development")

st.markdown("""
- City and regional exposure accumulation
- Property construction and occupancy risk segmentation
- Marine cargo accumulation analysis
- Hazard data integration
- Vulnerability functions
- AAL, OEP and AEP analytics
- Reinsurance and financial modelling
- Portfolio catastrophe risk reporting
""")

st.caption(
    "T-Risk Analytics | Independent learning and development prototype"
)
