import re
from urllib.parse import urlsplit

import requests
import streamlit as st
from django.db.models import Q
from django.utils import timezone

from delivery_db import (
    AppliedJobs,
    CandidateProfile,
    Customer,
    JobNotification,
    SavedJob,
)
from pages._jobalert_ui import clear_auth_session
from django.utils import timezone


def active_jobs_queryset():
    today = timezone.localdate()
    return JobNotification.objects.filter(
        job_status="Active",
        verification_status="Approved",
    ).filter(
        Q(application_deadline__isnull=True)
        | Q(application_deadline__gte=today)
    )


def job_is_open(job):
    return (
        job.job_status == "Active"
        and (
            job.application_deadline is None
            or job.application_deadline >= timezone.localdate()
        )
    )


@st.cache_data(ttl="15m")
def load_external_jobs():
    response = requests.get(
        "https://arbeitnow.com/api/job-board-api",
        timeout=10,
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Arbeitnow returned an unexpected response.")

    jobs = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue
        title = item.get("title")
        company = item.get("company_name")
        url = item.get("url")
        if not all(
            isinstance(value, str) and value.strip()
            for value in (title, company, url)
        ):
            continue
        try:
            parsed_url = urlsplit(url)
        except ValueError:
            continue
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            continue
        tags = item.get("tags")
        job_types = item.get("job_types")
        jobs.append({
            "title": title,
            "company": company,
            "location": item.get("location") or "Not specified",
            "tags": [str(tag) for tag in tags] if isinstance(tags, list) else [],
            "job_types": (
                [str(job_type) for job_type in job_types]
                if isinstance(job_types, list) else []
            ),
            "remote": item.get("remote") is True,
            "url": url,
        })
    return jobs


def profile_completion(customer, profile):
    completed_fields = (
        bool(profile.full_name.strip()),
        bool(customer.email.strip()),
        bool(customer.mobile.strip()),
        bool(profile.education.strip()),
        bool(profile.skills.strip()),
        bool(profile.preferred_role.strip()),
        bool(profile.preferred_location.strip()),
        bool(profile.resume),
        bool(profile.github_url.strip()),
        bool(profile.linkedin_url.strip()),
        bool(profile.certificates.strip()),
    )
    return round(100 * sum(completed_fields) / len(completed_fields))


def _skill_terms(value):
    return {
        term.strip().casefold()
        for term in re.split(r"[,;\n]+", value)
        if term.strip()
    }


def _meaningful_words(value):
    return {
        word.casefold()
        for word in re.findall(r"[a-zA-Z0-9+#.]+", value)
        if len(word) >= 4
    }


def job_match_score(profile, job):
    score = 0
    job_text = " ".join(
        (
            job.job_title,
            job.job_role,
            job.required_skills,
            job.job_description,
        )
    ).casefold()

    skills = _skill_terms(profile.skills)
    if skills:
        matched_skills = sum(
            _contains_phrase(
                " ".join(
                    (
                        job.job_title,
                        job.job_role,
                        job.required_skills,
                        job.job_description,
                    )
                ),
                skill,
            )
            for skill in skills
        )
        score += round(40 * matched_skills / len(skills))

    preferred_role = profile.preferred_role.strip().casefold()
    if preferred_role:
        role_text = f"{job.job_title} {job.job_role}".casefold()
        role_words = _meaningful_words(preferred_role)
        role_matches = sum(_contains_phrase(role_text, word) for word in role_words)
        score += round(20 * role_matches / max(1, len(role_words)))

    preferred_location = profile.preferred_location.strip().casefold()
    if preferred_location and preferred_location in job.job_location.casefold():
        score += 15

    education_words = _meaningful_words(profile.education)
    if education_words:
        education_matches = sum(word in job_text for word in education_words)
        score += round(10 * education_matches / len(education_words))

    candidate_years = re.search(r"\d+(?:\.\d+)?", profile.experience)
    required_years = re.search(r"\d+(?:\.\d+)?", job.experience_required)
    if candidate_years and required_years:
        if float(candidate_years.group()) >= float(required_years.group()):
            score += 15

    return score


def _contains_phrase(text, phrase):
    return re.search(
        rf"(?<![a-z0-9]){re.escape(phrase.casefold())}(?![a-z0-9])",
        text.casefold(),
    ) is not None


def recommended_jobs(profile, jobs=None):
    if jobs is None:
        jobs = active_jobs_queryset()
    matches = [
        (job_match_score(profile, job), job)
        for job in jobs
    ]
    return sorted(
        ((score, job) for score, job in matches if score > 0),
        key=lambda item: (item[0], item[1].posted_date),
        reverse=True,
    )


def recent_notifications(customer, profile, jobs):
    notifications = []
    from delivery_db import Notification

    for application in AppliedJobs.objects.filter(customer=customer).select_related("job").order_by("-applied_at")[:20]:
        event_key = f"application:{application.pk}:{application.status}"
        message = (
            f"Application submitted for {application.job.job_title}."
            if application.status == "Applied"
            else f"Your application for {application.job.job_title} is {application.status.lower()}."
        )
        Notification.objects.get_or_create(
            customer=customer,
            event_key=event_key,
            defaults={"title": "Application update", "message": message},
        )

    if profile_completion(customer, profile) < 100:
        Notification.objects.get_or_create(
            customer=customer,
            event_key="profile:incomplete",
            defaults={
                "title": "Complete your profile",
                "message": "Complete your profile to improve your job recommendations.",
            },
        )

    if jobs:
        job = jobs[0]
        Notification.objects.get_or_create(
            customer=customer,
            event_key=f"recommendation:{job.pk}",
            defaults={
                "title": "Recommended job",
                "message": f"New opportunity: {job.job_title} matches your profile.",
            },
        )

    return [
        (item.created_at, item.message)
        for item in Notification.objects.filter(customer=customer).order_by("-created_at")[:20]
    ]

    return sorted(notifications, key=lambda item: item[0], reverse=True)[:5]


def render_user_sidebar(customer, current_page, dashboard_section="Dashboard"):
    from django.utils.html import escape

    st.sidebar.markdown(
        (
            '<div style="padding:8px 4px 20px">'
            '<div style="font-size:23px;font-weight:800;color:#20B2A6">'
            'Jobify</div><div style="color:#A7BCB7;font-size:13px">'
            f'{escape(customer.username)}</div></div>'
        ),
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("**WORKSPACE**")
    items = (
        ("Dashboard", "dashboard", "user_dashboard", "Dashboard"),
        ("Browse Jobs", "search", "user_dashboard", "Browse Jobs"),
        ("Recommended Jobs", "auto_awesome", "user_dashboard", "Recommended Jobs"),
        ("My Applications", "description", "applications", None),
        ("Saved Jobs", "bookmark", "saved_jobs", None),
        ("AI Career Tools", "psychology", "ai_career", None),
        ("Career Tools", "work", "career_tools", None),
    )
    for label, icon, page, section in items:
        active = (
            current_page == page
            and (section is None or dashboard_section == section)
        )
        st.sidebar.button(
            label,
            key=f"user_navigation_{label.lower().replace(' ', '_')}",
            icon=f":material/{icon}:",
            type="primary" if active else "secondary",
            width="stretch",
            on_click=_navigate_user_page,
            args=(page, section, current_page),
        )

    st.sidebar.markdown("**ACCOUNT**")
    account_items = (
        ("My Profile", "person", "profile"),
        ("Resume Management", "article", "resume"),
        ("Notifications", "notifications", "notifications"),
        ("Settings", "settings", "settings"),
    )
    for label, icon, page in account_items:
        st.sidebar.button(
            label,
            key=f"user_navigation_{page}",
            icon=f":material/{icon}:",
            type="primary" if current_page == page else "secondary",
            width="stretch",
            on_click=_navigate_user_page,
            args=(page, None, current_page),
        )

    st.sidebar.divider()
    st.sidebar.button(
        "Logout",
        key="user_navigation_logout",
        icon=":material/logout:",
        width="stretch",
        on_click=_logout,
    )

    with st.expander("Menu", icon=":material/menu:", expanded=False):
        mobile_items = items + tuple(
            (label, icon, page, None)
            for label, icon, page in account_items
        )
        for label, icon, page, section in mobile_items:
            st.button(
                label,
                key=f"user_mobile_navigation_{page}_{label.lower().replace(' ', '_')}",
                icon=f":material/{icon}:",
                width="stretch",
                on_click=_navigate_user_page,
                args=(page, section, current_page),
            )
        st.button(
            "Logout",
            key="user_mobile_navigation_logout",
            icon=":material/logout:",
            width="stretch",
            on_click=_logout,
        )


def _navigate_user_page(page, section, current_page):
    if section:
        st.session_state.jobify_dashboard_section = section
    if page != current_page:
        st.switch_page(f"pages/{page}.py")
    else:
        st.rerun()


def _logout():
    clear_auth_session()
    st.switch_page("landingpage.py")


def get_or_create_profile(customer):
    profile, _ = CandidateProfile.objects.get_or_create(customer=customer)
    return profile


def job_status_badge(status):
    from django.utils.html import escape

    colors = {
        "Applied": ("#E7F0FF", "#315C9B"),
        "Under Review": ("#FFF4D6", "#8A6510"),
        "Shortlisted": ("#E5F7EE", "#177245"),
        "Rejected": ("#FDECEC", "#A33A3A"),
        "Selected": ("#E5F7EE", "#177245"),
    }
    background, foreground = colors.get(status, ("#EEF1F4", "#52616B"))
    return (
        f'<span style="display:inline-block;padding:4px 10px;border-radius:20px;'
        f'background:{background};color:{foreground};font-size:12px;'
        f'font-weight:700">{escape(status)}</span>'
    )
