from pathlib import Path
import sys

import pandas as pd
import streamlit as st
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils import timezone

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import (
    ApplicationReminder,
    AppliedJobs,
    CandidateProfile,
    Customer,
    JobComparison,
    JobNotification,
    PortfolioProject,
)
from delivery.ai_features import normalize_salary
from pages._jobalert_ui import configure, require_auth, set_flash
from user_dashboard_utils import get_or_create_profile, render_user_sidebar


configure("Career Tools", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
profile = get_or_create_profile(customer)
render_user_sidebar(customer, "career_tools")

st.title("Career tools")
st.caption("Compare jobs, manage dates, build a portfolio, and understand salary ranges.")

tabs = st.tabs(["Job comparison", "Application calendar", "Career portfolio", "Salary insights"])

with tabs[0]:
    st.subheader("Compare jobs")
    available_jobs = list(JobNotification.objects.filter(job_status="Active", verification_status="Approved").order_by("-posted_date"))
    if not available_jobs:
        st.info("No active jobs are available to compare.")
    else:
        selected = st.multiselect(
            "Select 2 or more jobs",
            available_jobs,
            format_func=lambda item: f"{item.job_title} · {item.company_name}",
            key="job_comparison_selection",
        )
        comparison_name = st.text_input("Comparison name", value="My job comparison")
        if st.button("Save comparison", type="primary", key="save_comparison"):
            if len(selected) < 2:
                set_flash("Select at least two jobs before saving a comparison.", "warning")
                st.rerun()
            else:
                comparison = JobComparison.objects.create(customer=customer, name=comparison_name.strip() or "Job comparison")
                comparison.jobs.set(selected)
                set_flash("Job comparison saved successfully.")
                st.rerun()

        if selected:
            rows = []
            for job in selected:
                rows.append({
                    "Job title": job.job_title,
                    "Company": job.company_name,
                    "Salary": job.salary_package or "Not listed",
                    "Location": job.job_location,
                    "Required skills": job.required_skills,
                    "Experience": job.experience_required,
                    "Job type": job.employment_type,
                    "Description": job.job_description[:500],
                })
            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                alt="Side-by-side comparison of selected jobs",
                height=320,
            )

        saved = JobComparison.objects.filter(customer=customer).prefetch_related("jobs").order_by("-created_at")
        if saved:
            st.divider()
            st.subheader("Saved comparisons")
            for comparison in saved:
                jobs = comparison.jobs.all()
                st.caption(f"{comparison.name} · {jobs.count()} jobs · {comparison.created_at.strftime('%b %d, %Y')}")
                st.write(" / ".join(job.job_title for job in jobs))

