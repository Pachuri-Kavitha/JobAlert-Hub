
import os
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from streamlit.testing.v1 import AppTest


# Project directory
ROOT = Path(__file__).resolve().parent

sys.path.insert(0, str(ROOT))

# Django requires this setting before loading delivery_db.
os.environ.setdefault(
    "DJANGO_SECRET_KEY",
    "django-insecure-jobify-test-key"
)


def run_page(filename):
    """Run a Streamlit page using AppTest."""

    filepath = ROOT / filename

    app = AppTest.from_file(
        str(filepath),
        default_timeout=20
    )

    return app.run()


def fill_signup_form(
    app,
    username=None,
    password="Jobify@Test2026!",
    email=None,
    mobile="9876543210",
    address="Bengaluru"
):
    """Fill registration fields with test data."""

    values = {
        "Username": username or f"Test_{uuid4().hex[:8]}",
        "Password": password,
        "Email": email or f"{uuid4().hex[:8]}@example.com",
        "Mobile": mobile,
        "Address": address
    }

    for field in app.text_input:
        if field.label in values:
            field.set_value(values[field.label])

    # Do not call app.run() here.
    # Submit the form after setting all values.
    return values


def submit_form(app, index=0):
    """Click a Streamlit form submit button."""

    app.button[index].click()
    app.run()


# ==========================================
# 1. LANDING PAGE TEST CASES
# ==========================================

def test_LP_01_landing_page_loads():
    app = run_page("landingpage.py")

    assert not app.exception


def test_LP_02_create_account_button():
    app = run_page("landingpage.py")

    labels = [button.label for button in app.button]

    assert any(
        "Create Account" in label for label in labels
    )


def test_LP_03_signin_button():
    app = run_page("landingpage.py")

    labels = [button.label for button in app.button]

    assert any(
        "Sign In" in label for label in labels
    )


def test_LP_04_two_navigation_buttons():
    app = run_page("landingpage.py")

    assert len(app.button) >= 2


def test_LP_05_no_application_exception():
    app = run_page("landingpage.py")

    assert len(app.exception) == 0


# ==========================================
# 2. CREATE ACCOUNT TEST CASES
# ==========================================

def test_CA_01_signup_page_loads():
    app = run_page("pages/signup.py")

    assert not app.exception


def test_CA_02_username_field():
    app = run_page("pages/signup.py")

    labels = [field.label for field in app.text_input]

    assert "Username" in labels


def test_CA_03_password_field():
    app = run_page("pages/signup.py")

    labels = [field.label for field in app.text_input]

    assert "Password" in labels


def test_CA_04_email_field():
    app = run_page("pages/signup.py")

    labels = [field.label for field in app.text_input]

    assert "Email" in labels


def test_CA_05_mobile_field():
    app = run_page("pages/signup.py")

    labels = [field.label for field in app.text_input]

    assert "Mobile" in labels


def test_CA_06_address_field():
    app = run_page("pages/signup.py")

    labels = [field.label for field in app.text_input]

    assert "Address" in labels


def test_CA_07_account_type():
    app = run_page("pages/signup.py")

    labels = [field.label for field in app.text_input]

    assert "Account Type" in labels


def test_CA_08_empty_registration():
    app = run_page("pages/signup.py")

    submit_form(app)

    assert any(
        "Please fill in all the required fields."
        in error.value
        for error in app.error
    )


def test_CA_09_valid_username():
    app = run_page("pages/signup.py")

    data = fill_signup_form(app)

    username = next(
        field for field in app.text_input
        if field.label == "Username"
    )

    assert username.value == data["Username"]


def test_CA_10_valid_email():
    app = run_page("pages/signup.py")

    data = fill_signup_form(app)

    email = next(
        field for field in app.text_input
        if field.label == "Email"
    )

    assert email.value == data["Email"]


