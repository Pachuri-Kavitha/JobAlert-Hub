from pathlib import Path
import sys

import streamlit as st
from django.core.files.base import ContentFile

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer
from pages._jobalert_ui import configure, require_auth, set_flash
from user_dashboard_utils import get_or_create_profile, render_user_sidebar


MAX_RESUME_SIZE = 5 * 1024 * 1024
ALLOWED_RESUME_TYPES = {".pdf", ".docx"}

configure(
    "Resume Management",
    sidebar_state="auto",
    hide_default_navigation=True,
)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
profile = get_or_create_profile(customer)
render_user_sidebar(customer, "resume")

st.title("Resume management")
st.caption("Upload a current resume so employers can review your qualifications.")

if profile.resume:
    st.success(f"Resume on file: {Path(profile.resume.name).name}")
    try:
        with profile.resume.open("rb") as resume_file:
            resume_content = resume_file.read()
        st.download_button(
            "Download current resume",
            data=resume_content,
            file_name=Path(profile.resume.name).name,
            mime="application/octet-stream",
            width="stretch",
        )
    except OSError as exc:
        st.error(f"Could not read the saved resume: {exc}")

uploaded_resume = st.file_uploader(
    "Choose a resume",
    type=("pdf", "docx"),
    help="PDF or DOCX files up to 5 MB.",
)

if uploaded_resume is not None:
    extension = Path(uploaded_resume.name).suffix.casefold()
    if extension not in ALLOWED_RESUME_TYPES:
        st.error("Choose a PDF or DOCX file.")
    elif uploaded_resume.size > MAX_RESUME_SIZE:
        st.error("Resume files must be 5 MB or smaller.")
    elif st.button("Save resume", type="primary", key="save_resume"):
        safe_name = Path(uploaded_resume.name).name
        profile.resume.save(
            safe_name,
            ContentFile(uploaded_resume.getvalue()),
            save=True,
        )
        set_flash("Your resume has been uploaded successfully.")
        st.rerun()

if profile.resume and st.button("Remove resume", key="remove_resume"):
    profile.resume.delete(save=True)
    set_flash("Your resume has been removed.")
    st.rerun()
