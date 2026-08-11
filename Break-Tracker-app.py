import streamlit as st
import pandas as pd
import time
from datetime import datetime, date
from zoneinfo import ZoneInfo
from streamlit_cookies_manager import EncryptedCookieManager    # Persistent browser login ke liye encrypted cookie manager
from streamli_autorefresh import st_autorefresh                 # Active break ka timer automatically refresh karne ke liye

# =========================================================
# CONFIG
# =========================================================

st.set_page_config(page_title = "Break Tracker", page_icon = "⏱️", layout = "wide")

# Google Sheet:
# File -> Share -> Publish to web -> Employees sheet -> CSV
GOOGLE_SHEET_CSV_URL = (
    "https://docs.google.com/spreadsheets/d/16uTzM7k9zC7Wl5hsPii-qWHPlW0NY76bjJ-q2lJj3vQ/export?format=csv&gid=0#gid=0")

# =========================================================
# COOKIE LOGIN
# =========================================================

cookies = EncryptedCookieManager(prefix="break_tracker_", password = "CHANGE_THIS_TO_A_LONG_RANDOM_PASSWORD")

if not cookies.ready():
    st.stop()


# =========================================================
# SHARED SERVER MEMORY
# =========================================================
# No database / Google Sheet storage.
# Data will remain only while Streamlit server is running.

if "break_records" not in st.session_state:
    st.session_state.break_records = {}

# Shared global dictionary
# This allows different employees' screens to see the same
# running data when using one Streamlit server process.

if "GLOBAL_BREAK_RECORDS" not in st.cache_resource():
    pass

@st.cache_resource
def get_shared_data():
    return {
        "records": {},
        "last_update": time.time()
    }


shared = get_shared_data()
records = shared["records"]


# =========================================================
# FETCH EMPLOYEES FROM GOOGLE SHEET
# =========================================================

@st.cache_data(ttl=60)
def load_employees():

    df = pd.read_csv(GOOGLE_SHEET_CSV_URL)

    df.columns = [str(c).strip() for c in df.columns]

    required_columns = [
        "ID",
        "Name",
        "Phone",
        "Email",
        "Department",
        "Designation"
    ]

    missing = [c for c in required_columns if c not in df.columns]

    if missing:
        st.error(f"Google Sheet me ye columns missing hain: {missing}")
        st.stop()

    df["ID"] = df["ID"].astype(str).str.strip()
    df["Phone"] = df["Phone"].astype(str).str.strip()
    df["Email"] = df["Email"].astype(str).str.strip()

    return df


employees = load_employees()


# =========================================================
# SESSION VARIABLES
# =========================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "employee" not in st.session_state:
    st.session_state.employee = None


# =========================================================
# AUTO LOGIN FROM COOKIE
# =========================================================

saved_employee_id = cookies.get("employee_id")

if not st.session_state.logged_in and saved_employee_id:

    employee_match = employees[
        employees["ID"].astype(str) == str(saved_employee_id)
    ]

    if len(employee_match) == 1:

        employee = employee_match.iloc[0]

        st.session_state.logged_in = True
        st.session_state.employee = employee.to_dict()


# =========================================================
# HELPER FUNCTIONS
# =========================================================

def get_today():
    return date.today().strftime("%Y-%m-%d")


def format_duration(seconds):

    seconds = int(seconds)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60

    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"

    return f"{minutes:02d}:{secs:02d}"


def make_record(employee):

    now = datetime.now()

    return {
        "Current Date": now.strftime("%d-%m-%Y"),
        "Date Key": now.strftime("%Y-%m-%d"),
        "ID": str(employee["ID"]),
        "Name": str(employee["Name"]),
        "Status": "On Break",
        "Count": 1,
        "Start Time": now,
        "Duration": 0
    }


def update_durations():

    now = datetime.now()

    for employee_id, data in records.items():

        if data["Status"] == "On Break":

            elapsed = (now - data["Start Time"]).total_seconds()

            data["Duration"] = int(elapsed)


# =========================================================
# HEADER
# =========================================================

st.title("⏱️ Break Tracker")

st.divider()


# =========================================================
# LOGIN SCREEN
# =========================================================

