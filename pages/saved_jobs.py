import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import AppliedJobs, Customer, SavedJob
from pages._jobalert_ui import configure, require_auth, set_flash
from user_dashboard_utils import job_is_open, render_user_sidebar

configure("Saved Jobs", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

customer = Customer.objects.filter(id=st.session_state.customer_id).first()
saved_entries = SavedJob.objects.filter(customer=customer).select_related("job").order_by("-saved_at")
render_user_sidebar(customer, "saved_jobs")

st.title("Saved Jobs")
st.caption(f"Candidate: {customer.username}")

c1, c2 = st.columns(2)
if c1.button("Back to Job Listings", width="stretch"):
    st.switch_page("pages/user_dashboard.py")
if c2.button("My Applications", width="stretch"):
    st.switch_page("pages/applications.py")

if not saved_entries:
    st.info("You have not bookmarked any jobs yet.")
else:
    for entry in saved_entries:
        job = entry.job
        with st.container(border=True):
            c1, c2 = st.columns([3, 1])
            with c1:
                st.subheader(job.job_title)
                st.markdown(f"**{job.company_name}**")
                st.write(f"{job.job_role} | {job.job_location} | {job.employment_type}")
                st.write(f"Salary: {job.salary_package}")
            with c2:
                if job.company_logo:
                    st.image(job.company_logo, width="stretch")
                if st.button("View Details", key=f"saved_details_{entry.id}", width="stretch"):
                    st.session_state.detail_job_id = job.id
                    st.switch_page("pages/job_details.py")
                if not job_is_open(job):
                    st.caption("Applications are closed for this job.")
                elif st.button("Apply Now", key=f"saved_apply_{entry.id}", width="stretch"):
                    AppliedJobs.objects.get_or_create(customer=customer, job=job)
                    set_flash("Application submitted successfully.")
                    st.rerun()
                if st.button("Remove", key=f"saved_remove_{entry.id}", width="stretch"):
                    entry.delete()
                    set_flash("Saved job removed successfully.")
                    st.rerun()

    if st.button("Review & Apply to All Saved Jobs", width="stretch"):
        applicable_entries = [
            entry for entry in saved_entries if job_is_open(entry.job)
        ]
        for entry in applicable_entries:
            AppliedJobs.objects.get_or_create(customer=customer, job=entry.job)
        if not applicable_entries:
            st.info("None of your saved jobs are currently accepting applications.")
        else:
            set_flash(
                f"{len(applicable_entries)} open saved job(s) added to your "
                "application history."
            )
            st.rerun()
