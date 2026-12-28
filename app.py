
import json
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from shapely.geometry import shape, Point
from shapely.validation import make_valid

st.set_page_config(
    page_title="T-Risk Analytics Platform",
    page_icon="🌍",
    layout="wide"
)

st.title("🌍 T-Risk Analytics Platform")
st.caption("CAT Risk Analytics | Version 0.4")

st.warning(
    "Research prototype only. Not a calibrated catastrophe "
    "model or suitable for underwriting."
)

# SIDEBAR

with st.sidebar:
    st.header("Scenario assumptions")

    peril = st.selectbox(
        "Scenario peril",
        ["Earthquake", "Flood", "Windstorm",
         "Cyclone", "Marine accumulation", "Other"]
    )

    rate_pct = st.slider(
        "Ground-up loss rate (%)",
        0.0, 100.0, 5.0, 0.5
    )

    default_deductible = st.number_input(
        "Default deductible",
        min_value=0.0,
        value=0.0
    )

    default_limit = st.number_input(
        "Default limit (0 = no cap)",
        min_value=0.0,
        value=0.0
    )

# SAMPLE DATA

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

# EXPOSURE UPLOAD

st.subheader("1. Exposure Portfolio Upload")

uploaded = st.file_uploader(
    "Upload CSV or Excel",
    type=["csv", "xlsx"],
    key="exposure_upload"
)

if uploaded is None:
    df = sample.copy()
    st.info("Using sample exposure data.")
else:
    try:
        if uploaded.name.lower().endswith(".csv"):
            df = pd.read_csv(uploaded)
        else:
            df = pd.read_excel(uploaded)
    except Exception as e:
        st.error(f"File error: {e}")
        st.stop()

if df.empty:
    st.error("The file contains no records.")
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

optional_columns = [
    "tiv", "insured_value", "occupancy", "construction",
    "cargo_type", "latitude", "longitude",
    "deductible", "limit"
]

for col in optional_columns:
    if col not in df.columns:
        df[col] = pd.NA

# STANDARDISATION

df["tiv"] = pd.to_numeric(df["tiv"], errors="coerce")
df["insured_value"] = pd.to_numeric(
    df["insured_value"], errors="coerce"
)

df["exposure_value"] = df["tiv"].fillna(
    df["insured_value"]
)

df["lob"] = df["lob"].fillna("Unspecified").astype(str)

for col, default in [
    ("deductible", default_deductible),
    ("limit", default_limit)
]:
    df[col] = pd.to_numeric(
        df[col], errors="coerce"
    ).fillna(default)