with tabs[1]:
    st.subheader("Application calendar")
    applications = AppliedJobs.objects.filter(customer=customer).select_related("job").order_by("-applied_at")
    events = []
    for application in applications:
        events.append({
            "Date": timezone.localtime(application.applied_at).date(),
            "Type": "Applied",
            "Title": application.job.job_title,
            "Status": application.status,
        })
        if application.job.application_deadline:
            events.append({
                "Date": application.job.application_deadline,
                "Type": "Deadline",
                "Title": application.job.job_title,
                "Status": application.status,
            })

    reminders = ApplicationReminder.objects.filter(customer=customer).select_related("application")
    for reminder in reminders:
        events.append({
            "Date": reminder.reminder_date,
            "Type": "Reminder",
            "Title": reminder.title,
            "Status": "Scheduled",
        })

    if events:
        calendar_df = pd.DataFrame(events).sort_values(["Date", "Type"])
        st.dataframe(calendar_df, hide_index=True, alt="Job applications, deadlines, and reminders")
    else:
        st.info("No application dates or reminders yet.")

    with st.form("application_reminder_form"):
        title = st.text_input("Reminder title")
        reminder_date = st.date_input("Reminder date", value=timezone.localdate())
        reminder_time = st.time_input("Reminder time")
        notes = st.text_area("Notes")
        application = st.selectbox(
            "Related application",
            [None] + list(applications),
            format_func=lambda item: "No related application" if item is None else f"{item.job.job_title} · {item.status}",
        )
        submitted = st.form_submit_button("Add reminder")
    if submitted:
        if not title.strip():
            set_flash("Enter a reminder title.", "error")
            st.rerun()
        elif reminder_date < timezone.localdate():
            set_flash("Reminder date cannot be in the past.", "error")
            st.rerun()
        else:
            duplicate = ApplicationReminder.objects.filter(
                customer=customer,
                application=application,
                title=title.strip(),
                reminder_date=reminder_date,
                reminder_time=reminder_time,
                notes=notes.strip(),
            ).exists()
            if duplicate:
                set_flash("This reminder has already been added.", "warning")
                st.rerun()
            else:
                ApplicationReminder.objects.create(
                    customer=customer,
                    application=application,
                    title=title.strip(),
                    reminder_date=reminder_date,
                    reminder_time=reminder_time,
                    notes=notes.strip(),
                )
                set_flash("Reminder added successfully.")
                st.rerun()

    if reminders:
        st.divider()
        st.subheader("Manage reminders")
        for reminder in reminders:
            with st.expander(f"{reminder.reminder_date} · {reminder.title}"):
                new_title = st.text_input("Title", value=reminder.title, key=f"reminder_title_{reminder.pk}")
                new_date = st.date_input("Date", value=reminder.reminder_date, key=f"reminder_date_{reminder.pk}")
                new_notes = st.text_area("Notes", value=reminder.notes, key=f"reminder_notes_{reminder.pk}")
                c1, c2 = st.columns(2)
                if c1.button("Save", key=f"reminder_save_{reminder.pk}", width="stretch"):
                    if not new_title.strip():
                        set_flash("Reminder title cannot be empty.", "error")
                        st.rerun()
                    elif new_date < timezone.localdate():
                        set_flash("Reminder date cannot be in the past.", "error")
                        st.rerun()
                    else:
                        reminder.title = new_title.strip()
                        reminder.reminder_date = new_date
                        reminder.notes = new_notes.strip()
                        reminder.save(update_fields=("title", "reminder_date", "notes"))
                        set_flash("Reminder updated successfully.")
                        st.rerun()
                if c2.button("Delete", key=f"reminder_delete_{reminder.pk}", width="stretch"):
                    reminder.delete()
                    set_flash("Reminder deleted successfully.")
                    st.rerun()

with tabs[2]:
    st.subheader("Career portfolio")
    with st.form("portfolio_profile_form"):
        full_name = st.text_input("Full name", value=profile.full_name or customer.username)
        education = st.text_area("Education", value=profile.education)
        skills = st.text_area("Skills", value=profile.skills)
        github_url = st.text_input("GitHub URL", value=profile.github_url)
        linkedin_url = st.text_input("LinkedIn URL", value=profile.linkedin_url)
        certificates = st.text_area("Certificates", value=profile.certificates)
        submitted = st.form_submit_button("Save portfolio profile")
    if submitted:
        profile.full_name = full_name.strip()
        profile.education = education.strip()
        profile.skills = skills.strip()
        url_errors = []
        validator = URLValidator(schemes=["http", "https"])
        for label, url in (("GitHub", github_url), ("LinkedIn", linkedin_url)):
            url = url.strip()
            if url:
                try:
                    validator(url)
                except ValidationError:
                    url_errors.append(f"Enter a valid {label} URL.")
        if url_errors:
            set_flash(" ".join(url_errors), "error")
            st.rerun()
        else:
            profile.github_url = github_url.strip()
            profile.linkedin_url = linkedin_url.strip()
            profile.certificates = certificates.strip()
            profile.save(update_fields=(
                "full_name",
                "education",
                "skills",
                "github_url",
                "linkedin_url",
                "certificates",
                "updated_at",
            ))
            set_flash("Portfolio profile saved successfully.")
            st.rerun()

    st.divider()
    st.subheader("Portfolio projects")
    with st.form("portfolio_project_form"):
        title = st.text_input("Project title")
        description = st.text_area("Description")
        technologies = st.text_input("Technologies")
        github = st.text_input("Project GitHub URL")
        project_url = st.text_input("Live project URL")
        project_submitted = st.form_submit_button("Add project")
    if project_submitted:
        if not title.strip():
            set_flash("Enter a project title.", "error")
            st.rerun()
        else:
            url_errors = []
            validator = URLValidator(schemes=["http", "https"])
            for label, url in (("GitHub", github), ("Project", project_url)):
                url = url.strip()
                if url:
                    try:
                        validator(url)
                    except ValidationError:
                        url_errors.append(f"Enter a valid {label} URL.")
            if url_errors:
                set_flash(" ".join(url_errors), "error")
                st.rerun()
            else:
                duplicate = PortfolioProject.objects.filter(
                    customer=customer,
                    title=title.strip(),
                    description=description.strip(),
                    technologies=technologies.strip(),
                    github_url=github.strip(),
                    project_url=project_url.strip(),
                ).exists()
                if duplicate:
                    set_flash("This portfolio project has already been added.", "warning")
                    st.rerun()
                else:
                    PortfolioProject.objects.create(
                        customer=customer,
                        title=title.strip(),
                        description=description.strip(),
                        technologies=technologies.strip(),
                        github_url=github.strip(),
                        project_url=project_url.strip(),
                    )
                    set_flash("Portfolio project added successfully.")
                    st.rerun()

    st.markdown("### Portfolio preview")
    st.markdown(f"## {profile.full_name or customer.username}")
    st.write(profile.education or "Education not added")
    st.write(f"**Skills:** {profile.skills or 'No skills added'}")
    if profile.github_url:
        st.write(f"[GitHub]({profile.github_url})")
    if profile.linkedin_url:
        st.write(f"[LinkedIn]({profile.linkedin_url})")
    if profile.certificates:
        st.write("**Certificates:**")
        st.write(profile.certificates)
    if profile.resume:
        st.write(f"**Resume:** {Path(profile.resume.name).name}")
    projects = PortfolioProject.objects.filter(customer=customer).order_by("-created_at")
    for project in projects:
        with st.container(border=True):
            st.markdown(f"**{project.title}**")
            st.write(project.description or "No description")
            st.caption(project.technologies)
            if project.github_url:
                st.write(f"[GitHub]({project.github_url})")
            if project.project_url:
                st.write(f"[Project]({project.project_url})")

