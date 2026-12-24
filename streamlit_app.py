import os
from datetime import datetime

import httpx
import streamlit as st


try:
    API_URL = st.secrets.get(
        "AIRGUARD_API_URL",
        os.getenv("AIRGUARD_API_URL", "http://127.0.0.1:8000"),
    )
except FileNotFoundError:
    API_URL = os.getenv("AIRGUARD_API_URL", "http://127.0.0.1:8000")
API_URL = API_URL.rstrip("/")


def api_get(path: str):
    response = httpx.get(f"{API_URL}{path}", timeout=10)
    response.raise_for_status()
    return response.json()


def api_post(path: str, json=None, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = httpx.post(f"{API_URL}{path}", json=json, headers=headers, timeout=10)
    if response.status_code >= 400:
        raise RuntimeError(response.json().get("detail", f"HTTP {response.status_code}"))
    return response.json()


def api_put(path: str, json=None, token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = httpx.put(f"{API_URL}{path}", json=json, headers=headers, timeout=10)
    if response.status_code >= 400:
        raise RuntimeError(response.json().get("detail", f"HTTP {response.status_code}"))
    return response.json()


st.set_page_config(
    page_title="AirGuard Delhi NCR",
    page_icon="A",
    layout="wide",
)

st.markdown(
    """
    <style>
    [data-testid="stSidebar"] { background: #10253f; }
    [data-testid="stSidebar"] * { color: #eef4f8; }
    .block-container { padding-top: 2rem; }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("AirGuard Delhi NCR")
st.caption("Decentralized air-quality monitoring and safety-validated purifier management")

with st.sidebar:
    st.header("Session")
    if "token" not in st.session_state:
        st.session_state.token = None
        st.session_state.user = None

    if st.session_state.token:
        st.success(f"Signed in: {st.session_state.user['name']}")
        if st.button("Sign out"):
            st.session_state.token = None
            st.session_state.user = None
            st.rerun()
    else:
        email = st.text_input("Email")
        password = st.text_input("Password", type="password")
        if st.button("Sign in", use_container_width=True):
            try:
                data = api_post(
                    "/api/auth/login",
                    json={"email": email, "password": password},
                )
                st.session_state.token = data["access_token"]
                st.session_state.user = data["user"]
                st.rerun()
            except Exception as exc:
                st.error(str(exc))

try:
    dashboard = api_get("/api/dashboard")
except Exception as exc:
    st.error(
        f"Cannot reach FastAPI at {API_URL}. Start it with "
        "`python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`."
    )
    st.code(str(exc))
    st.stop()

tab_dashboard, tab_monitoring, tab_devices, tab_analytics, tab_alerts, tab_assistant, tab_settings = st.tabs(
    ["Dashboard", "Air Quality", "Devices", "Analytics", "Alerts", "AI Assistant", "Settings"]
)

with tab_dashboard:
    @st.fragment(run_every="15s")
    def live_dashboard():
        live = api_get("/api/dashboard")
        if live["simulation_mode"]:
            try:
                api_post("/api/simulation/tick")
                live = api_get("/api/dashboard")
            except Exception as exc:
                st.warning(f"Live simulation refresh unavailable: {exc}")

        mode = "SIMULATION" if live["simulation_mode"] else "HARDWARE"
        st.info(f"Operating mode: {mode} | Auto-refresh: 15 seconds")

        metric_columns = st.columns(4)
        metric_columns[0].metric("Monitoring nodes", live["total_nodes"])
        metric_columns[1].metric("Online nodes", live["online_nodes"])
        metric_columns[2].metric("Active purifiers", live["active_purifiers"])
        highest = live["highest_location"]
        metric_columns[3].metric(
            "Highest PM2.5",
            f"{highest['pm25']:.1f} ug/m3" if highest else "-",
            highest["location"] if highest else None,
        )

        col_trend, col_location = st.columns([1.3, 1])
        with col_trend:
            st.subheader("Recent PM2.5 trend")
            readings = api_get("/api/readings?hours=24&limit=100")
            if readings:
                chart_data = {
                    datetime.fromisoformat(r["recorded_at"].replace("Z", "")).strftime("%H:%M"): r["pm25"]
                    for r in reversed(readings)
                }
                st.line_chart(chart_data, height=280)
            else:
                st.caption("No readings available.")

        with col_location:
            st.subheader("Current location values")
            if live["latest_readings"]:
                st.bar_chart(
                    {r["location"]: r["pm25"] for r in live["latest_readings"]},
                    height=280,
                )
            else:
                st.caption("No current readings available.")

        left, right = st.columns(2)
        with left:
            st.subheader("Latest locations")
            st.dataframe(live["latest_readings"], use_container_width=True, hide_index=True)
        with right:
            st.subheader("Recent alerts")
            if live["alerts"]:
                for alert in live["alerts"]:
                    st.warning(f"{alert['severity'].upper()} — {alert['message']}")
            else:
                st.success("No unacknowledged alerts")

    live_dashboard()

with tab_monitoring:
    st.subheader("Historical sensor readings")
    readings = api_get("/api/readings?hours=168&limit=500")
    st.dataframe(readings, use_container_width=True, hide_index=True)

with tab_devices:
    st.subheader("Monitoring and purification units")
    devices = api_get("/api/devices")
    purifiers = api_get("/api/purifiers")

    for device in devices:
        unit = next((p for p in purifiers if p["device_id"] == device["id"]), None)
        columns = st.columns([2, 2, 1, 2])
        columns[0].write(device["name"])
        columns[1].write(device["location"])
        columns[2].write(device["status"].upper())
        if unit:
            desired_action = "off" if unit["status"] == "on" else "on"
            if columns[3].button(
                f"{'Turn off' if desired_action == 'off' else 'Turn on'} {unit['name']}",
                key=f"purifier-{unit['id']}",
            ):
                if not st.session_state.token:
                    st.error("Sign in as an admin or operator before controlling a purifier.")
                else:
                    try:
                        result = api_post(
                            f"/api/purifiers/{unit['id']}/control",
                            json={"action": desired_action, "reason": "Streamlit operator control"},
                            token=st.session_state.token,
                        )
                        st.success(
                            f"Approved command: {desired_action}; feedback confirmed: "
                            f"{result['feedback_confirmed']}"
                        )
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))

    st.divider()
    st.subheader("Add monitoring node")
    with st.form("add-device"):
        name = st.text_input("Node name")
        location = st.text_input("Location")
        serial_number = st.text_input("Serial number")
        submitted = st.form_submit_button("Add node")
        if submitted:
            if not st.session_state.token:
                st.error("Sign in as an admin or operator.")
            else:
                try:
                    api_post(
                        "/api/devices",
                        json={"name": name, "location": location, "serial_number": serial_number},
                        token=st.session_state.token,
                    )
                    st.success("Monitoring node added")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

with tab_analytics:
    st.subheader("Location-wise averages")
    analytics = api_get("/api/analytics?hours=168")
    st.dataframe(analytics, use_container_width=True, hide_index=True)
    if analytics:
        st.bar_chart(
            {
                row["location"]: row["average_pm25"]
                for row in analytics
            }
        )

with tab_alerts:
    st.subheader("Pollution and system alerts")
    alerts = api_get("/api/alerts?limit=100")
    if alerts:
        st.dataframe(alerts, use_container_width=True, hide_index=True)
    else:
        st.success("No recorded alerts")

with tab_assistant:
    st.subheader("Ask AirGuard")
    if "chat" not in st.session_state:
        st.session_state.chat = []

    for role, message in st.session_state.chat:
        with st.chat_message(role):
            st.write(message)

    question = st.chat_input("Which location has the highest pollution?")
    if question:
        st.session_state.chat.append(("user", question))
        try:
            data = api_post("/api/assistant/query", json={"question": question})
            answer = data["answer"]
        except Exception as exc:
            answer = str(exc)
        st.session_state.chat.append(("assistant", answer))
        st.rerun()

with tab_settings:
    st.subheader("Pollution thresholds")
    thresholds = api_get("/api/thresholds")
    with st.form("threshold-settings"):
        pm25_warning = st.number_input("PM2.5 warning", value=float(thresholds["pm25_warning"]), min_value=0.0)
        pm25_high = st.number_input("PM2.5 high", value=float(thresholds["pm25_high"]), min_value=0.0)
        pm25_critical = st.number_input("PM2.5 critical", value=float(thresholds["pm25_critical"]), min_value=0.0)
        pm10_warning = st.number_input("PM10 warning", value=float(thresholds["pm10_warning"]), min_value=0.0)
        pm10_high = st.number_input("PM10 high", value=float(thresholds["pm10_high"]), min_value=0.0)
        pm10_critical = st.number_input("PM10 critical", value=float(thresholds["pm10_critical"]), min_value=0.0)
        hysteresis = st.number_input("Hysteresis", value=float(thresholds["hysteresis"]), min_value=0.0)
        submitted = st.form_submit_button("Save thresholds")
        if submitted:
            if not st.session_state.token:
                st.error("Sign in as an administrator.")
            else:
                try:
                    api_put(
                        "/api/thresholds",
                        json={
                            "pm25_warning": pm25_warning,
                            "pm25_high": pm25_high,
                            "pm25_critical": pm25_critical,
                            "pm10_warning": pm10_warning,
                            "pm10_high": pm10_high,
                            "pm10_critical": pm10_critical,
                            "hysteresis": hysteresis,
                        },
                        token=st.session_state.token,
                    )
                    st.success("Thresholds saved")
                except Exception as exc:
                    st.error(str(exc))
