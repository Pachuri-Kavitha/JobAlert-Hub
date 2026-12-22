import streamlit as st
from pathlib import Path
import sys
from datetime import date
import re

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer, JobNotification
from pages._jobalert_ui import configure, require_auth

configure("Post Job")
require_auth("admin")

st.title("Post New Job Notification")
st.caption("Fill in all details to publish a new job opportunity.")

with st.form("add_job_form"):
    c1, c2 = st.columns(2)
    with c1:
        job_title = st.text_input("Job Title *")
        job_role = st.text_input("Job Role *")
        experience_required = st.text_input("Experience Required *")
        salary_package = st.text_input("Salary / Package *")
        application_deadline = st.date_input("Application Deadline *", value=date.today())
        required_skills = st.text_input("Required Skills *")
    with c2:
        company_name = st.text_input("Company Name *")
        employment_type = st.selectbox("Employment Type *", ["Full-Time", "Part-Time", "Internship"])
        job_location = st.text_input("Job Location *")
        number_of_openings = st.number_input("Number of Openings *", min_value=1, value=1, step=1)
        job_status = st.selectbox("Job Status *", ["Active", "Closed"])
        apply_link = st.text_input("Apply Link *")
    company_logo = st.text_input(
        "Company Logo / Banner URL",
        value="https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=400&q=80",
    )
    job_description = st.text_area("Job Description *", height=150)
    submitted = st.form_submit_button("Post Job Notification", width="stretch")

if submitted:
    fields = (job_title, company_name, job_role, experience_required, job_location, salary_package,
              required_skills, apply_link, job_description)
    if not all(str(value).strip() for value in fields):
        st.error("Please fill in all required fields.")
    elif JobNotification.objects.filter(company_name=company_name, job_title=job_title).exists():
        st.error("This job already exists for this company!")
    else:
        customer = Customer.objects.filter(id=st.session_state.customer_id).first()
        suspicious_reason = ""
        combined = f"{job_title} {job_description}".casefold()
        suspicious_terms = ("pay before start", "send money", "crypto", "wire transfer")
        if any(term in combined for term in suspicious_terms) or not apply_link.startswith(("http://", "https://")):
            suspicious_reason = "Potentially suspicious terms or an invalid external application link."
        job = JobNotification.objects.create(
            job_title=job_title, company_name=company_name, job_description=job_description,
            job_role=job_role, required_skills=required_skills,
            experience_required=experience_required, job_location=job_location,
            employment_type=employment_type, salary_package=salary_package,
            number_of_openings=int(number_of_openings),
            application_deadline=application_deadline, job_status=job_status,
            apply_link=apply_link, company_logo=company_logo, posted_by=customer,
            verification_status="Pending",
            suspicious_flag=bool(suspicious_reason),
            suspicious_reason=suspicious_reason,
        )
        st.success("Job submitted for admin approval.")

b1, b2 = st.columns(2)
if b1.button("Back to Admin Dashboard", width="stretch"):
    st.switch_page("pages/admin_dashboard.py")
if b2.button("Manage Posted Jobs", width="stretch"):
    st.switch_page("pages/show_job.py")
