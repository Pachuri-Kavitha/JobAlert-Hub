import streamlit as st

# ================= PAGE CONFIGURATION =================

st.set_page_config(
    page_title="JobAlert Hub | Welcome",
    page_icon="💼",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# ================= NAVIGATION =================

if "page" not in st.session_state:
    st.session_state.page = "landingpage.py"


# ================= CUSTOM CSS =================

st.markdown("""
<style>

/* MAIN BACKGROUND */

.stApp {
    background:
        radial-gradient(circle at 85% 25%, #1C383A 0%, transparent 35%),
        linear-gradient(120deg, #101F22, #142B2D 65%, #102326);

    color: #F1F7F5;
}

.block-container {
    max-width: 1350px;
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
    background: rgba(23, 43, 46, 0.95);
    padding: 16px 28px;
    border: 1px solid #365653;
    border-radius: 12px;

    display: flex;
    justify-content: space-between;
    align-items: center;

    margin-bottom: 35px;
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

/* HERO SECTION */

.hero-section {
    padding: 45px 10px 25px 15px;
}

.welcome-section h1 {
    color: #F1F7F5;
    font-size: 53px;
    font-weight: 800;
    line-height: 1.2;
    margin-bottom: 20px;
}

.highlight {
    color: #20B2A6;
}

.tagline {
    color: #D0DFDA;
    font-size: 21px;
    line-height: 1.7;
    font-weight: 500;
}

.description {
    color: #A7BCB7;
    font-size: 16px;
    line-height: 1.9;
    max-width: 510px;
    margin-top: 15px;
}

/* SMALL LABEL */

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

/* ILLUSTRATION AREA */

.illustration-box {
    background: linear-gradient(
        145deg,
        rgba(32,178,166,0.09),
        rgba(23,43,46,0.55)
    );

    border: 1px solid rgba(80,140,132,0.35);
    border-radius: 25px;

    padding: 25px;
    min-height: 330px;

    display: flex;
    justify-content: center;
    align-items: center;

    box-shadow: 0 15px 40px rgba(0,0,0,0.18);
}

.illustration-box svg {
    width: 100%;
    max-width: 440px;
    height: auto;
}

/* SECTION HEADING */

.section-heading {
    color: #F1F7F5;
    font-size: 28px;
    font-weight: 750;
    margin-top: 35px;
    margin-bottom: 8px;
    text-align: center;
}

.section-subheading {
    color: #A7BCB7;
    text-align: center;
    font-size: 15px;
    margin-bottom: 25px;
}

/* LOGIN CARDS */

[data-testid="stVerticalBlockBorderWrapper"] {
    background: linear-gradient(
        145deg,
        #20383A,
        #172B2E
    );

    border: 1px solid #365653 !important;
    border-radius: 17px;

    padding: 20px 22px !important;

    box-shadow: 0 10px 30px rgba(0,0,0,0.22);

    transition: all 0.3s ease;
}

[data-testid="stVerticalBlockBorderWrapper"]:hover {
    border-color: #20B2A6 !important;
    transform: translateY(-4px);
    box-shadow: 0 15px 35px rgba(0,0,0,0.3);
}

/* CARD CONTENT */

.login-card {
    text-align: center;
    padding: 10px 5px;
}

.card-icon {
    color: #20B2A6;
    font-size: 32px;
    margin-bottom: 8px;
}

.login-card h3 {
    color: #20B2A6;
    font-size: 21px;
    font-weight: 750;
    margin-bottom: 10px;
}

.login-card p {
    color: #B5C8C2;
    font-size: 14px;
    line-height: 1.7;
    min-height: 45px;
}

/* BUTTONS */

div.stButton > button {
    background: linear-gradient(
        100deg,
        #159D91,
        #20B2A6
    );

    color: #FFFFFF;
    border: none;
    border-radius: 9px;

    height: 45px;
    font-size: 15px;
    font-weight: 700;

    transition: all 0.3s ease;
}

div.stButton > button:hover {
    background: #27C5B7;
    color: white;
    border: none;
    box-shadow: 0 5px 18px rgba(32,178,166,0.3);
}

/* FOOTER */

.footer {
    text-align: center;
    color: #829994;
    padding: 20px;
    margin-top: 45px;
    border-top: 1px solid #365653;
    font-size: 13px;
    letter-spacing: 0.5px;
}

/* RESPONSIVE */

@media (max-width: 768px) {

    .welcome-section h1 {
        font-size: 36px;
    }

    .tagline {
        font-size: 17px;
    }

    .hero-section {
        padding: 20px 5px;
    }

    .section-heading {
        font-size: 23px;
    }

    .illustration-box {
        min-height: 250px;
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


# ================= HERO SECTION =================

left, right = st.columns([1.1, 0.9], gap="large")


# LEFT SIDE

with left:

    st.html("""
    <div class="hero-section">

        <div class="hero-label">
            ✦ YOUR CAREER JOURNEY STARTS HERE
        </div>

        <div class="welcome-section">

            <h1>
                Welcome to<br>
                <span class="highlight">JobAlert Hub.</span>
            </h1>

            <p class="tagline">
                Where you meet your first job.<br>
                Start your career journey with us.
            </p>

            <p class="description">
                Discover exciting opportunities, explore
                companies, and find the right career path.
                Your next opportunity could be just one
                click away.
            </p>

        </div>

    </div>
    """)


# RIGHT SIDE - HAND-DRAWN SVG ILLUSTRATION

with right:

    st.html("""
    <div class="illustration-box">

        <svg viewBox="0 0 460 350"
             xmlns="http://www.w3.org/2000/svg">

            <!-- Decorative circles -->

            <circle cx="370" cy="65" r="35"
                    fill="none" stroke="#20B2A6"
                    stroke-width="2" opacity="0.4"/>

            <circle cx="75" cy="270" r="22"
                    fill="none" stroke="#20B2A6"
                    stroke-width="2" opacity="0.4"/>

            <path d="M35 90 Q55 55 85 75"
                  fill="none" stroke="#20B2A6"
                  stroke-width="2" stroke-dasharray="5 6"/>

            <!-- Desk -->

            <path d="M65 275 Q220 265 395 275"
                  fill="none" stroke="#A7BCB7"
                  stroke-width="3"/>

            <path d="M100 275 L100 305 M360 275 L360 305"
                  stroke="#A7BCB7" stroke-width="3"/>

            <!-- Laptop -->

            <rect x="170" y="185" width="125" height="82"
                  rx="7" fill="#172B2E"
                  stroke="#20B2A6" stroke-width="3"/>

            <rect x="180" y="195" width="105" height="62"
                  rx="3" fill="#20383A"
                  stroke="#A7BCB7" stroke-width="1.5"/>

            <path d="M155 267 L310 267 L300 276 L165 276 Z"
                  fill="#20B2A6" stroke="#20B2A6"
                  stroke-width="2"/>

            <!-- Laptop screen content -->

            <path d="M195 210 L270 210 M195 220 L255 220
                     M195 230 L245 230"
                  stroke="#20B2A6" stroke-width="3"
                  stroke-linecap="round"/>

            <circle cx="195" cy="244" r="5"
                    fill="#20B2A6"/>

            <path d="M207 244 L260 244"
                  stroke="#A7BCB7" stroke-width="2"/>

            <!-- Resume document -->

            <rect x="310" y="100" width="90" height="125"
                  rx="7" fill="#20383A"
                  stroke="#20B2A6" stroke-width="2.5"
                  transform="rotate(7 310 100)"/>

            <path d="M330 125 L380 132
                     M328 140 L375 147
                     M326 155 L370 162"
                  stroke="#A7BCB7" stroke-width="3"
                  stroke-linecap="round"/>

            <circle cx="337" cy="180" r="7"
                    fill="none" stroke="#20B2A6"
                    stroke-width="2"/>

            <path d="M352 180 L375 183"
                  stroke="#A7BCB7" stroke-width="2"/>

            <!-- Briefcase -->

            <rect x="55" y="220" width="90" height="55"
                  rx="8" fill="#172B2E"
                  stroke="#20B2A6" stroke-width="3"/>

            <path d="M80 220 L80 208 Q80 200 90 200
                     L110 200 Q120 200 120 208 L120 220"
                  fill="none" stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M55 242 L145 242"
                  stroke="#20B2A6" stroke-width="2"/>

            <rect x="94" y="236" width="12" height="12"
                  rx="2" fill="#20B2A6"/>

            <!-- Plant -->

            <path d="M390 275 L390 220"
                  stroke="#A7BCB7" stroke-width="3"/>

            <path d="M390 245 Q355 225 365 205
                     Q390 210 390 245"
                  fill="none" stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M390 230 Q420 195 430 215
                     Q420 240 390 230"
                  fill="none" stroke="#20B2A6"
                  stroke-width="3"/>

            <path d="M370 275 L410 275 L405 300
                     L375 300 Z"
                  fill="#20383A" stroke="#20B2A6"
                  stroke-width="2.5"/>

            <!-- Small stars -->

            <path d="M125 85 L130 98 L143 103
                     L130 108 L125 121 L120 108
                     L107 103 L120 98 Z"
                  fill="none" stroke="#20B2A6"
                  stroke-width="2"/>

            <path d="M280 65 L284 75 L294 79
                     L284 83 L280 93 L276 83
                     L266 79 L276 75 Z"
                  fill="#20B2A6" opacity="0.7"/>

            <!-- Career growth arrow -->

            <path d="M75 165 Q115 125 155 145
                     T220 110"
                  fill="none" stroke="#20B2A6"
                  stroke-width="2.5" stroke-dasharray="6 5"/>

            <path d="M205 108 L220 110 L215 125"
                  fill="none" stroke="#20B2A6"
                  stroke-width="2.5"
                  stroke-linecap="round"/>

        </svg>

    </div>
    """)


# ================= GET STARTED SECTION =================

st.html("""
<div class="section-heading">
    Get Started with JobAlert Hub
</div>

<div class="section-subheading">
    Take the first step towards your dream career.
</div>
""")


# ================= SIGNUP AND SIGNIN CARDS =================

left, right = st.columns(2, gap="large")


# SIGN UP CARD

with left:

    with st.container(border=True):

        st.html("""
        <div class="login-card">

            <div class="card-icon">✧</div>

            <h3>New User?</h3>

            <p>
                Create your account and explore exciting
                job opportunities that match your skills.
            </p>

        </div>
        """)

        if st.button("Create Account →", key="signup",
             width="stretch"):
            st.switch_page("pages/signup.py")

# SIGN IN CARD

with right:

    with st.container(border=True):

        st.html("""
        <div class="login-card">

            <div class="card-icon">↗</div>

            <h3>Already Registered?</h3>

            <p>
                Welcome back! Sign in to discover new jobs
                and manage your career opportunities.
            </p>

        </div>
        """)
        if st.button("Sign In →", key="signin",
             width="stretch"):
            st.switch_page("pages/signin.py")


# ================= FOOTER =================

st.html("""
<div class="footer">
    JobAlert Hub &nbsp; | &nbsp;
    Your Career Journey Starts Here
</div>
""")