def test_CA_11_invalid_email():
    app = run_page("pages/signup.py")

    fill_signup_form(
        app,
        email="invalid-email"
    )

    submit_form(app)

    assert any(
        "valid email" in error.value.lower()
        for error in app.error
    )


def test_CA_12_invalid_mobile():
    app = run_page("pages/signup.py")

    fill_signup_form(
        app,
        mobile="12345"
    )

    submit_form(app)

    assert any(
        "exactly 10 digits" in error.value
        for error in app.error
    )


@pytest.mark.parametrize(
    "mobile",
    [
        "123456789",
        "12345678901",
        "abcdefghij",
        "12345abcde"
    ]
)
def test_CA_13_mobile_negative_cases(mobile):
    app = run_page("pages/signup.py")

    fill_signup_form(
        app,
        mobile=mobile
    )

    submit_form(app)

    assert any(
        "exactly 10 digits" in error.value
        for error in app.error
    )


def test_CA_14_missing_address():
    app = run_page("pages/signup.py")

    fill_signup_form(
        app,
        address=""
    )

    submit_form(app)

    assert any(
        "Please fill in all the required fields."
        in error.value
        for error in app.error
    )


def test_CA_15_weak_password():
    app = run_page("pages/signup.py")

    fill_signup_form(
        app,
        password="123"
    )

    submit_form(app)

    assert any(
        error.value for error in app.error
    )


def test_CA_16_signup_cancel_button():
    app = run_page("pages/signup.py")

    submit_form(app, index=1)

    assert any(
        "Signup cancelled." in message.value
        for message in app.info
    )


def test_CA_17_signup_buttons():
    app = run_page("pages/signup.py")

    labels = [button.label for button in app.button]

    assert any(
        "Create Account" in label for label in labels
    )

    assert any(
        "Cancel" in label for label in labels
    )


# ==========================================
# 3. SIGN IN TEST CASES
# ==========================================

def test_SI_01_signin_page_loads():
    app = run_page("pages/signin.py")

    assert not app.exception


def test_SI_02_username_field():
    app = run_page("pages/signin.py")

    labels = [field.label for field in app.text_input]

    assert "Username" in labels


def test_SI_03_password_field():
    app = run_page("pages/signin.py")

    labels = [field.label for field in app.text_input]

    assert "Password" in labels


def test_SI_04_empty_login():
    app = run_page("pages/signin.py")

    submit_form(app)

    assert any(
        "Please enter username and password."
        in error.value
        for error in app.error
    )


def test_SI_05_username_only():
    app = run_page("pages/signin.py")

    app.text_input[0].set_value("TestUser101")
    app.run()

    submit_form(app)

    assert any(
        "Please enter username and password."
        in error.value
        for error in app.error
    )


def test_SI_06_password_only():
    app = run_page("pages/signin.py")

    app.text_input[1].set_value("Test@12345")
    app.run()

    submit_form(app)

    assert any(
        "Please enter username and password."
        in error.value
        for error in app.error
    )


def test_SI_07_invalid_username_password():
    app = run_page("pages/signin.py")

    app.text_input[0].set_value(
        f"Unknown_{uuid4().hex}"
    )

    app.text_input[1].set_value(
        "WrongPassword@123"
    )

    # Submit directly without an intermediate rerun.
    submit_form(app)

    assert any(
        "Invalid username or password."
        in error.value
        for error in app.error
    )

def test_SI_08_signin_cancel():
    app = run_page("pages/signin.py")

    submit_form(app, index=1)

    assert any(
        "Sign in cancelled." in message.value
        for message in app.info
    )


def test_SI_09_signin_buttons():
    app = run_page("pages/signin.py")

    labels = [button.label for button in app.button]

    assert any(
        "Sign In" in label for label in labels
    )

    assert any(
        "Cancel" in label for label in labels
    )


def test_SI_10_password_is_hidden():
    signin_file = ROOT / "pages" / "signin.py"

    source_code = signin_file.read_text(
        encoding="utf-8"
    )

    assert 'type="password"' in source_code