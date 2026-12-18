"""Interactive world map of the earthquakes in the existing database."""

import ast
import math
import sqlite3
from contextlib import closing

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from app_model.db import connect_database
from app_model.records import get_all_records
from app_model.session import require_login

# Defining magnitude ranges and their map colours.
BANDS = ["Below 3.0", "3.0-3.9", "4.0-4.9", "5.0-5.9", "6.0-6.9", "7.0+"]
COLORS = dict(zip(BANDS, ["#22c55e", "#eab308", "#f97316", "#ef4444", "#991b1b", "#9333ea"]))


def parse_coordinates(value):
    """ coordinates are [longitude, latitude, depth in km]."""
    try:
        # Convert stored coordinate text into a list without executing it
        values = ast.literal_eval(value) if isinstance(value, str) else value
        lon, lat = float(values[0]), float(values[1])
        if not (math.isfinite(lon) and math.isfinite(lat)):   # Checks and rejects coordinates outside valid geographic bounds
            raise ValueError("Non-finite coordinates")
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise ValueError("Coordinates out of range")
    except (ValueError, TypeError, SyntaxError, IndexError, KeyError, OverflowError):
        return float("nan"), float("nan"), float("nan")
    try:
        # Read depth separately so missing depth does not hide a valid epicentre.
        depth = float(values[2])
        if not math.isfinite(depth):
            depth = float("nan")
    except (ValueError, TypeError, IndexError, KeyError, OverflowError):
        depth = float("nan")
    return lon, lat, depth


def prepare_data(records):
    df = records.copy()
    df["magnitude"] = pd.to_numeric(df["magnitude"], errors="coerce") # Convert magnitudes to numbers and discard invalid values
    df = df[df["magnitude"].map(math.isfinite).astype(bool)].copy()
    df["location"] = df["location"].fillna("Unknown location").astype(str)
    coords = df["coordinates"].map(parse_coordinates)
    df[["longitude", "latitude", "depth_km"]] = pd.DataFrame(                 # Split coordinates into longitude, latitude and depth
        coords.tolist(), index=df.index,
        columns=["longitude", "latitude", "depth_km"],
    )
    df = df.dropna(subset=["latitude", "longitude"]).copy()
    df["magnitude_band"] = pd.cut(
        df["magnitude"],
        bins=[-float("inf"), 3, 4, 5, 6, 7, float("inf")],
        labels=BANDS, right=False,
    )
   
    df["display_radius_km"] = df["magnitude"].map(display_radius_km)
    return df


def display_radius_km(magnitude):
    """Custom visual scale; never interpret it as actual shaking extent."""
    
    exponent = max(-3.0, min(5.0, magnitude - 3.0))
    return round(max(5.0, min(500.0, 10.0 * 2.5 ** exponent)), 1)


def geographical_ring(latitude, longitude, radius_km, steps=72):
    """Points at a constant great-circle distance from the epicentre."""
    angular_distance = radius_km / 6371.0088
    lat1, lon1 = math.radians(latitude), math.radians(longitude)
    latitudes, longitudes = [], []
    for i in range(steps + 1):
        bearing = 2 * math.pi * i / steps
        lat2 = math.asin(max(-1.0, min(1.0,
            math.sin(lat1) * math.cos(angular_distance)
            + math.cos(lat1) * math.sin(angular_distance) * math.cos(bearing))))
        lon2 = lon1 + math.atan2(
            math.sin(bearing) * math.sin(angular_distance) * math.cos(lat1),
            math.cos(angular_distance) - math.sin(lat1) * math.sin(lat2))
        latitudes.append(math.degrees(lat2))
        longitudes.append((math.degrees(lon2) + 180) % 360 - 180)
    return latitudes, longitudes


def make_map(df, show_zones=True, minimum_zone_magnitude=4.0):
    # Create the epicentre markers and hover details
    points = px.scatter_geo(
        df.sort_values("magnitude"),
        lat="latitude", lon="longitude",
        color="magnitude_band", color_discrete_map=COLORS,
        category_orders={"magnitude_band": BANDS},
        hover_name="location",
        hover_data={
            "magnitude": ":.2f", "depth_km": ":.2f",
            "latitude": ":.3f", "longitude": ":.3f",
            "magnitude_band": False, "display_radius_km": ":.1f",
        },
        labels={"magnitude_band": "Magnitude range", "magnitude": "Magnitude",
                "depth_km": "Depth (km)", "latitude": "Latitude", "longitude": "Longitude",
                "display_radius_km": "Illustrative radius (km)"},
        projection="natural earth",
    )
    points.update_traces(marker=dict(size=5, opacity=0.9,
                                    line=dict(width=0.5, color="#ffffff")))
    fig = go.Figure(layout=points.layout)
    if show_zones:
        zones = df[df["magnitude"] >= minimum_zone_magnitude]
        # One outline trace per magnitude band keeps the map responsive.
        # None separates unrelated rings; geographic projection clips at the dateline.
        for band in BANDS:
            latitudes, longitudes = [], []
            for row in zones[zones["magnitude_band"] == band].itertuples():
                lat, lon = geographical_ring(row.latitude, row.longitude,
                                             row.display_radius_km)
                latitudes.extend(lat + [None])
                longitudes.extend(lon + [None])
            if latitudes:
                fig.add_trace(go.Scattergeo(
                    lat=latitudes, lon=longitudes, mode="lines",
                    line=dict(color=COLORS[band], width=1.3), opacity=0.55,
                    name=band, legendgroup=band, showlegend=False,
                    hoverinfo="skip", connectgaps=False,
                ))
    # Draw the small points above the outlines.
    for trace in points.data:
        fig.add_trace(trace)
    fig.update_geos(
        showland=True, landcolor="#e2e8f0", showocean=True, oceancolor="#dbeafe",
        showcountries=True, countrycolor="#94a3b8", showcoastlines=True,
        coastlinecolor="#94a3b8", showframe=False, bgcolor="rgba(0,0,0,0)",
        projection_scale=1,
    )
    fig.update_layout(
        height=700, margin=dict(l=0, r=0, t=10, b=10),
        legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="left", x=0,
                    groupclick="togglegroup"),
        dragmode="pan", uirevision="earthquake-radius-map",
    )
    return fig


