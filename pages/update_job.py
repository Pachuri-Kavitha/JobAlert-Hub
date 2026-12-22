import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import JobNotification
from pages._jobalert_ui import configure, require_auth

configure("Update Job")
require_auth("admin")

job_id = st.session_state.get("edit_job_id")
job = JobNotification.objects.filter(id=job_id).first()
if not job:
    st.error("Job not found.")
    if st.button("Back to Manage Jobs"):
        st.switch_page("pages/show_job.py")
    st.stop()

st.title("Update Job Notification")
st.caption(f"Modify hiring criteria, deadlines, and description for {job.job_title}.")

with st.form("update_job_form"):
    c1, c2 = st.columns(2)
    with c1:
        job_title = st.text_input("Job Title *", value=job.job_title)
        job_role = st.text_input("Job Role *", value=job.job_role)
        experience_required = st.text_input("Experience Required *", value=job.experience_required)
        salary_package = st.text_input("Salary / Package *", value=job.salary_package)
        application_deadline = st.date_input("Application Deadline", value=job.application_deadline)
        required_skills = st.text_input("Required Skills *", value=job.required_skills)
    with c2:
        company_name = st.text_input("Company Name *", value=job.company_name)
        employment_type = st.selectbox("Employment Type *", ["Full-Time", "Part-Time", "Internship"],
                                       index=["Full-Time", "Part-Time", "Internship"].index(job.employment_type)
                                       if job.employment_type in ["Full-Time", "Part-Time", "Internship"] else 0)
        job_location = st.text_input("Job Location *", value=job.job_location)
        number_of_openings = st.number_input("Number of Openings *", min_value=1, value=job.number_of_openings)
        job_status = st.selectbox("Job Status *", ["Active", "Closed"],
                                  index=0 if job.job_status == "Active" else 1)
        apply_link = st.text_input("Apply Link *", value=job.apply_link)
    company_logo = st.text_input("Company Logo / Banner URL", value=job.company_logo)
    job_description = st.text_area("Job Description *", value=job.job_description, height=150)
    submitted = st.form_submit_button("Save Changes", width="stretch")

if submitted:
    for field, value in {
        "job_title": job_title, "company_name": company_name, "job_description": job_description,
        "job_role": job_role, "required_skills": required_skills,
        "experience_required": experience_required, "job_location": job_location,
        "salary_package": salary_package, "apply_link": apply_link,
    }.items():
        setattr(job, field, value)
    job.employment_type = employment_type
    job.number_of_openings = int(number_of_openings)
    job.application_deadline = application_deadline
    job.job_status = job_status
    job.company_logo = company_logo
    job.save()
    st.success("Job updated successfully.")

b1, b2 = st.columns(2)
if b1.button("Back to Manage Jobs", width="stretch"):
    st.switch_page("pages/show_job.py")
if b2.button("Admin Dashboard", width="stretch"):
    st.switch_page("pages/admin_dashboard.py")
