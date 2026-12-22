from datetime import timedelta
from pathlib import Path
import sys

import pandas as pd
import streamlit as st
from django.db.models import Q
from django.utils import timezone

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import (
    AppliedJobs,
    Customer,
    JobApprovalHistory,
    JobNotification,
    JobReport,
)
from pages._jobalert_ui import configure, require_auth


configure("Admin Advanced", sidebar_state="auto")
require_auth("admin")

admin = Customer.objects.get(pk=st.session_state.customer_id)

st.title("Advanced admin")
st.caption("Analytics and job verification.")

tabs = st.tabs(["Analytics", "Job verification"])

with tabs[0]:
    st.subheader("Advanced analytics")
    users = Customer.objects.all()
    jobs = JobNotification.objects.all()
    applications = AppliedJobs.objects.all()
    active_since = timezone.now() - timedelta(days=30)
    active_users = users.filter(
        role="user",
    ).filter(
        Q(applied_jobs__applied_at__gte=active_since)
        | Q(saved_jobs__saved_at__gte=active_since)
    ).distinct().count()

    metrics = [
        ("Registered users", users.count()),
        ("Active users", active_users),
        ("Total jobs", jobs.count()),
        ("Active jobs", jobs.filter(job_status="Active").count()),
        ("Total applications", applications.count()),
    ]
    columns = st.columns(len(metrics))
    for column, (label, value) in zip(columns, metrics):
        column.metric(label, value)

    registration_rows = list(users.values("created_at"))
    if registration_rows:
        reg_df = pd.DataFrame(registration_rows)
        reg_df["Month"] = pd.to_datetime(reg_df["created_at"]).dt.strftime("%Y-%m")
        reg_df = reg_df.groupby("Month", as_index=False).size().rename(columns={"size": "Registrations"})
    else:
        reg_df = pd.DataFrame([{"Month": "No records", "Registrations": 0}])
    st.echarts_chart(
        {
            "tooltip": {"trigger": "axis"},
            "dataset": {"source": reg_df},
            "xAxis": {"type": "category"},
            "yAxis": {"type": "value"},
            "series": [{"type": "bar", "encode": {"x": "Month", "y": "Registrations"}}],
        },
        alt="Registered user totals",
    )

    application_rows = list(applications.values("applied_at", "status", "job__job_role", "job__job_title"))
    if application_rows:
        app_df = pd.DataFrame(application_rows)
        app_df["Month"] = pd.to_datetime(app_df["applied_at"]).dt.strftime("%Y-%m")
        monthly_applications = app_df.groupby("Month", as_index=False).size().rename(columns={"size": "Applications"})
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": monthly_applications},
                "xAxis": {"type": "category"},
                "yAxis": {"type": "value"},
                "series": [{"type": "line", "showSymbol": False, "encode": {"x": "Month", "y": "Applications"}}],
            },
            alt="Monthly application volume",
        )

        status_df = app_df.groupby("status", as_index=False).size().rename(columns={"status": "Status", "size": "Applications"})
        st.echarts_chart(
            {
                "tooltip": {"trigger": "item"},
                "dataset": {"source": status_df},
                "series": [{"type": "pie", "radius": "55%", "encode": {"itemName": "Status", "value": "Applications"}}],
            },
            alt="Application status distribution",
        )

        popular_df = app_df.groupby("job__job_title", as_index=False).size().rename(
            columns={"job__job_title": "Job", "size": "Applications"}
        ).sort_values("Applications", ascending=False).head(10)
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": popular_df},
                "xAxis": {"type": "value"},
                "yAxis": {"type": "category"},
                "series": [{"type": "bar", "encode": {"x": "Applications", "y": "Job"}}],
            },
            alt="Most applied job titles",
        )
    else:
        st.info("Application analytics will appear after candidates submit applications.")

    category_rows = list(jobs.values("job_role"))
    if category_rows:
        category_df = pd.DataFrame(category_rows).value_counts("job_role").rename("Jobs").reset_index()
        category_df.columns = ["Category", "Jobs"]
        st.echarts_chart(
            {
                "tooltip": {"trigger": "axis"},
                "dataset": {"source": category_df.head(10)},
                "xAxis": {"type": "category", "axisLabel": {"rotate": 35}},
                "yAxis": {"type": "value"},
                "series": [{"type": "bar", "encode": {"x": "Category", "y": "Jobs"}}],
            },
            alt="Popular job categories",
        )

with tabs[1]:
    st.subheader("Job verification")
    filter_status = st.segmented_control(
        "Verification status",
        ["Pending", "Approved", "Rejected", "All"],
        default="Pending",
    )
    verification_jobs = JobNotification.objects.all().order_by("-posted_date")
    if filter_status != "All":
        verification_jobs = verification_jobs.filter(verification_status=filter_status)

    if not verification_jobs.exists():
        st.info("No jobs match this verification filter.")
    for job in verification_jobs:
        reports = JobReport.objects.filter(job=job, resolved=False).count()
        with st.container(border=True):
            st.markdown(f"### {job.job_title}")
            st.write(f"**{job.company_name}** · {job.job_location}")
            st.caption(
                f"Verification: {job.verification_status} · "
                f"Reports: {reports} · "
                f"Suspicious: {'Yes' if job.suspicious_flag else 'No'}"
            )
            if job.suspicious_reason:
                st.warning(job.suspicious_reason)
            with st.expander("Review job details"):
                st.write(job.job_description)
                st.write(f"**Required skills:** {job.required_skills}")
                st.write(f"**Salary:** {job.salary_package or 'Not listed'}")
            c1, c2 = st.columns(2)
            reason = st.text_area(
                "Review note",
                key=f"verification_note_{job.pk}",
                max_chars=1000,
            )
            if c1.button("Approve", key=f"approve_job_{job.pk}", width="stretch"):
                old_status = job.verification_status
                job.verification_status = "Approved"
                job.suspicious_flag = False
                job.verified_by = admin
                job.verified_at = timezone.now()
                job.save(update_fields=("verification_status", "suspicious_flag", "verified_by", "verified_at"))
                JobApprovalHistory.objects.create(
                    job=job,
                    admin=admin,
                    status="Approved",
                    reason=reason.strip(),
                )
                st.success("Job approved.")
                st.rerun()
            if c2.button("Reject", key=f"reject_job_{job.pk}", width="stretch"):
                job.verification_status = "Rejected"
                job.job_status = "Closed"
                job.verified_by = admin
                job.verified_at = timezone.now()
                job.save(update_fields=("verification_status", "job_status", "verified_by", "verified_at"))
                JobApprovalHistory.objects.create(
                    job=job,
                    admin=admin,
                    status="Rejected",
                    reason=reason.strip(),
                )
                st.success("Job rejected.")
                st.rerun()

