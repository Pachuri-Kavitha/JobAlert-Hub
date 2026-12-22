from pathlib import Path
import sys

import streamlit as st
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.validators import validate_email

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer
from pages._jobalert_ui import configure, require_auth
from user_dashboard_utils import render_user_sidebar


configure("Settings", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
render_user_sidebar(customer, "settings")

st.title("Settings")
st.caption("Manage your account contact details and password.")

with st.form("account_settings_form"):
    email = st.text_input("Email", value=customer.email, max_chars=254)
    mobile = st.text_input("Phone number", value=customer.mobile, max_chars=10)
    address = st.text_input("Address", value=customer.address, max_chars=50)
    account_submitted = st.form_submit_button(
        "Save account details", type="primary", width="stretch"
    )

if account_submitted:
    try:
        validate_email(email.strip())
    except ValidationError:
        st.error("Enter a valid email address.")
    else:
        if not mobile.isdigit() or len(mobile) != 10:
            st.error("Enter a 10-digit phone number.")
        elif not address.strip():
            st.error("Address is required.")
        else:
            customer.email = email.strip()
            customer.mobile = mobile
            customer.address = address.strip()
            customer.save(update_fields=("email", "mobile", "address"))
            st.success("Your account details have been updated.")
            st.rerun()

st.subheader("Change password")
with st.form("change_password_form", clear_on_submit=True):
    current_password = st.text_input(
        "Current password", type="password", max_chars=128
    )
    new_password = st.text_input(
        "New password", type="password", max_chars=128
    )
    confirm_password = st.text_input(
        "Confirm new password", type="password", max_chars=128
    )
    password_submitted = st.form_submit_button(
        "Update password", width="stretch"
    )

if password_submitted:
    if not all((current_password, new_password, confirm_password)):
        st.error("Complete all password fields.")
    elif not customer.check_password(current_password):
        st.error("The current password is incorrect.")
    elif new_password != confirm_password:
        st.error("The new passwords do not match.")
    else:
        try:
            validate_password(new_password, user=customer)
        except ValidationError as exc:
            st.error(" ".join(exc.messages))
        else:
            customer.set_password(new_password)
            customer.save(update_fields=("password",))
            st.success("Your password has been updated.")
