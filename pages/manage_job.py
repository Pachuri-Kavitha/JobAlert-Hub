import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import JobNotification
from pages._jobalert_ui import configure, require_auth

configure("Company Job Management")
require_auth("admin")

job_id = st.session_state.get("manage_job_id")
selected = JobNotification.objects.filter(id=job_id).first()
if not selected:
    st.error("Job not found.")
    st.stop()

st.title("Company Job Management")
st.subheader(f"Company: {selected.company_name}")

company_jobs = JobNotification.objects.filter(company_name=selected.company_name)
c1, c2, c3 = st.columns(3)
c1.metric("Total Jobs", company_jobs.count())
c2.metric("Active Jobs", company_jobs.filter(job_status="Active").count())
c3.metric("Closed Jobs", company_jobs.filter(job_status="Closed").count())

search = st.text_input("Search Job Title")
location = st.text_input("Location")
employment = st.selectbox("Employment Type", ["All", "Full-Time", "Part-Time", "Internship"])
status = st.selectbox("Job Status", ["All", "Active", "Closed"])

filtered = company_jobs
if search:
    filtered = filtered.filter(job_title__icontains=search)
if location:
    filtered = filtered.filter(job_location__icontains=location)
if employment != "All":
    filtered = filtered.filter(employment_type=employment)
if status != "All":
    filtered = filtered.filter(job_status=status)

st.subheader(f"Available Jobs ({filtered.count()})")
for job in filtered:
    with st.container(border=True):
        st.markdown(f"### {job.job_title}")
        st.write(f"**Role:** {job.job_role}")
        st.write(f"**Location:** {job.job_location} | **Employment:** {job.employment_type}")
        st.write(f"**Experience:** {job.experience_required} | **Salary:** {job.salary_package}")
        st.write(f"**Openings:** {job.number_of_openings} | **Deadline:** {job.application_deadline or 'Ongoing'}")
        st.write(job.job_description)
        a, b = st.columns(2)
        if a.button("Update Job", key=f"manage_update_{job.id}", width="stretch"):
            st.session_state.edit_job_id = job.id
            st.switch_page("pages/update_job.py")
        if b.button("Delete Job", key=f"manage_delete_{job.id}", width="stretch"):
            job.delete()
            st.rerun()
