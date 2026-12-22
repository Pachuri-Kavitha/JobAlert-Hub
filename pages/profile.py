from pathlib import Path
import sys
from django.core.exceptions import ValidationError
from django.core.validators import validate_email, URLValidator

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer
from pages._jobalert_ui import configure, require_auth, set_flash
from user_dashboard_utils import get_or_create_profile, render_user_sidebar


configure("My Profile", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
profile = get_or_create_profile(customer)
render_user_sidebar(customer, "profile")

st.title("My Profile")
st.caption("Keep your career details up to date to improve your job matches.")

with st.form("candidate_profile_form"):
    email = st.text_input("Email", value=customer.email, max_chars=254)
    full_name = st.text_input(
        "Full name",
        value=profile.full_name or customer.username,
        max_chars=100,
    )
    education = st.text_area(
        "Education",
        value=profile.education,
        placeholder="Degree, institution, or relevant qualification",
        max_chars=2000,
    )
    skills = st.text_area(
        "Skills",
        value=profile.skills,
        placeholder="Add skills separated by commas",
        max_chars=2000,
    )
    experience = st.text_input(
        "Experience",
        value=profile.experience,
        placeholder="For example: 3 years, entry level, or fresher",
        max_chars=100,
    )
    preferred_role = st.text_input(
        "Preferred job role",
        value=profile.preferred_role,
        max_chars=150,
    )
    preferred_location = st.text_input(
        "Preferred location",
        value=profile.preferred_location,
        max_chars=150,
    )
    github_url = st.text_input("GitHub URL", value=profile.github_url, max_chars=500)
    linkedin_url = st.text_input("LinkedIn URL", value=profile.linkedin_url, max_chars=500)
    certificates = st.text_area("Certificates", value=profile.certificates, max_chars=4000)
    submitted = st.form_submit_button(
        "Save profile", type="primary", width="stretch"
    )

if submitted:
    errors = []
    try:
        validate_email(email.strip())
    except ValidationError:
        errors.append("Enter a valid email address.")
    url_validator = URLValidator(schemes=["http", "https"])
    for label, url in (("GitHub", github_url), ("LinkedIn", linkedin_url)):
        url = url.strip()
        if url:
            try:
                url_validator(url)
            except ValidationError:
                errors.append(f"Enter a valid {label} URL.")
    if errors:
        set_flash(" ".join(errors), "error")
        st.rerun()
    else:
        try:
            profile.full_name = full_name.strip()
            profile.education = education.strip()
            profile.skills = skills.strip()
            profile.experience = experience.strip()
            profile.preferred_role = preferred_role.strip()
            profile.preferred_location = preferred_location.strip()
            profile.github_url = github_url.strip()
            profile.linkedin_url = linkedin_url.strip()
            profile.certificates = certificates.strip()
            profile.save(update_fields=(
                "full_name",
                "education",
                "skills",
                "experience",
                "preferred_role",
                "preferred_location",
                "github_url",
                "linkedin_url",
                "certificates",
                "updated_at",
            ))
            customer.email = email.strip()
            customer.save(update_fields=("email",))
            set_flash("Your profile has been updated successfully.")
            st.rerun()
        except Exception as exc:
            set_flash(f"Profile could not be saved: {exc}", "error")
            st.rerun()

if st.button("Manage resume"):
    st.switch_page("pages/resume.py")
