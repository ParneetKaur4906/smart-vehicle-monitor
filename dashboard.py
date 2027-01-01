import os
import pandas as pd
import streamlit as st
from database import (
    add_to_watchlist,
    get_inside_vehicles,
    get_recent_logs,
    get_watchlist,
    init_db,
    remove_from_watchlist,
)
from voice_commands import handle_command

st.set_page_config(page_title="Vehicle Monitoring Dashboard", layout="wide")
init_db()

st.title("Vehicle Monitoring System")

tab_logs, tab_analytics, tab_snapshots, tab_watchlist, tab_cmd = st.tabs(
    ["Vehicle Logs", "Analytics", "Snapshots", "Watchlist", "Commands"]
)

with tab_logs:
    inside = get_inside_vehicles()
    st.metric("Vehicles Currently Inside", len(inside))

    search = st.text_input("Search by plate number", "")
    logs = get_recent_logs(limit=500, search=search)
    if logs:
        df = pd.DataFrame(logs)
        cols = [c for c in ["id", "plate", "vehicle_type", "camera_name", "status", "dwell_sec", "first_seen", "last_seen"] if c in df.columns]
        st.dataframe(df[cols], use_container_width=True)
        csv = df.to_csv(index=False).encode("utf-8")
        st.download_button("Export Logs to CSV", csv, "vehicle_logs.csv", "text/csv")
    else:
        st.info("No vehicles logged yet. Run `python3 agent.py` to start detecting.")

with tab_analytics:
    logs = get_recent_logs(limit=1000)
    if logs:
        df = pd.DataFrame(logs)
        df["dt"] = pd.to_datetime(df["first_seen"], errors="coerce")
        df["hour"] = df["dt"].dt.hour

        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Vehicles per Hour")
            hourly = df.groupby("hour").size()
            st.bar_chart(hourly)
        with c2:
            st.subheader("Watchlist vs Unknown")
            wl_counts = df["is_watchlist"].map({1: "Watchlist", 0: "Unknown"}).value_counts()
            st.bar_chart(wl_counts)
    else:
        st.info("Analytics will appear once vehicles are logged.")

with tab_snapshots:
    logs = get_recent_logs(limit=24)
    cols = st.columns(4)
    shown = 0
    for row in logs:
        path = row.get("snapshot_path") or ""
        if path and os.path.exists(path):
            with cols[shown % 4]:
                st.image(path, caption=f"{row['plate']} • {row.get('camera_name', '')} • {row.get('first_seen', '')}", use_container_width=True)
            shown += 1
    if shown == 0:
        st.info("No snapshots saved yet.")

with tab_watchlist:
    with st.form("add_wl"):
        c1, c2, c3 = st.columns(3)
        plate = c1.text_input("Plate Number")
        owner = c2.text_input("Owner / Note", "Family")
        tag = c3.selectbox("Tag", ["VIP", "Alert", "Resident", "Staff"])
        if st.form_submit_button("Add to Watchlist") and plate:
            add_to_watchlist(plate, owner, tag)
            st.success(f"Added {plate.upper()}")
            st.rerun()

    for item in get_watchlist():
        c1, c2 = st.columns([4, 1])
        c1.write(f"**{item['plate']}** — {item['owner']} ({item['tag']})")
        if c2.button("Remove", key=f"rm_{item['plate']}"):
            remove_from_watchlist(item["plate"])
            st.rerun()

with tab_cmd:
    cmd = st.text_input("Enter command (e.g., 'last seen HR26DK8337', 'show recent vehicles')")
    if st.button("Run Command") and cmd:
        st.write(handle_command(cmd))
