from pathlib import Path
import sys

import requests
import streamlit as st
from django.db.models import Q
from django.utils.html import escape

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import AppliedJobs, Customer, SavedJob
from pages._jobalert_ui import configure, require_auth, set_flash
from user_dashboard_utils import (
    active_jobs_queryset,
    get_or_create_profile,
    job_status_badge,
    load_external_jobs,
    profile_completion,
    recommended_jobs,
    render_user_sidebar,
)


configure(
    "User Dashboard",
    sidebar_state="auto",
    hide_default_navigation=True,
)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
profile = get_or_create_profile(customer)
section = st.session_state.get("jobify_dashboard_section", "Dashboard")
render_user_sidebar(customer, "user_dashboard", section)


def show_job_card(job, score=None, key_prefix="job"):
    with st.container(border=True):
        logo_col, details_col = st.columns([1, 5])
        with logo_col:
            if job.company_logo:
                st.image(job.company_logo, width=76)
        with details_col:
            st.subheader(job.job_title)
            st.markdown(f"**{job.company_name}** · {job.job_location}")
            if score is not None:
                st.caption(f"{score}% profile match")
        st.caption(
            f"{job.employment_type} · {job.experience_required} experience · "
            f"{job.salary_package or 'Salary not listed'}"
        )
        st.write(f"**Skills:** {job.required_skills or 'Not specified'}")
        st.caption(
            f"Posted {job.posted_date.strftime('%b %d, %Y')} · "
            f"Deadline {job.application_deadline or 'Not specified'}"
        )

        applied = AppliedJobs.objects.filter(customer=customer, job=job).exists()
        saved = SavedJob.objects.filter(customer=customer, job=job).exists()
        view_col, apply_col, save_col = st.columns(3)
        if view_col.button(
            "View Details", key=f"{key_prefix}_details_{job.pk}", width="stretch"
        ):
            st.session_state.detail_job_id = job.pk
            st.switch_page("pages/job_details.py")
        if applied:
            apply_col.button(
                "Applied",
                key=f"{key_prefix}_applied_{job.pk}",
                width="stretch",
                disabled=True,
            )
        elif apply_col.button(
            "Apply Now", key=f"{key_prefix}_apply_{job.pk}", width="stretch"
        ):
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
        if saved:
            save_col.button(
                "Saved",
                key=f"{key_prefix}_saved_{job.pk}",
                width="stretch",
                disabled=True,
            )
        elif save_col.button(
            "Save Job", key=f"{key_prefix}_save_{job.pk}", width="stretch"
        ):
            SavedJob.objects.get_or_create(customer=customer, job=job)
            set_flash("Job saved successfully.")
            st.rerun()


def show_recommended(matches, heading):
    st.subheader(heading)
    if not matches:
        st.info(
            "No recommendations yet. Add your skills, education, experience, "
            "preferred role, and location to your profile."
        )
        if st.button("Complete your profile", key="recommendations_profile"):
            st.switch_page("pages/profile.py")
        return
    for score, job in matches:
        show_job_card(job, score, "recommended")


