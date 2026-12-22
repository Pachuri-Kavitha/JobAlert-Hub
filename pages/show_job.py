import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import JobNotification
from pages._jobalert_ui import configure, logout_button, require_auth

configure("Manage Jobs")
require_auth("admin")

st.title("Manage Posted Job Notifications")
st.caption("View, update, delete, and inspect all posted job notifications.")

c1, c2 = st.columns(2)
if c1.button("+ Post New Job", width="stretch"):
    st.switch_page("pages/add_job.py")
if c2.button("Admin Dashboard", width="stretch"):
    st.switch_page("pages/admin_dashboard.py")

jobs = JobNotification.objects.all().order_by("-posted_date")
if not jobs:
    st.info("No job notifications posted yet.")
else:
    for job in jobs:
        with st.container(border=True):
            a, b = st.columns([3, 1])
            with a:
                st.subheader(job.job_title)
                st.markdown(f"**{job.company_name}** | {job.job_location} | {job.employment_type}")
                st.write(f"Role: {job.job_role}")
                st.write(f"Skills: {job.required_skills}")
                st.write(f"Salary: {job.salary_package} | Openings: {job.number_of_openings}")
                st.caption(f"Deadline: {job.application_deadline or 'Ongoing'} | Status: {job.job_status}")
            with b:
                if job.company_logo:
                    st.image(job.company_logo, width="stretch")
                if st.button("Update Job", key=f"update_{job.id}", width="stretch"):
                    st.session_state.edit_job_id = job.id
                    st.switch_page("pages/update_job.py")
                if st.button("Delete Job", key=f"delete_{job.id}", width="stretch"):
                    job.delete()
                    st.rerun()
                if st.button("View / Manage", key=f"manage_{job.id}", width="stretch"):
                    st.session_state.manage_job_id = job.id
                    st.switch_page("pages/manage_job.py")

st.divider()
logout_button()