for col in ["latitude", "longitude"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# VALIDATION

df["validation_status"] = "OK"

invalid_exposure = (
    df["exposure_value"].isna()
    | (df["exposure_value"] < 0)
)

df.loc[invalid_exposure, "validation_status"] = (
    "Check exposure value"
)

invalid_geo = (
    df["latitude"].notna()
    & ~df["latitude"].between(-90, 90)
) | (
    df["longitude"].notna()
    & ~df["longitude"].between(-180, 180)
)

df.loc[invalid_geo, "validation_status"] = (
    "Check coordinates"
)

incomplete_geo = (
    df["latitude"].isna() != df["longitude"].isna()
)

df.loc[
    incomplete_geo & (df["validation_status"] == "OK"),
    "validation_status"
] = "Incomplete coordinates"

invalid_terms = (
    (df["deductible"] < 0) | (df["limit"] < 0)
)

df.loc[
    invalid_terms & (df["validation_status"] == "OK"),
    "validation_status"
] = "Check financial terms"

# PORTFOLIO OVERVIEW

st.subheader("2. Portfolio Overview")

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

property_tiv = valid.loc[property_mask, "exposure_value"].sum()
marine_exposure = valid.loc[marine_mask, "exposure_value"].sum()
total_exposure = valid["exposure_value"].sum()

average_exposure = (
    total_exposure / len(valid) if len(valid) else 0
)

c1, c2, c3, c4 = st.columns(4)

c1.metric("Total Exposure", f"{total_exposure:,.0f}")
c2.metric("Property TIV", f"{property_tiv:,.0f}")
c3.metric("Marine Exposure", f"{marine_exposure:,.0f}")
c4.metric("Insured Records", len(valid))

c5, c6, c7 = st.columns(3)

c5.metric("Average Exposure", f"{average_exposure:,.0f}")
c6.metric("Property Records", int(property_mask.sum()))
c7.metric("Marine Records", int(marine_mask.sum()))

with st.expander("View exposure records"):
    st.dataframe(df, use_container_width=True)

# LINE OF BUSINESS

st.subheader("3. Line of Business Analysis")

lob_summary = (
    valid.groupby("lob")["exposure_value"]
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
    fig = px.bar(
        lob_summary,
        x="Line of Business",
        y="Total Exposure",
        title="Exposure by Line of Business"
    )
    st.plotly_chart(fig, use_container_width=True)

with right:
    fig = px.pie(
        lob_summary,
        names="Line of Business",
        values="Total Exposure",
        title="Portfolio Distribution"
    )
    st.plotly_chart(fig, use_container_width=True)

# OCCUPANCY

st.subheader("4. Occupancy Analysis")

valid["occupancy"] = valid["occupancy"].fillna("Not specified")

occ_summary = (
    valid.groupby("occupancy")["exposure_value"]
    .sum()
    .reset_index()
)

fig = px.bar(
    occ_summary,
    x="occupancy",
    y="exposure_value",
    title="Exposure by Occupancy"
)
st.plotly_chart(fig, use_container_width=True)

# CONSTRUCTION

st.subheader("5. Construction Analysis")

valid["construction"] = valid["construction"].fillna(
    "Not specified"
)

construction_summary = (
    valid.groupby("construction")["exposure_value"]
    .sum()
    .reset_index()
)

fig = px.bar(
    construction_summary,
    x="construction",
    y="exposure_value",
    title="Exposure by Construction"
)
st.plotly_chart(fig, use_container_width=True)

# TOP ACCOUNTS

st.subheader("6. Top 10 Accounts")

top_accounts = (
    valid.groupby("account_id")["exposure_value"]
    .sum()
    .reset_index()
    .sort_values("exposure_value", ascending=False)
    .head(10)
)

fig = px.bar(
    top_accounts,
    x="account_id",
    y="exposure_value",
    title="Top 10 Accounts by Exposure"
)
st.plotly_chart(fig, use_container_width=True)

st.dataframe(top_accounts, use_container_width=True)

# GEOGRAPHIC MAP

st.subheader("7. Geographic Exposure Analysis")

geo = valid.dropna(
    subset=["latitude", "longitude"]
).copy()

geo = geo[
    geo["latitude"].between(-90, 90)
    & geo["longitude"].between(-180, 180)
]

if len(geo) > 0:
    fig = px.scatter_geo(
        geo,
        lat="latitude",
        lon="longitude",
        color="lob",
        size="exposure_value",
        hover_name="account_id",
        hover_data=["exposure_value"],
        projection="natural earth",
        title="Geographic Exposure Distribution"
    )
    st.plotly_chart(fig, use_container_width=True)
else:
    st.info("Valid coordinates are required for mapping.")

# ==========================================================
# 8. GEOGRAPHIC ACCUMULATION ENGINE
# ==========================================================

st.subheader("8. Geographic Accumulation Engine")

if len(geo) > 0:

    radius_km = st.selectbox(
        "Accumulation radius",
        [5, 10, 25, 50],
        index=1
    )

    if len(geo) > 2000:
        st.warning("Limited to 2,000 geocoded records.")
    else:

        earth_radius_km = 6371.0

        latitudes = np.radians(
            geo["latitude"].to_numpy(dtype=float)
        )

        longitudes = np.radians(
            geo["longitude"].to_numpy(dtype=float)
        )

        exposures = geo["exposure_value"].to_numpy(dtype=float)

        cluster_results = []

        for i in range(len(geo)):

            dlat = latitudes - latitudes[i]
            dlon = longitudes - longitudes[i]

            a = (
                np.sin(dlat / 2) ** 2
                + np.cos(latitudes[i])
                * np.cos(latitudes)
                * np.sin(dlon / 2) ** 2
            )

            a = np.clip(a, 0, 1)

            distances = (
                2 * earth_radius_km
                * np.arcsin(np.sqrt(a))
            )

            nearby = distances <= radius_km

            cluster_results.append({
                "Reference Account": str(
                    geo.iloc[i]["account_id"]
                ),
                "Latitude": float(geo.iloc[i]["latitude"]),
                "Longitude": float(geo.iloc[i]["longitude"]),
                "Accounts Within Radius": int(nearby.sum()),
                "Accumulated Exposure": float(
                    exposures[nearby].sum()
                )
            })

        accumulation = pd.DataFrame(cluster_results)

        accumulation = accumulation.sort_values(
            "Accumulated Exposure",
            ascending=False
        ).reset_index(drop=True)

        highest = accumulation.iloc[0]

        c1, c2, c3 = st.columns(3)

        c1.metric(
            "Highest Cluster Exposure",
            f"{highest['Accumulated Exposure']:,.0f}"
        )

        c2.metric(
            "Accounts in Cluster",
            int(highest["Accounts Within Radius"])
        )

        c3.metric("Radius", f"{radius_km} km")

        st.dataframe(
            accumulation.head(10),
            use_container_width=True
        )

        fig = px.bar(
            accumulation.head(10),
            x="Reference Account",
            y="Accumulated Exposure",
            title="Top Geographic Accumulation Clusters"
        )

        st.plotly_chart(fig, use_container_width=True)

        st.download_button(
            "Download Accumulation Report",
            accumulation.to_csv(index=False).encode("utf-8"),
            "geographic_accumulation.csv",
            "text/csv"
        )

        st.caption(
            "Clusters overlap because each account acts as a "
            "reference point. Do not sum cluster totals."
        )

else:
    st.info("Upload valid coordinates to run accumulation analysis.")


# ==========================================================
# 9. FLOOD HAZARD ZONE ANALYSIS
# ==========================================================

st.subheader("9. Flood Hazard Zone Analysis")

st.write(
    "Upload a GeoJSON file containing flood hazard polygons."
)

st.info(
    "GeoJSON must use WGS84 / EPSG:4326 coordinates "
    "(longitude, latitude)."
)

hazard_file = st.file_uploader(
    "Upload Flood Hazard GeoJSON",
    type=["geojson", "json"],
    key="flood_geojson"
)

if hazard_file is not None:

    try:

        hazard_data = json.loads(
            hazard_file.getvalue().decode("utf-8")
        )

        if hazard_data.get("type") == "FeatureCollection":
            features = hazard_data.get("features", [])

        elif hazard_data.get("type") == "Feature":
            features = [hazard_data]

        else:
            features = [{
                "geometry": hazard_data,
                "properties": {}
            }]

        hazard_zones = []

        for feature in features:

            geometry_data = feature.get("geometry")

            if not geometry_data:
                continue

            polygon = shape(geometry_data)

            if polygon.is_empty:
                continue

            if not polygon.is_valid:
                polygon = make_valid(polygon)

            if polygon.geom_type not in [
                "Polygon",
                "MultiPolygon"
            ]:
                continue

            if polygon.is_empty:
                continue

            properties = feature.get("properties") or {}

            category = (
                properties.get("hazard_class")
                or properties.get("risk_level")
                or properties.get("flood_zone")
                or properties.get("zone")
                or properties.get("category")
                or properties.get("return_period")
                or "Unclassified"
            )

            hazard_zones.append({
                "geometry": polygon,
                "category": str(category)
            })

        if not hazard_zones:

            st.error("No valid flood hazard polygons found.")

        elif len(geo) == 0:

            st.warning(
                "No valid geocoded exposure records available."
            )

        else:

            flood_results = []

            for _, account in geo.iterrows():

                point = Point(
                    float(account["longitude"]),
                    float(account["latitude"])
                )

                matched_categories = []

                for zone in hazard_zones:

                    if zone["geometry"].covers(point):
                        matched_categories.append(zone["category"])

                matched_categories = list(
                    dict.fromkeys(matched_categories)
                )

                if matched_categories:

                    flood_status = "Inside mapped flood zone"

                    flood_category = ", ".join(
                        matched_categories
                    )

                else:

                    flood_status = "No mapped zone match"

                    flood_category = "Outside uploaded polygons"

                flood_results.append({

                    "Account ID": account["account_id"],

                    "LOB": account["lob"],

                    "Exposure": account["exposure_value"],

                    "Latitude": account["latitude"],

                    "Longitude": account["longitude"],

                    "Flood Status": flood_status,

                    "Flood Category": flood_category

                })

            flood_df = pd.DataFrame(flood_results)

            exposed = flood_df[
                flood_df["Flood Status"]
                == "Inside mapped flood zone"
            ].copy()

            flood_exposure = exposed["Exposure"].sum()

            total_geocoded = len(flood_df)

            affected_accounts = len(exposed)

            affected_percentage = (
                affected_accounts / total_geocoded * 100
                if total_geocoded else 0
            )

            st.markdown("### Flood Exposure Summary")

            f1, f2, f3, f4 = st.columns(4)

            f1.metric(
                "Exposure Inside Zones",
                f"{flood_exposure:,.0f}"
            )

            f2.metric(
                "Affected Accounts",
                affected_accounts
            )

            f3.metric(
                "Geocoded Accounts",
                total_geocoded
            )

            f4.metric(
                "Affected Account Share",
                f"{affected_percentage:.1f}%"
            )

            st.caption(
                "Exposure is counted once per account, even if "
                "its location intersects multiple uploaded zones."
            )

            # EXPOSURE BY FLOOD CATEGORY

            st.markdown("### Exposure by Flood Category")

            if len(exposed) > 0:

                category_rows = []

                for _, row in exposed.iterrows():

                    categories = row["Flood Category"].split(", ")

                    for category in categories:

                        category_rows.append({
                            "Flood Category": category,
                            "Exposure": row["Exposure"],
                            "Account ID": row["Account ID"]
                        })

                category_data = pd.DataFrame(category_rows)

                category_summary = (
                    category_data.groupby("Flood Category")
                    .agg(
                        Exposure=("Exposure", "sum"),
                        Accounts=("Account ID", "nunique")
                    )
                    .reset_index()
                )

                fig = px.bar(
                    category_summary,
                    x="Flood Category",
                    y="Exposure",
                    color="Flood Category",
                    title="Exposure by Flood Classification"
                )

                st.plotly_chart(fig, use_container_width=True)

                st.dataframe(
                    category_summary,
                    use_container_width=True
                )

                st.caption(
                    "Accounts intersecting multiple categories "
                    "appear in each category. Category totals "
                    "may overlap."
                )

            else:

                st.info(
                    "No accounts intersected the uploaded flood "
                    "polygons. This does not mean the locations "
                    "are flood-free."
                )

            # ACCOUNT LEVEL RESULTS

            st.markdown("### Account-Level Flood Assessment")

            st.dataframe(
                flood_df,
                use_container_width=True
            )

            # FLOOD MAP

            st.markdown("### Flood Hazard and Exposure Map")

            fig_flood_map = go.Figure()

            for zone_index, zone in enumerate(hazard_zones):

                geom = zone["geometry"]

                polygons = (
                    list(geom.geoms)
                    if geom.geom_type == "MultiPolygon"
                    else [geom]
                )

                for polygon in polygons:

                    x, y = polygon.exterior.xy

                    fig_flood_map.add_trace(
                        go.Scattergeo(
                            lon=list(x),
                            lat=list(y),
                            mode="lines",
                            name=f"Hazard: {zone['category']}",
                            hoverinfo="text",
                            text=zone["category"]
                        )
                    )

            for status in flood_df["Flood Status"].unique():

                subset = flood_df[
                    flood_df["Flood Status"] == status
                ]

                fig_flood_map.add_trace(
                    go.Scattergeo(
                        lon=subset["Longitude"],
                        lat=subset["Latitude"],
                        text=subset["Account ID"],
                        mode="markers",
                        name=status,
                        marker=dict(size=10),
                        customdata=np.column_stack([
                            subset["LOB"],
                            subset["Exposure"],
                            subset["Flood Category"]
                        ]),
                        hovertemplate=(
                            "<b>%{text}</b><br>"
                            "LOB: %{customdata[0]}<br>"
                            "Exposure: %{customdata[1]:,.0f}<br>"
                            "Flood: %{customdata[2]}"
                            "<extra></extra>"
                        )
                    )
                )

            fig_flood_map.update_layout(
                title="Uploaded Flood Zones and Insured Locations",
                height=550,
                geo=dict(
                    showland=True,
                    showcountries=True,
                    showcoastlines=True,
                    projection_type="natural earth"
                )
            )

            st.plotly_chart(
                fig_flood_map,
                use_container_width=True
            )

            # DOWNLOAD REPORT

            st.download_button(
                "Download Flood Exposure Report",
                flood_df.to_csv(index=False).encode("utf-8"),
                "flood_exposure_report.csv",
                "text/csv"
            )

            st.success(
                f"Flood analysis completed. "
                f"{affected_accounts} accounts intersected "
                f"the uploaded polygons."
            )

    except Exception as e:

        st.error(f"Flood GeoJSON processing error: {e}")

else:

    st.info(
        "Upload a flood hazard GeoJSON file to activate "
        "the flood assessment."
    )

# ==========================================================
# 10. DATA QUALITY
# ==========================================================

st.subheader("10. Exposure Data Quality")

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

if len(issues) > 0:

    st.warning("Review records with validation issues.")

    st.dataframe(
        issues,
        use_container_width=True
    )

else:

    st.success("All records passed the basic checks.")

# ==========================================================
# 11. SCENARIO LOSS CALCULATION
# ==========================================================

st.subheader("11. Illustrative Scenario Loss Calculation")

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
    use_container_width=True
)

# ==========================================================
# 12. DOWNLOAD REPORTS
# ==========================================================

st.subheader("12. Download Reports")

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

# ==========================================================
# 13. FUTURE DEVELOPMENT
# ==========================================================

st.subheader("13. Future Development")

st.markdown("""
- Flood depth and return-period integration
- Earthquake hazard analysis
- Cyclone and windstorm hazard analysis
- Property vulnerability functions
- Marine accumulation modelling
- Event-based loss calculations
- Average Annual Loss (AAL)
- Occurrence Exceedance Probability (OEP)
- Aggregate Exceedance Probability (AEP)
- Reinsurance financial modelling
""")

st.caption(
    "T-Risk Analytics | Independent CAT Risk Analytics Prototype"
)
