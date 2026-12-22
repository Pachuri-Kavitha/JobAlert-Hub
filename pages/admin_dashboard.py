import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pages._jobalert_ui import configure, logout_button, require_auth

configure("Admin Dashboard")
require_auth("admin")

st.title("Hiring Dashboard")
st.markdown(f"### Welcome, {st.session_state.username}")
st.caption("Manage hiring drives, job notifications, and candidate applications.")

c1, c2, c3 = st.columns(3)
with c1:
    with st.container(border=True):
        st.subheader("Post a New Job")
        st.write("Create and publish new job opportunities for candidates.")
        if st.button("Post Job", key="admin_post", width="stretch"):
            st.switch_page("pages/add_job.py")
with c2:
    with st.container(border=True):
        st.subheader("Manage Jobs")
        st.write("View all posted jobs and manage existing notifications.")
        if st.button("Show All Jobs", key="admin_manage", width="stretch"):
            st.switch_page("pages/show_job.py")
with c3:
    with st.container(border=True):
        st.subheader("Candidate Applications")
        st.write("View applications submitted by candidates.")
        if st.button("View Applications", key="admin_apps", width="stretch"):
            st.switch_page("pages/applications.py")

c4, c5 = st.columns(2)
with c4:
    with st.container(border=True):
        st.subheader("Advanced Analytics")
        st.write("Review live registrations, applications, jobs, and categories.")
        if st.button("Open Analytics", key="admin_analytics", width="stretch"):
            st.switch_page("pages/admin_advanced.py")
with c5:
    with st.container(border=True):
        st.subheader("Job Verification")
        st.write("Approve or reject pending jobs and review suspicious reports.")
        if st.button("Verify Jobs", key="admin_verify", width="stretch"):
            st.session_state.admin_advanced_tab = "verification"
            st.switch_page("pages/admin_advanced.py")

st.divider()
logout_button()