def show_dashboard():
    available_jobs = active_jobs_queryset()
    matches = recommended_jobs(profile, available_jobs)
    applications = (
        AppliedJobs.objects.filter(customer=customer)
        .select_related("job")
        .order_by("-applied_at")
    )
    saved_jobs = SavedJob.objects.filter(customer=customer)
    pending_count = applications.filter(
        status__in=("Applied", "Under Review")
    ).count()
    stats = (
        ("Total Available Jobs", available_jobs.count(), "work"),
        ("Recommended Jobs", len(matches), "auto_awesome"),
        ("Applied Jobs", applications.count(), "description"),
        ("Saved Jobs", saved_jobs.count(), "bookmark"),
        ("Pending Applications", pending_count, "schedule"),
        (
            "Shortlisted Applications",
            applications.filter(status="Shortlisted").count(),
            "verified",
        ),
    )

    top_nav_col, notifications_col, profile_col = st.columns([5, 1, 1])
    with top_nav_col:
        st.caption("JOB SEEKER WORKSPACE")
    if notifications_col.button(
        "Notifications", key="top_notifications", width="stretch"
    ):
        st.switch_page("pages/notifications.py")
    if profile_col.button(
        customer.username, key="top_profile", width="stretch"
    ):
        st.switch_page("pages/profile.py")

    st.markdown(
        f'<div class="ja-welcome"><div class="ja-eyebrow">YOUR CAREER OVERVIEW</div>'
        f'<h1>Welcome back, {escape(customer.username)}!</h1>'
        '<p>Track your job search journey and discover opportunities that match '
        'your skills.</p></div>',
        unsafe_allow_html=True,
    )

    for row_start in (0, 3):
        columns = st.columns(3)
        for column, (label, value, icon) in zip(
            columns, stats[row_start:row_start + 3]
        ):
            with column:
                with st.container(border=True):
                    st.caption(f":material/{icon}:  {label}")
                    st.metric(label, value, label_visibility="collapsed")

    completion = profile_completion(customer, profile)
    with st.container(border=True):
        progress_col, action_col = st.columns([4, 1])
        with progress_col:
            st.markdown("### Profile completion")
            st.progress(completion, text=f"{completion}% complete")
            st.caption("A complete profile helps us find opportunities that fit.")
        with action_col:
            st.markdown("<br>", unsafe_allow_html=True)
            if st.button(
                "Complete Profile", key="complete_profile", width="stretch"
            ):
                st.switch_page("pages/profile.py")

    show_recommended(matches[:3], "Recommended for you")

    recent_applications = list(applications[:5])
    st.subheader("Recent applications")
    if not recent_applications:
        st.info("Your applications will appear here after you apply to a job.")
    else:
        headers = st.columns([3, 2, 1.5, 1.5, 1])
        for column, label in zip(
            headers, ("Job title", "Company", "Applied date", "Status", "Action")
        ):
            column.caption(label.upper())
        for application in recent_applications:
            columns = st.columns([3, 2, 1.5, 1.5, 1])
            columns[0].write(application.job.job_title)
            columns[1].write(application.job.company_name)
            columns[2].write(application.applied_at.strftime("%b %d, %Y"))
            columns[3].markdown(
                job_status_badge(application.status),
                unsafe_allow_html=True,
            )
            if columns[4].button(
                "View",
                key=f"application_view_{application.pk}",
                width="stretch",
            ):
                st.session_state.detail_job_id = application.job_id
                st.switch_page("pages/job_details.py")
    if st.button("View all applications", key="view_all_applications"):
        st.switch_page("pages/applications.py")

    st.subheader("Recently posted jobs")
    latest_jobs = list(available_jobs.order_by("-posted_date")[:3])
    if not latest_jobs:
        st.info("No active job listings are available right now.")
    for job in latest_jobs:
        with st.container(border=True):
            title_col, action_col = st.columns([4, 1])
            with title_col:
                st.markdown(f"**{job.job_title}** · {job.company_name}")
                st.caption(
                    f"{job.job_location} · {job.employment_type} · "
                    f"Posted {job.posted_date.strftime('%b %d, %Y')}"
                )
            if action_col.button(
                "View job", key=f"latest_view_{job.pk}", width="stretch"
            ):
                st.session_state.detail_job_id = job.pk
                st.switch_page("pages/job_details.py")
    if st.button("Browse all jobs", key="browse_all_jobs"):
        st.session_state.jobify_dashboard_section = "Browse Jobs"
        st.rerun()

    st.subheader("Quick actions")
    quick_actions = st.columns(4)
    for column, label, page in zip(
        quick_actions,
        ("Find jobs", "Update profile", "Upload resume", "View applications"),
        ("Browse Jobs", "profile", "resume", "applications"),
    ):
        if column.button(label, key=f"quick_{page}", width="stretch"):
            if page == "Browse Jobs":
                st.session_state.jobify_dashboard_section = page
                st.rerun()
            st.switch_page(f"pages/{page}.py")


