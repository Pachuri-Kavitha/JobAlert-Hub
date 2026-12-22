import streamlit as st
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import Customer
from pages._jobalert_ui import clear_auth_session, set_auth_token

# ================= PAGE CONFIGURATION =================

st.set_page_config(
    page_title="JobAlert Hub | Sign In",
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
        radial-gradient(circle at 85% 20%, #1C383A, transparent 38%),
        linear-gradient(120deg, #101F22, #142B2D 65%, #102326);

    color: #F1F7F5;
}

.block-container {
    max-width: 1250px;
    padding-top: 1.2rem;
    padding-bottom: 1rem;
}

/* HIDE STREAMLIT ELEMENTS */

#MainMenu,
footer,
header {
    visibility: hidden;
}

[data-testid="stSidebarNav"] {
    display: none;
}

/* HEADER */

.header {
    background: #172B2E;
    padding: 16px 28px;
    border: 1px solid #365653;
    border-radius: 12px;
    margin-bottom: 35px;

    display: flex;
    justify-content: space-between;
    align-items: center;

    box-shadow: 0 6px 20px rgba(0,0,0,0.15);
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
    padding: 65px 15px 30px 10px;
}

.hero-label {
    display: inline-block;
    background: rgba(32,178,166,0.10);
    border: 1px solid rgba(32,178,166,0.35);
    color: #20B2A6;
    padding: 7px 15px;
    border-radius: 30px;
    font-size: 13px;
    font-weight: 600;
    margin-bottom: 20px;
}

.welcome-section h1 {
    color: #F1F7F5;
    font-size: 47px;
    font-weight: 800;
    line-height: 1.25;
    margin-bottom: 20px;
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
    max-width: 480px;
    margin-top: 15px;
}

/* ILLUSTRATION BOX */

.illustration-box {
    background: linear-gradient(
        145deg,
        rgba(32,178,166,0.09),
        rgba(23,43,46,0.55)
    );

    border: 1px solid rgba(80,140,132,0.35);
    border-radius: 22px;
    padding: 18px;

    box-shadow: 0 12px 35px rgba(0,0,0,0.18);
}

.illustration-box svg {
    width: 100%;
    height: auto;
}

/* SIGN IN CARD */

[data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(
        145deg,
        #20383A,
        #172B2E
    ) !important;

    border: 1px solid #365653 !important;
    border-radius: 18px !important;

    padding: 25px 28px !important;

    box-shadow: 0 12px 35px rgba(0,0,0,0.25);
}

.signin-heading {
    text-align: center;
    color: #20B2A6;
    font-size: 29px;
    font-weight: 750;
    margin-bottom: 8px;
}

.signin-subtitle {
    text-align: center;
    color: #A7BCB7;
    font-size: 14px;
    margin-bottom: 25px;
}

/* INPUT LABELS */

.stTextInput label {
    color: #D0DFDA !important;
    font-weight: 600 !important;
}

/* INPUT FIELDS */

.stTextInput input {
    background-color: #101F22 !important;
    color: #F1F7F5 !important;
    -webkit-text-fill-color: #F1F7F5 !important;

    border: 1px solid #42615D !important;
    border-radius: 9px !important;

    height: 45px;
    caret-color: #20B2A6 !important;
}

/* PLACEHOLDER */

.stTextInput input::placeholder {
    color: #829994 !important;
    -webkit-text-fill-color: #829994 !important;
    opacity: 1 !important;
}

/* INPUT FOCUS */

.stTextInput input:focus {
    border-color: #20B2A6 !important;
    box-shadow: 0 0 0 1px #20B2A6 !important;
}

/* BUTTONS */

.stFormSubmitButton button {
    height: 44px;
    border-radius: 9px;
    font-size: 15px;
    font-weight: 700;

    background: #159D91;
    color: white;
    border: 1px solid #159D91;

    transition: 0.3s ease;
}

.stFormSubmitButton button:hover {
    background: #20B2A6;
    color: white;
    border-color: #20B2A6;
}

/* FORM MESSAGE */

.stAlert {
    border-radius: 9px;
}

/* FOOTER */

.footer {
    text-align: center;
    color: #829994;
    padding: 20px;
    margin-top: 45px;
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

    .tagline {
        font-size: 17px;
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


# ================= MAIN SECTION =================

left, right = st.columns([1.05, 0.95], gap="large")


# ================= LEFT SIDE =================

with left:

    st.html("""
    <div class="welcome-section">

        <div class="hero-label">
            ✦ WELCOME BACK
        </div>

        <h1>
            Your Next<br>
            Opportunity<br>
            <span class="highlight">Awaits You.</span>
        </h1>

        <p class="tagline">
            Continue your journey with JobAlert Hub.
        </p>

        <p class="description">
            Sign in to explore new job opportunities,
            discover companies and take the next step
            towards building your career.
        </p>

    </div>
    """)


    # SKETCH ILLUSTRATION

    st.html("""
    <div class="illustration-box">

        <svg viewBox="0 0 440 270"
             xmlns="http://www.w3.org/2000/svg">

            <!-- Decorative circle -->

            <circle cx="220" cy="130" r="105"
                    fill="none"
                    stroke="#20B2A6"
                    stroke-width="1.5"
                    stroke-dasharray="5 7"
                    opacity="0.5"/>

            <!-- Document -->

            <rect x="160" y="38" width="110" height="145"
                  rx="8"
                  fill="#20383A"
                  stroke="#20B2A6"
                  stroke-width="2.5"
                  transform="rotate(-5 160 38)"/>

            <path d="M180 75 L245 69
                     M180 90 L245 84
                     M180 105 L235 100"
                  stroke="#A7BCB7"
                  stroke-width="3"
                  stroke-linecap="round"/>

            <circle cx="185" cy="130" r="6"
                    fill="none"
                    stroke="#20B2A6"
                    stroke-width="2"/>

            <path d="M202 130 L240 127"
                  stroke="#A7BCB7"
                  stroke-width="2.5"/>

            <!-- Laptop -->

            <rect x="105" y="145" width="160" height="90"
                  rx="7"
                  fill="#172B2E"
                  stroke="#20B2A6"
                  stroke-width="3"/>

            <rect x="115" y="155" width="140" height="68"
                  rx="3"
                  fill="#101F22"
                  stroke="#A7BCB7"
                  stroke-width="1.5"/>

            <path d="M90 235 L280 235 L267 243
                     L103 243 Z"
                  fill="#20B2A6"/>

            <!-- Screen content -->

            <path d="M135 175 L225 175
                     M135 188 L215 188"
                  stroke="#20B2A6"
                  stroke-width="3"
                  stroke-linecap="round"/>

            <path d="M135 203 L180 203"
                  stroke="#A7BCB7"
                  stroke-width="2"/>

            <!-- Briefcase -->

            <rect x="290" y="155" width="85" height="65"
                  rx="8"
                  fill="#20383A"
                  stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M312 155 L312 143
                     Q312 135 322 135
                     L345 135 Q355 135 355 143
                     L355 155"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M290 183 L375 183"
                  stroke="#20B2A6"
                  stroke-width="2"/>

            <rect x="327" y="177" width="12" height="12"
                  rx="2"
                  fill="#20B2A6"/>

            <!-- Growth arrow -->

            <path d="M55 120 Q85 75 120 100
                     T190 55"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="2.5"
                  stroke-dasharray="5 5"/>

            <path d="M178 54 L190 55 L186 68"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="2.5"/>

            <!-- Decorative stars -->

            <path d="M340 45 L345 58 L358 63
                     L345 68 L340 81 L335 68
                     L322 63 L335 58 Z"
                  fill="none"
                  stroke="#20B2A6"
                  stroke-width="2"/>

            <circle cx="75" cy="195" r="7"
                    fill="none"
                    stroke="#20B2A6"
                    stroke-width="2"/>

            <circle cx="380" cy="115" r="5"
                    fill="#20B2A6"/>

        </svg>

    </div>
    """)


# ================= RIGHT SIDE - SIGN IN FORM =================

with right:

    st.markdown("<br><br>", unsafe_allow_html=True)

    with st.container(border=True):

        st.html("""
        <div class="signin-heading">
            Sign In
        </div>

        <div class="signin-subtitle">
            Enter your credentials to continue.
        </div>
        """)

        with st.form("signin_form"):

            username = st.text_input(
                "Username",
                placeholder="Enter your username",
                key="signin_username"
            )

            password = st.text_input(
                "Password",
                placeholder="Enter your password",
                type="password",
                key="signin_password"
            )

            st.markdown("<br>", unsafe_allow_html=True)

            signin, cancel = st.columns(2)

            with signin:

                submit = st.form_submit_button(
                    "Sign In →",
                    width="stretch",
                    type="primary"
                )

            with cancel:

                cancel_btn = st.form_submit_button(
                    "Cancel",
                    width="stretch"
                )

            # SIGN IN ACTION

            if submit:

                if username and password:
                    customer = Customer.objects.filter(username=username).first()
                    if customer and customer.check_password(password):
                        clear_auth_session(clear_signin_fields=False)
                        st.session_state.authenticated = True
                        st.session_state.customer_id = customer.id
                        st.session_state.username = customer.username
                        st.session_state.role = customer.role
                        set_auth_token(customer)
                        if customer.role == "admin":
                            st.switch_page("pages/admin_dashboard.py")
                        else:
                            st.switch_page("pages/job_seeker_home.py")
                    else:
                        st.error("Invalid username or password.")

                else:

                    st.error(
                        "Please enter username and password."
                    )

            # CANCEL ACTION

            if cancel_btn:

                st.info("Sign in cancelled.")


# ================= FOOTER =================

st.html("""
<div class="footer">
    JobAlert Hub &nbsp; | &nbsp;
    Your Career Journey Starts Here
</div>
""")