if not st.session_state.logged_in:

    st.subheader("Employee Login")

    col1, col2 = st.columns(2)

    with col1:
        employee_id = st.text_input(
            "Employee ID",
            placeholder="Enter Employee ID"
        )

    with col2:
        phone = st.text_input(
            "Phone Number",
            placeholder="Enter Phone Number"
        )

    login = st.button(
        "Login",
        type="primary",
        use_container_width=True
    )

    if login:

        employee_id = employee_id.strip()
        phone = phone.strip()

        employee_match = employees[
            (employees["ID"].astype(str) == employee_id) &
            (employees["Phone"].astype(str) == phone)
        ]

        if len(employee_match) == 1:

            employee = employee_match.iloc[0]

            st.session_state.logged_in = True
            st.session_state.employee = employee.to_dict()

            # Persistent login cookie
            cookies["employee_id"] = str(employee["ID"])
            cookies.save()

            st.success(
                f"Welcome, {employee['Name']}!"
            )

            time.sleep(0.5)
            st.rerun()

        else:

            st.error(
                "Invalid Employee ID or Phone Number."
            )

    st.stop()


# =========================================================
# LOGGED-IN EMPLOYEE
# =========================================================

employee = st.session_state.employee

employee_id = str(employee["ID"])
employee_name = employee["Name"]

st.success(
    f"Logged in: {employee_name} | ID: {employee_id}"
)


# =========================================================
# EMPLOYEE INFO
# =========================================================

with st.expander("Employee Details"):

    c1, c2, c3 = st.columns(3)

    c1.write(f"**Name:** {employee['Name']}")
    c1.write(f"**ID:** {employee['ID']}")

    c2.write(f"**Department:** {employee['Department']}")
    c2.write(f"**Designation:** {employee['Designation']}")

    c3.write(f"**Phone:** {employee['Phone']}")
    c3.write(f"**Email:** {employee['Email']}")


# =========================================================
# START BUTTON
# =========================================================

st.subheader("Break Control")

current_date = get_today()

existing_record = records.get(employee_id)


# If employee has an old-day record, don't show it as active
if existing_record:

    if existing_record["Date Key"] != current_date:

        # New day -> old record will not be carried forward
        existing_record = None


if existing_record and existing_record["Status"] == "On Break":

    st.info(
        f"Break started at "
        f"{existing_record['Start Time'].strftime('%I:%M:%S %p')}"
    )

    st.button(
        "Break Running...",
        disabled=True,
        use_container_width=True
    )

else:

    start_break = st.button(
        "▶ START",
        type="primary",
        use_container_width=True
    )

    if start_break:

        # New record for today
        if employee_id not in records:

            records[employee_id] = make_record(employee)

        else:

            # Existing record from previous day
            if records[employee_id]["Date Key"] != current_date:

                records[employee_id] = make_record(employee)

            else:

                # Same-day existing record
                records[employee_id]["Status"] = "On Break"
                records[employee_id]["Start Time"] = datetime.now()
                records[employee_id]["Duration"] = 0
                records[employee_id]["Count"] += 1

        shared["last_update"] = time.time()

        st.rerun()


# =========================================================
# UPDATE DURATION
# =========================================================

update_durations()


# =========================================================
# TODAY'S RECORDS
# =========================================================

st.divider()

st.subheader(
    f"Today's Break Tracker — "
    f"{datetime.now().strftime('%d-%m-%Y')}"
)


today_records = []

for employee_id, data in records.items():

    if data["Date Key"] == current_date:

        today_records.append({
            "Current Date": data["Current Date"],
            "ID": data["ID"],
            "Name": data["Name"],
            "Status": data["Status"],
            "Count": data["Count"],
            "Duration": format_duration(data["Duration"])
        })


# =========================================================
# TABLE
# =========================================================

if today_records:

    table_df = pd.DataFrame(today_records)

    table_df = table_df[
        [
            "Current Date",
            "ID",
            "Name",
            "Status",
            "Count",
            "Duration"
        ]
    ]

    st.dataframe(
        table_df,
        use_container_width=True,
        hide_index=True
    )

else:

    st.info(
        "Aaj abhi kisi employee ne break start nahi kiya hai."
    )


# =========================================================
# AUTO REFRESH
# =========================================================

time.sleep(1)

st.rerun()
