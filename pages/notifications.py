from pathlib import Path
import sys

import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer
from pages._jobalert_ui import configure, require_auth
from user_dashboard_utils import (
    get_or_create_profile,
    recent_notifications,
    recommended_jobs,
    render_user_sidebar,
)


configure("Notifications", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
profile = get_or_create_profile(customer)
render_user_sidebar(customer, "notifications")

st.title("Notifications")
st.caption("Recent application activity and opportunities based on your profile.")

recommended = [
    job for _, job in recommended_jobs(profile)
]
notifications = recent_notifications(customer, profile, recommended)
if not notifications:
    st.info("You're all caught up. New activity will appear here.")
else:
    for created_at, message in notifications:
        with st.container(border=True):
            st.markdown(f"**{message}**")
            st.caption(created_at.strftime("%b %d, %Y"))

if st.button("Browse recommended jobs"):
    st.session_state.jobify_dashboard_section = "Recommended Jobs"
    st.switch_page("pages/user_dashboard.py")