with tabs[3]:
    st.subheader("Salary insights")
    st.caption("Values are normalized to estimated annual amounts only when the source text provides enough information.")
    jobs = list(JobNotification.objects.all().order_by("-posted_date"))
    normalized = []
    for job in jobs:
        result = normalize_salary(job.salary_package)
        if result:
            record = {
                "Role": job.job_role or job.job_title,
                "Company": job.company_name,
                "Location": job.job_location,
                "Source": job.salary_package,
            }
            if result["annual_amount"] is None:
                record["Annual estimate"] = None
                record["Annual range"] = (
                    f"{result['annual_min']:,.0f} - {result['annual_max']:,.0f}"
                )
            else:
                record["Annual estimate"] = result["annual_amount"]
                record["Annual range"] = f"{result['annual_amount']:,.0f}"
            normalized.append(record)

    missing_count = sum(1 for job in jobs if normalize_salary(job.salary_package) is None)
    st.metric("Jobs with parseable salary", len(normalized))
    st.metric("Missing or unverifiable salaries", missing_count)

    if normalized:
        salary_df = pd.DataFrame(normalized)
        role_filter = st.selectbox("Filter by role", ["All"] + sorted(salary_df["Role"].unique().tolist()))
        company_filter = st.text_input("Filter by company")
        location_filter = st.text_input("Filter by location")
        filtered = salary_df.copy()
        if role_filter != "All":
            filtered = filtered[filtered["Role"] == role_filter]
        if company_filter:
            filtered = filtered[filtered["Company"].str.contains(company_filter, case=False, na=False)]
        if location_filter:
            filtered = filtered[filtered["Location"].str.contains(location_filter, case=False, na=False)]
        st.dataframe(filtered, hide_index=True, alt="Estimated annual salary records by role, company, and location")
        chart_source = filtered.dropna(subset=["Annual estimate"])
        if len(chart_source):
            chart_df = chart_source.groupby("Role", as_index=False)["Annual estimate"].mean()
            st.echarts_chart(
                {
                    "tooltip": {"trigger": "axis", "valueFormatter": "dollar"},
                    "dataset": {"source": chart_df},
                    "xAxis": {"type": "category", "axisLabel": {"rotate": 35}},
                    "yAxis": {"type": "value"},
                    "series": [{"type": "bar", "encode": {"x": "Role", "y": "Annual estimate"}}],
                },
                alt="Estimated average annual salary by job role",
            )
    else:
        st.info("No parseable salary values are available. Missing values are not estimated.")
