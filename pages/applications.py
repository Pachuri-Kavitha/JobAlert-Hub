from pathlib import Path
import sys

import streamlit as st
import pandas as pd
from django.db.models import Q
from django.utils import timezone

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import AppliedJobs, ApplicationStatusHistory, Customer
from pages._jobalert_ui import clear_auth_session, configure, require_auth
from user_dashboard_utils import render_user_sidebar


def _queue_application_view(application_ids):
    click = st.session_state.get("application_row_action")
    if click is not None:
        st.session_state.application_job_to_open = application_ids[click.row]


configure(
    "Application History",
    sidebar_state=(
        "auto" if st.session_state.get("role") == "user" else "collapsed"
    ),
    hide_default_navigation=st.session_state.get("role") == "user",
)
require_auth()

role = st.session_state.get("role")
is_admin = role == "admin"

if is_admin:
    st.title("All Candidate Applications")
    st.caption("Admin Portal | All Candidate Applications")
    nav1, nav2, nav3 = st.columns(3)
    if nav1.button("Admin Dashboard", width="stretch"):
        st.switch_page("pages/admin_dashboard.py")
    if nav2.button("Manage Jobs", width="stretch"):
        st.switch_page("pages/show_job.py")
    if nav3.button("Log out", width="stretch"):
        clear_auth_session()
        st.switch_page("landingpage.py")
    applications = AppliedJobs.objects.select_related("customer", "job")
else:
    customer = Customer.objects.filter(id=st.session_state.customer_id).first()
    render_user_sidebar(customer, "applications")
    st.title("My Application History")
    st.caption("Review the jobs you have applied for.")
    nav1, nav2 = st.columns(2)
    if nav1.button("Job Listings", width="stretch"):
        st.switch_page("pages/user_dashboard.py")
    if nav2.button("Saved Jobs", width="stretch"):
        st.switch_page("pages/saved_jobs.py")
    applications = AppliedJobs.objects.filter(customer=customer).select_related("job")

search = st.text_input("Search applications", type="search")
if search:
    if is_admin:
        applications = applications.filter(
            Q(customer__username__icontains=search)
            | Q(job__job_title__icontains=search)
            | Q(job__company_name__icontains=search)
            | Q(job__job_role__icontains=search)
            | Q(job__job_location__icontains=search)
        )
    else:
        applications = applications.filter(
            Q(job__job_title__icontains=search)
            | Q(job__company_name__icontains=search)
            | Q(job__job_role__icontains=search)
            | Q(job__job_location__icontains=search)
        )

applications = list(applications.order_by("-applied_at"))
st.subheader(f"Applications ({len(applications)})")

if not applications:
    st.info("No applications submitted yet.")
else:
    rows = []
    for application in applications:
        row = {
            "Job Title & Company": (
                f"{application.job.job_title} | {application.job.company_name}"
            ),
            "Role & Location": (
                f"{application.job.job_role} | {application.job.job_location}"
            ),
            "Applied Date": timezone.localtime(application.applied_at).strftime(
                "%b %d, %Y, %I:%M %p"
            ),
            "Status": application.status,
            "Action": "View job",
        }
        if is_admin:
            row["Applicant"] = application.customer.username
        rows.append(row)

    application_ids = [application.id for application in applications]
    columns = (
        ["Applicant", "Job Title & Company", "Role & Location",
         "Applied Date", "Status", "Action"]
        if is_admin
        else ["Job Title & Company", "Role & Location", "Applied Date", "Status", "Action"]
    )
    dataframe = pd.DataFrame(rows, columns=columns)
    st.dataframe(
        dataframe,
        column_config={
            "Job Title & Company": st.column_config.TextColumn(
                "Job Title & Company",
                width="large",
                pinned=True,
            ),
            "Action": st.column_config.ButtonColumn(
                "Action",
                type="primary",
                on_click=_queue_application_view,
                args=(application_ids,),
                key="application_row_action",
            ),
        },
        hide_index=True,
        width="stretch",
        height=min(600, 120 + 36 * len(rows)),
        alt="Application history with candidate, job, date, and status details",
    )

    if is_admin:
        for application in applications:
            with st.expander(
                f"Update status · {application.job.job_title} "
                f"({application.status})"
            ):
                with st.form(f"application_status_{application.pk}"):
                    status = st.selectbox(
                        "Application status",
                        options=[
                            choice[0]
                            for choice in AppliedJobs.STATUS_CHOICES
                        ],
                        index=[
                            choice[0]
                            for choice in AppliedJobs.STATUS_CHOICES
                        ].index(application.status),
                    )
                    submitted = st.form_submit_button("Save status")
                if submitted:
                    old_status = application.status
                    application.status = status
                    application.save(update_fields=("status",))
                    if old_status != status:
                        ApplicationStatusHistory.objects.create(
                            application=application,
                            admin=Customer.objects.filter(
                                id=st.session_state.customer_id,
                                role="admin",
                            ).first(),
                            old_status=old_status,
                            new_status=status,
                        )
                        from delivery_db import Notification
                        Notification.objects.get_or_create(
                            customer=application.customer,
                            event_key=f"application:{application.pk}:{status}",
                            defaults={
                                "title": "Application status updated",
                                "message": (
                                    f"Your application for {application.job.job_title} "
                                    f"is {status.lower()}."
                                ),
                            },
                        )
                    st.success("Application status updated.")
                    st.rerun()

    application_id_to_open = st.session_state.pop("application_job_to_open", None)
    if application_id_to_open is not None:
        application = AppliedJobs.objects.select_related("job").get(
            id=application_id_to_open
        )
        if is_admin:
            st.session_state.manage_job_id = application.job_id
            st.switch_page("pages/manage_job.py")
        else:
            st.session_state.detail_job_id = application.job_id
            st.switch_page("pages/job_details.py")
