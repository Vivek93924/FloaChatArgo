import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from sqlalchemy import create_engine

# ==============================
# Database Connection
# ==============================
DB_HOST = "localhost"
DB_NAME = "argo_data3"  # updated DB name
DB_USER = "postgres"
DB_PASS = "Vivek%4007"  # updated password
DB_PORT = "5432"

@st.cache_resource
def get_engine():
    conn_str = f"postgresql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(conn_str)

engine = get_engine()

# ==============================
# Load Profiles + Metadata
# ==============================
@st.cache_data
def load_profiles(start_date=None, end_date=None):
    query = """
        SELECT m.metadata_id AS profile_id,
               m.platform_number AS float_id,
               m.cycle_number,
               m.date_creation AS juld,
               m.latitude,
               m.longitude,
               m.data_mode,
               m.project_name,
               m.pi_name
        FROM argo_metadata m
        WHERE m.date_creation IS NOT NULL
    """
    if start_date and end_date:
        query += f" AND m.date_creation BETWEEN '{start_date}' AND '{end_date}'"

    return pd.read_sql(query, engine)

@st.cache_data
def load_measurements(profile_id, params):
    cols = ["pres"] + params
    cols_str = ", ".join(cols)
    query = f"""
        SELECT {cols_str}
        FROM argo_measurements
        WHERE metadata_id = {profile_id}
        ORDER BY pres
    """
    return pd.read_sql(query, engine)

# ==============================
# Streamlit UI
# ==============================
st.set_page_config(page_title="FloatChat Visualization", layout="wide")
st.title("🌊 FloatChat — ARGO Data Visualization")

# Sidebar filters
st.sidebar.header("Filters")
param = st.sidebar.selectbox("Parameter", ["temp", "psal"])
date_range = st.sidebar.date_input("Date Range", [])

# Load filtered profiles
if len(date_range) == 2:
    profiles = load_profiles(date_range[0], date_range[1])
else:
    profiles = load_profiles()

if profiles.empty:
    st.warning("No profiles found for the selected filters.")
    st.stop()
# ==============================
# Map View
# ==============================
st.subheader("Profile Locations")
fig_map = px.scatter_mapbox(
    profiles,
    lat="latitude",
    lon="longitude",
    hover_name="profile_id",
    hover_data=["juld", "project_name", "float_id"],
    zoom=2,
    height=500
)

# Customize markers: red color, bigger size
fig_map.update_traces(
    marker=dict(
        size=12,        # bigger marker
        color="red",    # red color
        opacity=0.8
    )
)

fig_map.update_layout(mapbox_style="open-street-map")
fig_map.update_layout(margin={"r":0,"t":0,"l":0,"b":0})  # optional: remove extra margin
st.plotly_chart(fig_map, use_container_width=True)


# ------------------ Single Profile ------------------
st.subheader("Profile Data")
param_labels = {"temp": "Temperature (°C)", "psal": "Salinity (PSU)"}

pid = st.selectbox("Pick a profile ID", profiles.profile_id.unique())

if pid:
    dfp = load_measurements(pid, [param])
    if not dfp.empty:
        st.write(f"Graph shows **{param_labels[param]} vs Depth** for profile **{pid}**. Hover over points to see exact values.")

        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=dfp[param],
            y=dfp["pres"],
            mode="lines+markers",
            name=f"Profile {pid}",
            marker=dict(color="blue", size=6),
            line=dict(width=2),
            hovertemplate="Depth: %{y} m<br>"+param_labels[param]+": %{x}<extra></extra>"
        ))

        fig.update_yaxes(autorange="reversed", title_text="Depth (m)")
        fig.update_xaxes(title_text=param_labels[param])
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info("No measurements available for this profile.")

# ------------------ Compare Multiple Profiles ------------------
st.subheader("Compare Profiles")
sel = st.multiselect("Select profiles to compare", profiles.profile_id.unique(), max_selections=4)

if sel:
    st.write(f"Comparison of **{param_labels[param]} vs Depth** for selected profiles. Hover for exact values.")
    fig = go.Figure()
    colors = ["blue", "red", "green", "orange"]

    for i, p in enumerate(sel):
        d = load_measurements(p, [param])
        if not d.empty:
            fig.add_trace(go.Scatter(
                x=d[param],
                y=d["pres"],
                mode="lines+markers",
                name=f"Profile {p}",
                marker=dict(color=colors[i % len(colors)], size=5),
                line=dict(width=2),
                hovertemplate="Depth: %{y} m<br>"+param_labels[param]+": %{x}<extra></extra>"
            ))

    fig.update_yaxes(autorange="reversed", title_text="Depth (m)")
    fig.update_xaxes(title_text=param_labels[param])
    st.plotly_chart(fig, use_container_width=True)


# ==============================
# Data Table + Download
# ==============================
st.subheader("Profiles Table")
st.dataframe(profiles.head(50))

@st.cache_data
def convert_df(df):
    return df.to_csv(index=False).encode("utf-8")

csv = convert_df(profiles)
st.download_button("Download Profiles CSV", csv, "profiles.csv", "text/csv")