def main():
    st.set_page_config(page_title="Earthquake Map", page_icon="assets/quake.png", layout="wide")
    require_login()
    st.title("🌍 Earthquake World Map")
    st.caption("Explore the earthquake locations stored in your database. This is not a live feed.")

    try:
        with closing(connect_database()) as conn:
            records = get_all_records(conn)
    except (sqlite3.Error, pd.errors.DatabaseError):
        st.error("Could not read earthquake records. Run python load_data.py first.")
        st.stop()

    if not {"magnitude", "location", "coordinates"}.issubset(records.columns):
        st.error("The database is missing required earthquake columns.")
        st.stop()

    df = prepare_data(records)
    if df.empty:
        st.info("No earthquake records have valid magnitudes and coordinates.")
        st.stop()
    if len(df) < len(records):
        st.caption(f"Excluded {len(records) - len(df)} record(s) with invalid magnitude or coordinates.")

    st.sidebar.header("Map filters")
    min_mag, max_mag = float(df["magnitude"].min()), float(df["magnitude"].max())
    if min_mag < max_mag:
        low, high = st.sidebar.slider("Magnitude range", min_mag, max_mag,
                                      (min_mag, max_mag), step=0.01)
    else:
        low = high = min_mag
        st.sidebar.caption(f"All earthquakes have magnitude {min_mag:g}.")
    selected = st.sidebar.multiselect("Magnitude categories", BANDS, default=BANDS)
    search = st.sidebar.text_input("Search location", placeholder="e.g. Japan")
    st.sidebar.subheader("Map display")
    show_zones = st.sidebar.checkbox("Show illustrative radius outlines", value=True)
    minimum_zone_magnitude = st.sidebar.number_input(
        "Draw outlines for magnitude at least", value=4.0, step=0.5,
        disabled=not show_zones, help="Lower this to show outlines for smaller earthquakes.")

    filtered = df[df["magnitude"].between(low, high) & df["magnitude_band"].isin(selected)].copy() # Select magnitude filters
    if search.strip():
        filtered = filtered[filtered["location"].str.contains(search.strip(), case=False, regex=False)]
    if filtered.empty:
        st.warning("No earthquakes match your filters. Try a wider range or another location.")
        st.stop()

    c1, c2, c3 = st.columns(3)     # Calculate summary statistics for the filtered earthquakes
    c1.metric("Earthquakes shown", f"{len(filtered):,}")
    c2.metric("Average magnitude", f"{filtered['magnitude'].mean():.2f}")
    c3.metric("Highest magnitude", f"{filtered['magnitude'].max():.2f}")
    st.caption(f"Showing {len(filtered):,} of {len(df):,} mappable earthquakes. Drag to pan, scroll to zoom, hover for details.")
    st.plotly_chart(make_map(filtered, show_zones, minimum_zone_magnitude), use_container_width=True,
                    config={"scrollZoom": True, "displaylogo": False})
    st.caption("Small dots mark epicentres. Colours show magnitude; outlines show a custom illustrative radius in kilometres, NOT measured or predicted shaking, damage or risk. Zoom in to see the outlines clearly.")
    with st.expander("How are the outlines calculated?"):
        st.write("The illustrative radius is 10 × 2.5^(magnitude − 3) km, limited to 5–500 km. The scale is an arbitrary visual choice, not a seismological model. Actual shaking depends on depth, geology, distance and rupture characteristics.")
        st.markdown("For actual shaking estimates, see [USGS ShakeMap](https://earthquake.usgs.gov/data/shakemap/).")

    with st.expander("View earthquake records on the map"):    # Show the mapped records and allow a CSV download
        table = filtered[["location", "magnitude", "depth_km", "latitude", "longitude", "display_radius_km"]].sort_values("magnitude", ascending=False)
        st.dataframe(table, hide_index=True)
        st.download_button("Download filtered earthquakes", table.to_csv(index=False),
                           file_name="mapped_earthquakes.csv", mime="text/csv")


if __name__ == "__main__":
    main()
