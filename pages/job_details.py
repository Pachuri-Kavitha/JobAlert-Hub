import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import AppliedJobs, Customer, JobNotification, JobReport, SavedJob
from pages._jobalert_ui import configure, require_auth, set_flash
from user_dashboard_utils import job_is_open, render_user_sidebar

configure("Job Details", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

job_id = st.session_state.get("detail_job_id")
job = JobNotification.objects.filter(id=job_id).first()
if not job:
    st.error("Job not found.")
    if st.button("Back to Jobs"):
        st.switch_page("pages/user_dashboard.py")
    st.stop()
if job.verification_status != "Approved":
    st.error("This job is awaiting verification or has been rejected.")
    st.stop()

customer = Customer.objects.filter(id=st.session_state.customer_id).first()
render_user_sidebar(customer, "user_dashboard", "Browse Jobs")
is_saved = SavedJob.objects.filter(customer=customer, job=job).exists()
is_applied = AppliedJobs.objects.filter(customer=customer, job=job).exists()

c1, c2 = st.columns([1, 4])
with c1:
    if job.company_logo:
        st.image(job.company_logo, width="stretch")
with c2:
    st.title(job.job_title)
    st.subheader(job.company_name)
    st.write(f"**Status:** {job.job_status} | **Employment:** {job.employment_type}")

details = [
    ("Job Role", job.job_role),
    ("Company Name", job.company_name),
    ("Job Location", job.job_location),
    ("Salary / Package", job.salary_package),
    ("Experience Required", job.experience_required),
    ("Required Skills", job.required_skills),
    ("Number of Openings", str(job.number_of_openings)),
    ("Application Deadline", str(job.application_deadline or "Ongoing / Rolling")),
    ("Job Posted Date", job.posted_date.strftime("%B %d, %Y")),
]
for label, value in details:
    c1, c2 = st.columns([1, 3])
    c1.write(f"**{label}:**")
    c2.write(value)

st.subheader("Full Job Description")
st.write(job.job_description)

a, b, c = st.columns(3)
if is_applied:
    a.button("Already Applied", disabled=True, width="stretch")
elif not job_is_open(job):
    a.button("Applications Closed", disabled=True, width="stretch")
elif a.button("Apply for this Job", width="stretch"):
    application, created = AppliedJobs.objects.get_or_create(customer=customer, job=job)
    if created:
        from delivery_db import Notification
        Notification.objects.get_or_create(
            customer=customer,
            event_key=f"application:{application.pk}:Applied",
            defaults={
                "title": "Application submitted",
                "message": f"Application submitted for {job.job_title}.",
            },
        )
    set_flash("Application submitted successfully.")
    st.rerun()

if is_saved:
    b.button("Bookmarked", disabled=True, width="stretch")
elif b.button("Save / Bookmark Job", width="stretch"):
    SavedJob.objects.get_or_create(customer=customer, job=job)
    set_flash("Job saved successfully.")
    st.rerun()

if job.apply_link:
    c.link_button("Visit Company Portal", job.apply_link, width="stretch")

with st.expander("Report suspicious job"):
    report_reason = st.text_area("Reason", key=f"job_report_reason_{job.pk}")
    if st.button("Submit report", key=f"job_report_submit_{job.pk}") :
        if not report_reason.strip():
            st.error("Provide a reason before submitting.")
        else:
            JobReport.objects.create(
                job=job,
                reporter=customer,
                reason=report_reason.strip(),
            )
            job.suspicious_flag = True
            job.suspicious_reason = "One or more users reported this job for admin review."
            job.save(update_fields=("suspicious_flag", "suspicious_reason"))
            st.success("Report submitted for admin review.")

if st.button("Back to Jobs", width="stretch"):
    st.switch_page("pages/user_dashboard.py")
