import streamlit as st
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from pathlib import Path
import sys
import re
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer

# ================= PAGE CONFIGURATION =================

st.set_page_config(
    page_title="JobAlert Hub | Sign Up",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ================= CUSTOM CSS =================

st.markdown("""
<style>

/* MAIN BACKGROUND */

.stApp {
    background:
        radial-gradient(circle at 85% 15%, #1C383A, transparent 38%),
        linear-gradient(120deg, #101F22, #142B2D 65%, #102326);

    color: #F1F7F5;
}

.block-container {
    max-width: 1300px;
    padding-top: 1.2rem;
    padding-bottom: 1rem;
}

/* HIDE STREAMLIT ELEMENTS */

#MainMenu,
footer,
header {
    visibility: hidden;
}

/* HEADER */

.header {
    background: #172B2E;
    padding: 16px 28px;
    border: 1px solid #365653;
    border-radius: 12px;

    display: flex;
    justify-content: space-between;
    align-items: center;

    margin-bottom: 30px;
}

.brand {
    color: #20B2A6;
    font-size: 25px;
    font-weight: 800;
    letter-spacing: 1px;
}

.header-tagline {
    color: #A7BCB7;
    font-size: 13px;
    letter-spacing: 1px;
}

/* LEFT SECTION */

.welcome-section {
    padding: 45px 15px 20px 10px;
}

.hero-label {
    display: inline-block;
    background: rgba(32,178,166,0.10);
    border: 1px solid rgba(32,178,166,0.35);
    color: #20B2A6;

    padding: 8px 15px;
    border-radius: 30px;

    font-size: 13px;
    font-weight: 600;
    margin-bottom: 20px;
}

.welcome-section h1 {
    color: #F1F7F5;
    font-size: 45px;
    font-weight: 800;
    line-height: 1.25;
    margin-bottom: 18px;
}

.highlight {
    color: #20B2A6;
}

.tagline {
    color: #D0DFDA;
    font-size: 19px;
    line-height: 1.7;
}

.description {
    color: #A7BCB7;
    font-size: 15px;
    line-height: 1.9;
    max-width: 470px;
    margin-top: 15px;
}

/* ILLUSTRATION */

.illustration-box {
    background: linear-gradient(
        145deg,
        rgba(32,178,166,0.09),
        rgba(23,43,46,0.55)
    );

    border: 1px solid rgba(80,140,132,0.35);
    border-radius: 20px;

    padding: 15px;
    margin-top: 25px;
}

.illustration-box svg {
    width: 100%;
    height: auto;
}

/* SIGNUP CARD */

[data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(
        145deg,
        #20383A,
        #172B2E
    ) !important;

    border: 1px solid #365653 !important;
    border-radius: 18px !important;

    padding: 20px 25px !important;

    box-shadow: 0 12px 35px rgba(0,0,0,0.23);
}

/* FORM HEADING */

.signup-heading {
    text-align: center;
    color: #20B2A6;
    font-size: 28px;
    font-weight: 750;
    margin-bottom: 5px;
}

.signup-subtitle {
    text-align: center;
    color: #A7BCB7;
    font-size: 14px;
    margin-bottom: 20px;
}

/* INPUT LABELS */

.stTextInput label,
.stTextArea label,
.stSelectbox label {
    color: #D0DFDA !important;
    font-weight: 600 !important;
    font-size: 14px !important;
}

/* INPUT FIELDS */

.stTextInput input,
.stTextArea textarea {
    background-color: #101F22 !important;
    color: #F1F7F5 !important;
    -webkit-text-fill-color: #F1F7F5 !important;

    border: 1px solid #42615D !important;
    border-radius: 8px !important;

    caret-color: #20B2A6 !important;
}

/* PLACEHOLDER */

.stTextInput input::placeholder,
.stTextArea textarea::placeholder {
    color: #829994 !important;
    -webkit-text-fill-color: #829994 !important;
    opacity: 1 !important;
}

/* INPUT FOCUS */

.stTextInput input:focus,
.stTextArea textarea:focus {
    border-color: #20B2A6 !important;
    box-shadow: 0 0 0 1px #20B2A6 !important;
}

/* BUTTONS */

div.stFormSubmitButton > button {
    height: 44px;
    border-radius: 9px;

    font-size: 15px;
    font-weight: 700;

    background: #159D91;
    color: white;
    border: 1px solid #159D91;

    transition: 0.3s ease;
}

div.stFormSubmitButton > button:hover {
    background: #20B2A6;
    color: white;
    border-color: #20B2A6;
}

/* FOOTER */

.footer {
    text-align: center;
    color: #829994;
    padding: 20px;
    margin-top: 35px;
    border-top: 1px solid #365653;
    font-size: 13px;
}

/* RESPONSIVE */

@media (max-width: 768px) {

    .welcome-section {
        padding: 20px 5px;
    }

    .welcome-section h1 {
        font-size: 35px;
    }

    .header-tagline {
        display: none;
    }

}

</style>
""", unsafe_allow_html=True)


# ================= HEADER =================

st.html("""
<div class="header">

    <div class="brand">
        JobAlert Hub
    </div>

    <div class="header-tagline">
        FIND YOUR PATH. BUILD YOUR FUTURE.
    </div>

</div>
""")


# ================= MAIN LAYOUT =================

left, right = st.columns([0.9, 1.1], gap="large")


# ================= LEFT SIDE =================

with left:

    st.html("""
    <div class="welcome-section">

        <div class="hero-label">
            ✦ START YOUR JOURNEY
        </div>

        <h1>
            Create Your<br>
            Account at<br>
            <span class="highlight">JobAlert Hub.</span>
        </h1>

        <p class="tagline">
            Your next opportunity starts here.
        </p>

        <p class="description">
            Join JobAlert Hub to explore exciting job opportunities,
            discover companies and take the first step towards
            building your dream career.
        </p>

    </div>
    """)

    # CAREER SKETCH ILLUSTRATION

    st.html("""
    <div class="illustration-box">

        <svg viewBox="0 0 420 270"
             xmlns="http://www.w3.org/2000/svg">

            <!-- Decorative circle -->

            <circle cx="210" cy="125" r="100"
                    fill="none"
                    stroke="#20B2A6"
                    stroke-width="1.5"
                    stroke-dasharray="5 7"
                    opacity="0.5"/>

            <!-- Resume document -->

            <rect x="145" y="35" width="105" height="140"
                  rx="7"
                  fill="#20383A"
                  stroke="#20B2A6"
                  stroke-width="2.5"
                  transform="rotate(-6 145 35)"/>

            <path d="M165 70 L230 64
                     M165 85 L225 80
                     M165 100 L220 95"
                  stroke="#A7BCB7"
                  stroke-width="3"
                  stroke-linecap="round"/>

            <circle cx="170" cy="125" r="6"
                    fill="none"
                    stroke="#20B2A6"
                    stroke-width="2"/>

            <path d="M185 125 L225 122"
                  stroke="#A7BCB7"
                  stroke-width="2"/>

            <!-- Briefcase -->

            <rect x="80" y="155" width="100" height="65"
                  rx="8"
                  fill="#172B2E"
                  stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M105 155 L105 143
                     Q105 135 115 135
                     L145 135 Q155 135 155 143
                     L155 155"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M80 180 L180 180"
                  stroke="#20B2A6"
                  stroke-width="2"/>

            <rect x="124" y="174" width="13" height="13"
                  rx="2"
                  fill="#20B2A6"/>

            <!-- Laptop -->

            <rect x="215" y="155" width="125" height="75"
                  rx="6"
                  fill="#172B2E"
                  stroke="#20B2A6"
                  stroke-width="3"/>

            <rect x="225" y="165" width="105" height="55"
                  rx="3"
                  fill="#101F22"
                  stroke="#A7BCB7"
                  stroke-width="1.5"/>

            <path d="M205 230 L350 230 L340 238
                     L215 238 Z"
                  fill="#20B2A6"/>

            <path d="M245 185 L310 185
                     M245 198 L300 198"
                  stroke="#20B2A6"
                  stroke-width="3"
                  stroke-linecap="round"/>

            <!-- Growth arrow -->

            <path d="M45 110 Q75 65 110 85
                     T170 50"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="2.5"
                  stroke-dasharray="5 5"/>

            <path d="M158 49 L170 50 L165 63"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="2.5"/>

            <!-- Decorative stars -->

            <path d="M330 55 L335 68 L348 73
                     L335 78 L330 91 L325 78
                     L312 73 L325 68 Z"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="2"/>

            <circle cx="375" cy="145" r="5"
                    fill="#20B2A6"/>

            <circle cx="50" cy="210" r="6"
                    fill="none"
                    stroke="#20B2A6"
                    stroke-width="2"/>

        </svg>

    </div>
    """)


# ================= RIGHT SIDE - SIGNUP FORM =================

with right:

    st.markdown("<br>", unsafe_allow_html=True)

    with st.container(border=True):

        st.html("""
        <div class="signup-heading">
            Create Account
        </div>

        <div class="signup-subtitle">
            Fill in your details to get started.
        </div>
        """)

        with st.form("signup_form"):

            # FIRST ROW

            col1, col2 = st.columns(2, gap="medium")

            with col1:

                username = st.text_input(
                    "Username",
                    placeholder="Enter your name"
                )

            with col2:

                password = st.text_input(
                    "Password",
                    placeholder="Enter password",
                    type="password"
                )

            # SECOND ROW

            col3, col4 = st.columns(2, gap="medium")

            with col3:
                st.text_input("Account Type", value="Job Seeker", disabled=True)

            with col4:

                email = st.text_input(
                    "Email",
                    placeholder="Enter email"
                )

            # THIRD ROW

            col5, col6 = st.columns(2, gap="medium")

            with col5:

                mobile = st.text_input(
                    "Mobile",
                    placeholder="Enter mobile number"
                )

            with col6:

                address = st.text_input(
                    "Address",
                    placeholder="Enter address"
                )

            st.markdown("<br>", unsafe_allow_html=True)

            signup_col, cancel_col = st.columns(2)

            with signup_col:

                submit = st.form_submit_button(
                    "Create Account →",
                    width="stretch",
                    type="primary"
                )

            with cancel_col:

                cancel = st.form_submit_button(
                    "Cancel",
                    width="stretch"
                )

            # SIGNUP ACTION

            if submit:

                if not username or not password or not email or not mobile or not address:
                    st.error("Please fill in all the required fields.")

                elif not re.fullmatch(r"\d{10}", mobile.strip()):
                    st.error("Mobile number must contain exactly 10 digits.")

                else:
                    try:
                        validate_email(email.strip())
                    except DjangoValidationError:
                        st.error("Enter a valid email address.")
                        st.stop()

                    if Customer.objects.filter(username=username).exists():
                        st.error("This username is already registered.")
                        st.stop()

                    try:
                        validate_password(password)
                    except ValidationError as exc:
                        st.error(" ".join(exc.messages))
                        st.stop()

                    customer = Customer(
                        username=username.strip(),
                        email=email.strip(),
                        mobile=mobile.strip(),
                        address=address.strip(),
                        role="user",
                    )
                    customer.set_password(password)
                    customer.save()
                    st.success("Account created successfully! Please sign in.")
                    st.switch_page("pages/signin.py")

            # CANCEL ACTION

            if cancel:

                st.info("Signup cancelled.")


# ================= FOOTER =================

st.html("""
<div class="footer">
    JobAlert Hub &nbsp; | &nbsp;
    Your Career Journey Starts Here
</div>
""")
