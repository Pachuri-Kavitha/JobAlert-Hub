from pathlib import Path
import sys

import streamlit as st
from django.core import signing

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def configure(
    page_title,
    sidebar_state="collapsed",
    hide_default_navigation=False,
):
    st.set_page_config(
        page_title=f"JobAlert Hub | {page_title}",
        page_icon="💼",
        layout="wide",
        initial_sidebar_state=sidebar_state,
    )
    if hide_default_navigation:
        st.markdown(
            "<style>[data-testid=\"stSidebarNav\"] { display: none; }</style>",
            unsafe_allow_html=True,
        )
    st.markdown(
        """
        <style>
        .stApp {
            background: radial-gradient(circle at 85% 20%, #1C383A 0%, transparent 35%),
                        linear-gradient(120deg, #101F22, #142B2D 65%, #102326);
            color: #F1F7F5;
        }
        .block-container { max-width: 1350px; padding-top: 1.2rem; padding-bottom: 1rem; }
        #MainMenu, footer, header { visibility: hidden; }
        .ja-header {
            background: rgba(23,43,46,.95); padding: 16px 28px;
            border: 1px solid #365653; border-radius: 12px; margin-bottom: 28px;
            display: flex; justify-content: space-between; align-items: center;
            box-shadow: 0 6px 20px rgba(0,0,0,.15);
        }
        .ja-brand { color: #20B2A6; font-size: 25px; font-weight: 800; letter-spacing: 1px; }
        .ja-tagline { color: #A7BCB7; font-size: 13px; letter-spacing: 1px; }
        .ja-card, [data-testid="stVerticalBlockBorderWrapper"] {
            background: linear-gradient(145deg, #20383A, #172B2E) !important;
            border: 1px solid #365653 !important; border-radius: 17px !important;
            box-shadow: 0 10px 30px rgba(0,0,0,.22);
        }
        div.stButton > button, .stFormSubmitButton button {
            background: linear-gradient(100deg,#159D91,#20B2A6); color: white;
            border: none; border-radius: 9px; min-height: 44px;
            font-size: 15px; font-weight: 700;
        }
        div.stButton > button:hover, .stFormSubmitButton button:hover {
            background: #27C5B7; color: white; box-shadow: 0 5px 18px rgba(32,178,166,.3);
        }
        .stTextInput input, .stTextArea textarea, .stNumberInput input,
        .stDateInput input, .stSelectbox div[data-baseweb="select"] > div {
            background-color: #101F22 !important; color: #F1F7F5 !important;
            border: 1px solid #42615D !important; border-radius: 8px !important;
        }
        .ja-footer { text-align: center; color: #829994; padding: 20px;
                     margin-top: 35px; border-top: 1px solid #365653; font-size: 13px; }
        [data-testid="stSidebar"] {
            background: linear-gradient(180deg, #172B2E, #101F22);
            border-right: 1px solid #365653;
        }
        [data-testid="stSidebar"] button {
            border-radius: 9px;
            text-align: left;
        }
        [data-testid="stSidebar"] button:hover {
            border-color: #20B2A6;
            color: #20B2A6;
        }
        div[data-testid="stPopover"] {
            position: fixed !important;
            right: 24px !important;
            bottom: 24px !important;
            z-index: 1000 !important;
            width: max-content !important;
            max-width: calc(100vw - 24px) !important;
        }
        div[data-testid="stPopover"] button[data-testid="stPopoverButton"] {
            border-radius: 999px !important;
            min-width: 52px !important;
            min-height: 52px !important;
            width: auto !important;
            padding: 0 16px !important;
            background: #159D91 !important;
            color: #FFFFFF !important;
            border: 1px solid #159D91 !important;
            box-shadow: 0 8px 24px rgba(0,0,0,.35);
        }
        @media (max-width: 640px) {
            div[data-testid="stPopover"] {
                right: 12px !important;
                bottom: 12px !important;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
    st.html(
        """
        <div class="ja-header">
            <div class="ja-brand">JobAlert Hub</div>
            <div class="ja-tagline">FIND YOUR PATH. BUILD YOUR FUTURE.</div>
        </div>
        """
    )
    flash = st.session_state.pop("_jobify_flash", None)
    if flash:
        level = flash.get("level", "success")
        message = flash.get("message", "")
        if level == "error":
            st.error(message)
        elif level == "warning":
            st.warning(message)
        else:
            st.success(message)


def set_flash(message, level="success"):
    st.session_state["_jobify_flash"] = {
        "message": str(message),
        "level": level,
    }


def set_auth_token(customer):
    token = signing.dumps(
        {
            "customer_id": customer.pk,
            "username": customer.username,
            "role": customer.role,
        },
        salt="jobify.streamlit.auth",
    )
    st.query_params["jobify_auth"] = token


def restore_auth_from_token():
    if st.session_state.get("authenticated"):
        return
    token = st.query_params.get("jobify_auth")
    if not token:
        return
    if isinstance(token, list):
        token = token[0] if token else None
    if not token:
        return
    try:
        payload = signing.loads(
            token,
            salt="jobify.streamlit.auth",
            max_age=30 * 24 * 60 * 60,
        )
    except signing.BadSignature:
        try:
            del st.query_params["jobify_auth"]
        except Exception:
            pass
        return

    customer_id = payload.get("customer_id")
    from delivery_db import Customer
    customer = Customer.objects.filter(pk=customer_id).first()
    if (
        customer is None
        or customer.username != payload.get("username")
        or customer.role != payload.get("role")
    ):
        try:
            del st.query_params["jobify_auth"]
        except Exception:
            pass
        return
    st.session_state.authenticated = True
    st.session_state.customer_id = customer.pk
    st.session_state.username = customer.username
    st.session_state.role = customer.role


def _set_chat_draft(input_key, prompt):
    st.session_state[input_key] = prompt


def _clear_chat_state():
    for key in list(st.session_state.keys()):
        if key.startswith((
            "jobify_ai_messages_",
            "jobify_ai_draft_",
            "jobify_ai_suggestion_",
        )):
            st.session_state.pop(key, None)
    st.session_state.pop("jobify_ai_identity", None)


def clear_auth_session(clear_signin_fields=True):
    _clear_chat_state()
    for key in (
        "authenticated",
        "customer_id",
        "username",
        "role",
    ):
        st.session_state.pop(key, None)
    try:
        del st.query_params["jobify_auth"]
    except Exception:
        pass
    if clear_signin_fields:
        for key in ("signin_username", "signin_password"):
            st.session_state.pop(key, None)


def _render_chatbot(customer_id, role):
    from delivery.chatbot_service import ChatbotError, answer_question

    messages_key = f"jobify_ai_messages_{customer_id}"
    draft_key = f"jobify_ai_draft_{customer_id}"
    messages = st.session_state.setdefault(messages_key, [])
    if not isinstance(messages, list):
        messages = []
        st.session_state[messages_key] = messages

    suggestions = (
        [
            "How many jobs, job seekers, and applications are there?",
            "Show the latest job postings",
            "Which jobs have the most applications?",
        ]
        if role == "admin"
        else [
            "Show me the latest job opportunities",
            "Find jobs that require Python",
            "Show my applied jobs and dates",
        ]
    )
    welcome = (
        "Welcome, Admin. I can summarize Jobify jobs and application activity."
        if role == "admin"
        else "Welcome, Job Seeker. I can find jobs and review your applications."
    )

    with st.popover(
        "Chat",
        icon=":material/smart_toy:",
        help="Open Jobify AI Assistant",
        type="primary",
        key="jobify_ai_launcher",
    ):
        st.subheader("Jobify AI Assistant")
        st.caption("Local Ollama · read-only Jobify data")

        if st.button(
            "Clear chat",
            key=f"jobify_ai_clear_{customer_id}",
            type="tertiary",
        ):
            messages.clear()
            st.session_state.pop(draft_key, None)
            st.rerun()

        with st.container(height=320, border=True):
            if not messages:
                st.info(welcome)
                st.caption("Try one of these:")
                for index, suggestion in enumerate(suggestions):
                    st.button(
                        suggestion,
                        key=f"jobify_ai_suggestion_{customer_id}_{index}",
                        width="stretch",
                        type="tertiary",
                        on_click=_set_chat_draft,
                        args=(draft_key, suggestion),
                    )

            for message in messages:
                if (
                    not isinstance(message, dict)
                    or message.get("role") not in ("user", "assistant")
                    or not isinstance(message.get("content"), str)
                ):
                    continue
                avatar = (
                    ":material/smart_toy:"
                    if message["role"] == "assistant"
                    else ":material/person:"
                )
                with st.chat_message(message["role"], avatar=avatar):
                    st.markdown(message["content"])

        with st.form(f"jobify_ai_form_{customer_id}", clear_on_submit=True):
            prompt = st.text_input(
                "Message Jobify AI Assistant",
                key=draft_key,
                placeholder="Ask about jobs or applications...",
                label_visibility="collapsed",
                max_chars=1000,
            )
            submitted = st.form_submit_button(
                "Send",
                type="primary",
                width="stretch",
            )

        if submitted:
            if not prompt or not prompt.strip():
                st.warning("Enter a question before sending.")
            else:
                previous_messages = messages[-8:]
                messages.append({"role": "user", "content": prompt.strip()})
                try:
                    with st.spinner("Jobify AI Assistant is thinking..."):
                        answer = answer_question(
                            customer_id,
                            prompt,
                            history=previous_messages,
                        )
                        if not isinstance(answer, str) or not answer.strip():
                            raise ChatbotError(
                                "Jobify AI Assistant returned an empty response. "
                                "Please try again."
                            )
                except ChatbotError as exc:
                    messages.append({"role": "assistant", "content": str(exc)})
                    del messages[:-20]
                    st.rerun()
                else:
                    messages.append({"role": "assistant", "content": answer})
                    del messages[:-20]
                    st.rerun()


def require_auth(role=None):
    if not st.session_state.get("authenticated"):
        restore_auth_from_token()
    if not st.session_state.get("authenticated"):
        clear_auth_session()
        st.switch_page("pages/signin.py")
        st.stop()

    customer_id = st.session_state.get("customer_id")
    if (
        isinstance(customer_id, bool)
        or not isinstance(customer_id, int)
        or customer_id < 1
    ):
        clear_auth_session()
        st.error("Your sign-in session is invalid. Please sign in again.")
        st.switch_page("pages/signin.py")
        st.stop()

    from delivery_db import Customer

    customer = Customer.objects.filter(pk=customer_id).values(
        "username",
        "role",
    ).first()
    if customer is None or customer["role"] not in ("admin", "user"):
        clear_auth_session()
        st.error("Your Jobify account could not be verified. Please sign in again.")
        st.switch_page("pages/signin.py")
        st.stop()

    identity = (customer_id, customer["role"])
    if st.session_state.get("jobify_ai_identity") != identity:
        _clear_chat_state()
        st.session_state.jobify_ai_identity = identity

    st.session_state.role = customer["role"]
    st.session_state.username = customer["username"]
    if role and customer["role"] != role:
        st.error("You do not have access to this page.")
        st.stop()
    _render_chatbot(customer_id, customer["role"])


def logout_button():
    if st.button("Logout", key=f"logout_{id(st)}", width="stretch"):
        clear_auth_session()
        st.switch_page("landingpage.py")