def show_browse_jobs():
    st.title("Browse jobs")
    st.caption(
        "Explore current opportunities and search by title, company, or skills."
    )
    search_col, location_col = st.columns(2)
    query = search_col.text_input("Search jobs", key="browse_query")
    location = location_col.text_input("Location", key="browse_location")
    skills_col, experience_col = st.columns(2)
    skills = skills_col.text_input("Required skills", key="browse_skills")
    experience = experience_col.text_input(
        "Experience", key="browse_experience"
    )
    employment = st.selectbox(
        "Job type",
        ("All", "Full-Time", "Part-Time", "Internship"),
        key="browse_employment",
    )
    jobs = active_jobs_queryset().order_by("-posted_date")
    if query:
        jobs = jobs.filter(
            Q(job_title__icontains=query)
            | Q(company_name__icontains=query)
            | Q(job_role__icontains=query)
            | Q(required_skills__icontains=query)
        )
    if location:
        jobs = jobs.filter(job_location__icontains=location)
    if skills:
        jobs = jobs.filter(required_skills__icontains=skills)
    if experience:
        jobs = jobs.filter(experience_required__icontains=experience)
    if employment != "All":
        jobs = jobs.filter(employment_type=employment)
    job_list = list(jobs)
    st.caption(f"{len(job_list)} active job(s)")
    if not job_list:
        st.info("No jobs match your search. Try another location or keyword.")
    for job in job_list:
        show_job_card(job, key_prefix="browse")

    st.divider()
    st.subheader("More jobs from Arbeitnow")
    st.caption("External listings refresh automatically every 15 minutes.")
    if st.button("Refresh external listings", key="refresh_arbeitnow"):
        load_external_jobs.clear()
    try:
        external_jobs = load_external_jobs()
    except (requests.RequestException, ValueError) as exc:
        st.warning(f"Could not load external job listings: {exc}")
        return

    query_lower = query.strip().casefold()
    location_lower = location.strip().casefold()
    skills_lower = skills.strip().casefold()
    employment_lower = employment.casefold()
    filtered_external_jobs = [
        job for job in external_jobs
        if (
            not query_lower
            or query_lower in job["title"].casefold()
            or query_lower in job["company"].casefold()
            or any(query_lower in tag.casefold() for tag in job["tags"])
        )
        and (
            not location_lower
            or location_lower in job["location"].casefold()
        )
        and (not skills_lower or any(
            skills_lower in tag.casefold() for tag in job["tags"]
        ))
        and (
            employment == "All"
            or any(
                employment_lower == job_type.casefold()
                for job_type in job["job_types"]
            )
        )
    ]
    st.caption(
        f"{len(filtered_external_jobs)} external jobs match your filters "
        f"({len(external_jobs)} loaded from the API)."
    )
    if not filtered_external_jobs:
        st.info("No external jobs match your filters.")
    page_size = 25
    page_count = max(
        1,
        (len(filtered_external_jobs) + page_size - 1) // page_size,
    )
    page_number = st.selectbox(
        "External listings page",
        options=list(range(1, page_count + 1)),
        format_func=lambda page: f"Page {page} of {page_count}",
        key="arbeitnow_page",
    )
    page_start = (page_number - 1) * page_size
    for index, job in enumerate(
        filtered_external_jobs[page_start:page_start + page_size],
        start=page_start,
    ):
        with st.container(border=True):
            st.subheader(job["title"])
            st.markdown(f"**{job['company']}**")
            details = [job["location"]]
            if job["job_types"]:
                details.append(", ".join(job["job_types"]))
            if job["remote"]:
                details.append("Remote")
            st.write(" | ".join(details))
            if job["tags"]:
                st.write(f"Skills: {', '.join(job['tags'])}")
            st.link_button(
                "View and apply",
                job["url"],
                width="content",
                key=f"arbeitnow_job_{index}",
            )

if section == "Dashboard":
    show_dashboard()
elif section == "Browse Jobs":
    show_browse_jobs()
else:
    matches = recommended_jobs(profile, active_jobs_queryset())
    st.title("Recommended jobs")
    st.caption(
        "Ranked by profile skills, education, experience, role, and location."
    )
    show_recommended(matches, "Best matches for your profile")


st.markdown(
    """
    <style>
    .ja-welcome { padding: 14px 0 24px; }
    .ja-welcome h1 { margin: 0 0 8px; color: #F1F7F5; font-size: clamp(30px, 4vw, 42px); }
    .ja-welcome p { margin: 0; color: #A7BCB7; font-size: 16px; }
    .ja-eyebrow { color: #20B2A6; font-size: 12px; font-weight: 800; letter-spacing: 1.5px; }
    .ja-table-wrap { overflow-x: auto; border: 1px solid #365653; border-radius: 12px; }
    .ja-table { border-collapse: collapse; width: 100%; min-width: 600px; }
    .ja-table th, .ja-table td { padding: 13px 15px; border-bottom: 1px solid #365653; text-align: left; }
    .ja-table th { color: #A7BCB7; font-size: 12px; text-transform: uppercase; }
    .ja-table tr:last-child td { border-bottom: 0; }
    @media (max-width: 760px) {
        .block-container { padding: 1rem 1rem 2rem; }
        .ja-welcome { padding: 8px 0 18px; }
    }
    </style>
    """,
    unsafe_allow_html=True,
)
