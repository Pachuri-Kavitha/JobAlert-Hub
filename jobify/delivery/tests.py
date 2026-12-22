import os
import sys
from datetime import timedelta
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import requests
from django.db import connection
from django.utils import timezone
from django.test import Client, TestCase, TransactionTestCase
from django.core.cache import cache
from streamlit.testing.v1 import AppTest

from .chatbot_service import ChatbotError, answer_question, build_chat_context
from .ai_features import (
    analyze_resume,
    generate_roadmap,
    normalize_salary,
    score_answer,
    skill_gap,
)
from .models import (
    AppliedJobs,
    ApplicationReminder,
    ApplicationStatusHistory,
    AssessmentResult,
    CareerRoadmap,
    CandidateProfile,
    CodingAssessment,
    CoverLetter,
    Customer,
    JobApprovalHistory,
    JobComparison,
    JobNotification,
    JobReport,
    MockInterview,
    Notification,
    PortfolioProject,
    ResumeAnalysis,
    SavedJob,
    SkillGapAnalysis,
)


def set_customer_session(client, customer):
    session = client.session
    session["customer_id"] = customer.pk
    session["username"] = customer.username
    session["role"] = customer.role
    session.save()


class ArbeitnowJobsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.customer = Customer.objects.create(
            username="jobseeker",
            password="password",
            email="jobseeker@example.com",
            mobile="1234567890",
            address="Somewhere",
            role="user",
        )
        self.customer.set_password("Unique-test-password-2026!")
        self.customer.save(update_fields=["password"])
        set_customer_session(self.client, self.customer)

    def tearDown(self):
        cache.clear()

    @patch("delivery.views.requests.get")
    def test_dashboard_displays_arbeitnow_jobs(self, mock_get):
        mock_get.return_value.json.return_value = {
            "data": [{
                "title": "Python Engineer",
                "company_name": "Example Co",
                "location": "Berlin",
                "tags": ["Python", "Django"],
                "job_types": ["Full-time"],
                "remote": True,
                "created_at": 1796874919,
                "url": "https://example.com/jobs/python-engineer",
            }]
        }

        response = self.client.get(
            "/job_seeker_home/{}/".format(self.customer.username)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "More Jobs from Arbeitnow (1)")
        self.assertContains(response, "Python Engineer")
        self.assertContains(response, "https://example.com/jobs/python-engineer")
        self.assertContains(response, "Dec 10, 2026")
        mock_get.assert_called_once_with(
            "https://arbeitnow.com/api/job-board-api",
            timeout=5,
        )

    @patch("delivery.views.requests.get", side_effect=requests.Timeout)
    def test_dashboard_shows_notice_when_arbeitnow_is_unavailable(self, mock_get):
        response = self.client.get(
            "/job_seeker_home/{}/".format(self.customer.username)
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Arbeitnow listings are temporarily unavailable.")

    @patch("delivery.views._get_arbeitnow_jobs", return_value=[])
    def test_dashboard_searches_current_jobs_and_excludes_expired_or_closed(
        self,
        _mock_arbeitnow,
    ):
        today = timezone.localdate()
        JobNotification.objects.create(
            job_title="Wipro Python Developer",
            company_name="Wipro",
            job_description="Python and SQL",
            job_role="Developer",
            required_skills="Python, Django, SQL",
            experience_required="2 years",
            job_location="Bangalore",
            employment_type="Full-Time",
            salary_package="Competitive",
            application_deadline=today + timedelta(days=30),
            job_status="Active",
        )
        for title, status, deadline in (
            ("Expired Python Role", "Active", today - timedelta(days=1)),
            ("Closed Python Role", "Closed", today + timedelta(days=30)),
        ):
            JobNotification.objects.create(
                job_title=title,
                company_name="Example",
                job_description="Python and SQL",
                job_role="Developer",
                required_skills="Python, SQL",
                experience_required="2 years",
                job_location="Bangalore",
                employment_type="Full-Time",
                salary_package="Competitive",
                application_deadline=deadline,
                job_status=status,
            )

        response = self.client.get(
            f"/job_seeker_home/{self.customer.username}/",
            {"q": "Python", "skills": "SQL", "location": "Bangalore"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Wipro Python Developer")
        self.assertNotContains(response, "Expired Python Role")
        self.assertNotContains(response, "Closed Python Role")


class ChatbotServiceTests(TestCase):
    def setUp(self):
        self.admin = Customer.objects.create(
            username="chatadmin",
            password="admin-password-must-not-leak",
            email="admin@example.com",
            mobile="1111111111",
            address="Admin address",
            role="admin",
        )
        self.job_seeker = Customer.objects.create(
            username="chatseeker",
            password="seeker-password-must-not-leak",
            email="seeker@example.com",
            mobile="2222222222",
            address="Seeker address",
            role="user",
        )
        self.other_seeker = Customer.objects.create(
            username="otherseeker",
            password="other-password-must-not-leak",
            email="other@example.com",
            mobile="3333333333",
            address="Other address",
            role="user",
        )
        self.python_job = self._create_job("Python Engineer", "Python, Django")
        self.react_job = self._create_job("React Developer", "React, JavaScript")
        AppliedJobs.objects.create(customer=self.job_seeker, job=self.python_job)
        AppliedJobs.objects.create(customer=self.other_seeker, job=self.react_job)
        AppliedJobs.objects.create(customer=self.other_seeker, job=self.python_job)

    @staticmethod
    def _create_job(
        title,
        skills,
        experience="2 years",
        deadline=None,
        status="Active",
        company="Example Company",
        role=None,
        location="Remote",
        description=None,
    ):
        return JobNotification.objects.create(
            job_title=title,
            company_name=company,
            job_description=description or f"Role requirements include {skills}.",
            job_role=role or title,
            required_skills=skills,
            experience_required=experience,
            job_location=location,
            employment_type="Full-Time",
            salary_package="Competitive",
            application_deadline=deadline,
            job_status=status,
        )

    def test_admin_context_contains_live_aggregates_without_personal_data(self):
        context = build_chat_context(self.admin.id, "Show Python jobs and statistics")

        self.assertEqual(context["role"], "admin")
        self.assertEqual(
            context["facts"]["statistics"],
            {
                "posted_jobs": 2,
                "registered_job_seekers": 2,
                "applications_received": 3,
            },
        )
        self.assertEqual(context["facts"]["latest_jobs_returned"], 2)
        self.assertEqual(context["facts"]["matching_jobs_total"], 1)
        self.assertEqual(context["facts"]["matching_jobs"][0]["title"], "Python Engineer")
        self.assertEqual(context["facts"]["matching_jobs"][0]["applications"], 2)
        self.assertEqual(
            context["facts"]["most_applied_jobs"][0]["title"],
            "Python Engineer",
        )
        self.assertIn(
            "Applied: 3",
            context["facts"]["application_status_tracking"],
        )
        serialized_context = str(context)
        self.assertNotIn("admin-password-must-not-leak", serialized_context)
        self.assertNotIn("seeker@example.com", serialized_context)

    def test_job_seeker_context_only_contains_their_own_application_history(self):
        context = build_chat_context(
            self.job_seeker.id,
            "Show my applications",
        )

        self.assertEqual(context["role"], "user")
        self.assertNotIn("statistics", context["facts"])
        self.assertEqual(
            [application["job_title"] for application in context["facts"]["my_applications"]],
            ["Python Engineer"],
        )
        self.assertNotIn("otherseeker", str(context["facts"]))
        self.assertNotIn("other-password-must-not-leak", str(context["facts"]))

        matching_context = build_chat_context(
            self.job_seeker.id,
            "Have I applied for Python Engineer?",
        )
        self.assertEqual(
            [
                application["job_title"]
                for application in matching_context["facts"]["matching_my_applications"]
            ],
            ["Python Engineer"],
        )

        other_applicant_context = build_chat_context(
            self.job_seeker.id,
            "Have I applied for React Developer?",
        )
        self.assertEqual(
            other_applicant_context["facts"]["matching_my_applications"],
            [],
        )

    def test_active_search_latest_and_fresher_recommendations_share_open_jobs(self):
        today = timezone.localdate()
        expired = self._create_job(
            "Python Expired Fresher",
            "Python",
            experience="0 years",
            deadline=today - timedelta(days=1),
        )
        self._create_job(
            "Python Closed Fresher",
            "Python",
            experience="Freshers welcome",
            deadline=today + timedelta(days=5),
            status="Closed",
        )

        search_context = build_chat_context(
            self.job_seeker.id,
            "Find Python jobs",
        )["facts"]
        fresher_context = build_chat_context(
            self.job_seeker.id,
            "Recommend Python jobs for a fresher",
        )["facts"]
        latest_titles = {
            job["title"] for job in search_context["latest_active_jobs"]
        }

        self.assertNotIn(expired.job_title, latest_titles)
        self.assertNotIn(
            expired.job_title,
            [job["title"] for job in search_context["matching_active_jobs"]],
        )
        self.assertNotIn(
            "Python Closed Fresher",
            latest_titles,
        )
        self.assertNotIn(
            "Python Closed Fresher",
            [job["title"] for job in fresher_context["fresher_recommendations"]],
        )
        self.assertEqual(
            fresher_context["fresher_excluded_for_expired_deadline_total"],
            1,
        )
        answer = answer_question(
            self.job_seeker.id,
            "Recommend Python jobs for a fresher",
        )
        self.assertIn("Python Expired Fresher", answer)
        self.assertIn("application deadline passed", answer)
        self.assertIn(
            self.python_job.job_title,
            [job["title"] for job in search_context["matching_active_jobs"]],
        )

    def test_general_active_listing_returns_all_open_jobs_without_keywords(self):
        today = timezone.localdate()
        wipro_job = self._create_job(
            "Python Developer",
            "Python, SQL",
            experience="2 years",
            deadline=today + timedelta(days=30),
            company="Wipro",
        )
        expired_job = self._create_job(
            "Expired Python Developer",
            "Python",
            experience="0 years",
            deadline=today - timedelta(days=1),
        )
        additional_jobs = [
            self._create_job(
                f"Open Listing {index}",
                "General",
                deadline=today + timedelta(days=10),
            )
            for index in range(7)
        ]

        context = build_chat_context(
            self.job_seeker.id,
            "Show me all active jobs",
        )["facts"]
        answer = answer_question(
            self.job_seeker.id,
            "Show me all active jobs",
        )
        listed_titles = {
            job["title"] for job in context["matching_active_jobs"]
        }

        self.assertTrue(context["general_active_listing_request"])
        self.assertIn(wipro_job.job_title, listed_titles)
        self.assertNotIn(expired_job.job_title, listed_titles)
        self.assertEqual(len(listed_titles), context["matching_active_jobs_total"])
        self.assertGreater(len(listed_titles), 6)
        self.assertIn("Python Developer at Wipro", answer)
        self.assertIn("All open active Jobify listings", answer)
        self.assertTrue(all(job.job_title in answer for job in additional_jobs))
        self.assertNotIn(expired_job.job_title, answer)

    def test_general_listing_phrasings_do_not_become_keyword_searches(self):
        prompts = (
            "Show me all active jobs",
            "List all open jobs",
            "What jobs are available?",
            "Display every active job",
        )
        for prompt in prompts:
            with self.subTest(prompt=prompt):
                facts = build_chat_context(
                    self.job_seeker.id,
                    prompt,
                )["facts"]
                self.assertTrue(facts["general_active_listing_request"])
                self.assertEqual(
                    facts["matching_active_jobs_total"],
                    facts["latest_active_jobs_total"],
                )
                self.assertEqual(
                    len(facts["matching_active_jobs"]),
                    facts["matching_active_jobs_total"],
                )

    def test_active_keyword_search_filters_and_excludes_expired_jobs(self):
        today = timezone.localdate()
        self._create_job(
            "Python Expired Role",
            "Python",
            deadline=today - timedelta(days=1),
        )

        context = build_chat_context(
            self.job_seeker.id,
            "Show me active Python jobs",
        )["facts"]
        titles = [job["title"] for job in context["matching_active_jobs"]]

        self.assertFalse(context["general_active_listing_request"])
        self.assertIn("Python Engineer", titles)
        self.assertNotIn("React Developer", titles)
        self.assertNotIn("Python Expired Role", titles)

    def test_general_active_listing_reports_when_no_open_jobs_exist(self):
        JobNotification.objects.all().update(job_status="Closed")

        answer = answer_question(
            self.job_seeker.id,
            "Show me all active jobs",
        )

        self.assertEqual(
            answer,
            "There are no open active job listings in Jobify right now.",
        )

    def test_fresher_recommendations_require_zero_years_or_explicit_acceptance(self):
        today = timezone.localdate()
        expected = {
            "Python Zero Years",
            "Python Freshers Welcome",
        }
        for title, experience in (
            ("Python Zero Years", "0 years"),
            ("Python Freshers Welcome", "Freshers welcome"),
            ("Python One Plus", "1+ years"),
            ("Python Two Years", "2 years"),
            ("Python Three Years", "3 years"),
            ("Python One To Three Years", "1 -  3 years"),
            ("Python Freshers But Experienced", "1+ years; freshers may apply"),
        ):
            self._create_job(
                title,
                "Python",
                experience=experience,
                deadline=today + timedelta(days=5),
            )

        facts = build_chat_context(
            self.job_seeker.id,
            "Recommend Python jobs for freshers",
        )["facts"]

        self.assertEqual(
            {job["title"] for job in facts["fresher_recommendations"]},
            expected,
        )
        excluded_titles = {
            job["title"] for job in facts["fresher_excluded_for_experience"]
        }
        self.assertTrue({
            "Python One Plus",
            "Python Two Years",
            "Python Three Years",
            "Python One To Three Years",
            "Python Freshers But Experienced",
        }.issubset(excluded_titles))
        answer = answer_question(
            self.job_seeker.id,
            "Recommend Python jobs for freshers",
        )
        self.assertIn("Python Zero Years", answer)
        self.assertIn("Python One Plus", answer)
        self.assertIn("Not recommended", answer)
        self.assertIn("require experience above 0 years", answer)

    def test_generic_fresher_recommendation_does_not_require_a_search_keyword(self):
        self._create_job(
            "Junior Web Assistant",
            "HTML, CSS",
            experience="0 years",
            deadline=timezone.localdate() + timedelta(days=5),
        )

        answer = answer_question(
            self.job_seeker.id,
            "Recommend jobs for freshers",
        )

        self.assertIn("Found 1 open job(s) suitable for freshers", answer)
        self.assertIn("Junior Web Assistant", answer)
        self.assertIn("minimum experience requirement is 0 years", answer)

        active_answer = answer_question(
            self.job_seeker.id,
            "Find currently active jobs",
        )
        self.assertIn("Junior Web Assistant", active_answer)
        alternate_active_answer = answer_question(
            self.job_seeker.id,
            "Do you have any active jobs?",
        )
        self.assertIn("Junior Web Assistant", alternate_active_answer)

    def test_job_search_examples_route_to_their_database_records(self):
        today = timezone.localdate()
        self._create_job(
            "Bangalore Django Developer",
            "Django, Python",
            deadline=today + timedelta(days=14),
            company="Wipro",
        )
        expected_matches = {
            "Show me all active jobs": {"Python Engineer", "React Developer", "Bangalore Django Developer"},
            "Show me the latest job opportunities": {"Python Engineer", "React Developer", "Bangalore Django Developer"},
            "Find jobs that require Python": {"Python Engineer", "Bangalore Django Developer"},
            "Show me active Python jobs": {"Python Engineer", "Bangalore Django Developer"},
            "Find Django developer jobs": {"Bangalore Django Developer"},
            "Are there any jobs in Bangalore?": {"Bangalore Django Developer"},
            "Find jobs at Wipro": {"Bangalore Django Developer"},
        }
        all_job_titles = {
            "Python Engineer",
            "React Developer",
            "Bangalore Django Developer",
        }

        for question, expected_titles in expected_matches.items():
            with self.subTest(question=question):
                answer = answer_question(self.job_seeker.id, question)
                returned_titles = {
                    title for title in all_job_titles
                    if title in answer
                }
                self.assertEqual(returned_titles, expected_titles)

        latest_facts = build_chat_context(
            self.job_seeker.id,
            "Show me the latest job opportunities",
        )["facts"]
        self.assertEqual(
            latest_facts["latest_active_jobs"][0]["title"],
            "Bangalore Django Developer",
        )

    def test_wipro_skill_search_uses_comma_separated_skills_and_open_jobs(self):
        today = timezone.localdate()
        expired_job = self._create_job(
            "Expired Python Developer",
            "Python, Django, SQL",
            deadline=today - timedelta(days=1),
            company="Wipro",
            location="Bangalore",
        )
        false_match = self._create_job(
            "Pythonista Analyst",
            "Pythonista, Pandas",
            deadline=today + timedelta(days=30),
        )
        wipro_job = self._create_job(
            "Python Developer",
            "Python, Django, SQL",
            experience="2 years",
            deadline=today + timedelta(days=30),
            company="Wipro",
            role="Backend Developer",
            location="Bangalore",
            description="Looking for Python developers with Django knowledge.",
        )

        for question in (
            "Find jobs that require Python",
            "Show me active Python jobs",
            "Find Django developer jobs",
        ):
            with self.subTest(question=question):
                answer = answer_question(self.job_seeker.id, question)
                self.assertIn("Python Developer at Wipro", answer)
                self.assertIn("Skills: Python, Django, SQL", answer)
                self.assertNotIn(expired_job.job_title, answer)
                self.assertNotIn(false_match.job_title, answer)

        latest = build_chat_context(
            self.job_seeker.id,
            "Show me the latest job opportunities",
        )["facts"]["latest_active_jobs"]
        self.assertEqual(latest[0]["title"], wipro_job.job_title)
        self.assertEqual(latest[0]["company"], "Wipro")

        fresher_answer = answer_question(
            self.job_seeker.id,
            "Recommend Python jobs suitable for a fresher",
        )
        self.assertIn("Not recommended", fresher_answer)
        self.assertIn("Python Developer at Wipro", fresher_answer)
        self.assertIn("requires 2 years", fresher_answer)

    def test_fresher_recommendations_match_all_explicit_skills(self):
        today = timezone.localdate()
        python_sql = self._create_job(
            "Junior Python SQL Developer",
            "Python, SQL",
            experience="0 years",
            deadline=today + timedelta(days=7),
        )
        python_only = self._create_job(
            "Junior Python Developer",
            "Python",
            experience="Freshers welcome",
            deadline=today + timedelta(days=7),
        )
        wipro_experienced = self._create_job(
            "Python SQL Engineer",
            "Python, SQL",
            experience="2 years",
            deadline=today + timedelta(days=7),
            company="Wipro",
        )

        answer = answer_question(
            self.job_seeker.id,
            "Recommend jobs suitable for a fresher with Python and SQL skills",
        )

        self.assertIn(python_sql.job_title, answer)
        self.assertNotIn(python_only.job_title, answer)
        self.assertIn(wipro_experienced.job_title, answer)
        self.assertIn("Not recommended", answer)
        self.assertIn("requires 2 years", answer)

    def test_entry_level_and_zero_year_queries_use_fresher_rules(self):
        today = timezone.localdate()
        fresher_job = self._create_job(
            "Entry Python Developer",
            "Python",
            experience="0 years",
            deadline=today + timedelta(days=7),
        )

        entry_answer = answer_question(
            self.job_seeker.id,
            "Find entry-level Python developer jobs",
        )
        zero_year_answer = answer_question(
            self.job_seeker.id,
            "Show me jobs requiring zero years of experience",
        )

        self.assertIn(fresher_job.job_title, entry_answer)
        self.assertIn(fresher_job.job_title, zero_year_answer)
        entry_facts = build_chat_context(
            self.job_seeker.id,
            "Find entry-level Python developer jobs",
        )["facts"]
        self.assertNotIn(
            self.python_job.job_title,
            [job["title"] for job in entry_facts["fresher_recommendations"]],
        )

    def test_interview_and_technical_questions_route_to_ollama_before_job_search(self):
        questions = (
            "Give me 5 Python interview questions for freshers.",
            "Give me 5 SQL interview questions with answers.",
            "Explain Python OOP concepts with examples.",
            "Give me Django interview questions.",
            "Start a Python mock interview.",
            "Explain the difference between list and tuple.",
            "Explain INNER JOIN and LEFT JOIN.",
            "How can a fresher learn Python?",
        )
        five_questions = "\n".join(
            f"{number}. Question {number} with a concise answer."
            for number in range(1, 6)
        )

        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            for question in questions:
                with self.subTest(question=question):
                    content = (
                        "Question: What is a Python list?\n\n"
                        "Please answer when you're ready."
                        if "mock interview" in question.casefold()
                        else five_questions
                    )
                    session.post.return_value.json.return_value = {
                        "message": {"content": content}
                    }
                    answer = answer_question(self.job_seeker.id, question)
                    self.assertEqual(answer, content)

        self.assertEqual(session.post.call_count, len(questions))
        for call in session.post.call_args_list:
            sent_messages = call.kwargs["json"]["messages"]
            self.assertEqual(sent_messages[-1]["role"], "user")
            self.assertNotIn("Python Engineer at Example Company", str(sent_messages))
            self.assertNotIn("applications received", str(sent_messages))

    def test_model_must_return_exactly_the_requested_number_of_questions(self):
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.return_value = {
                "message": {"content": "1. First question\n2. Second question"}
            }

            with self.assertRaisesRegex(ChatbotError, "exactly 5 numbered questions"):
                answer_question(
                    self.job_seeker.id,
                    "Give me 5 Python interview questions for freshers",
                )

    def test_mock_interview_requests_one_question_and_waits_for_the_answer(self):
        interview_question = (
            "Question: What is a Python list?\n\n"
            "Please answer when you're ready."
        )
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.return_value = {
                "message": {"content": interview_question}
            }

            answer = answer_question(
                self.job_seeker.id,
                "Start a Python mock interview",
            )

        self.assertEqual(answer, interview_question)
        prompt = session.post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertIn("exactly one relevant interview question", prompt)
        self.assertNotIn("Python Developer at Example Company", prompt)

    def test_mock_interview_rejects_multiple_questions(self):
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.return_value = {
                "message": {
                    "content": "Question one? Question two? Please answer."
                }
            }

            with self.assertRaisesRegex(ChatbotError, "exactly one question"):
                answer_question(
                    self.job_seeker.id,
                    "Start a Python mock interview",
                )

    def test_ollama_rejects_empty_or_malformed_responses(self):
        invalid_payloads = (
            {},
            {"message": {"content": "   "}},
            {"message": "unexpected"},
            {"message": {"content": "Example:\n```python\nprint('unfinished')"}},
            {"error": "model not found"},
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                with patch(
                    "delivery.chatbot_service.requests.Session"
                ) as session_class:
                    session = session_class.return_value
                    session.__enter__.return_value = session
                    session.post.return_value.json.return_value = payload

                    with self.assertRaises(ChatbotError):
                        answer_question(
                            self.job_seeker.id,
                            "Explain Python OOP concepts with examples",
                        )

        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.side_effect = ValueError(
                "Malformed JSON"
            )

            with self.assertRaisesRegex(ChatbotError, "invalid response"):
                answer_question(
                    self.job_seeker.id,
                    "Explain Python OOP concepts with examples",
                )

    def test_requested_sql_answers_and_oop_examples_are_returned(self):
        sql_answer = (
            "1. What does SELECT do?\nAnswer: It retrieves rows from a table.\n"
            "2. What is a primary key?\nAnswer: It uniquely identifies a row.\n"
            "3. What does WHERE do?\nAnswer: It filters rows.\n"
            "4. What is a join?\nAnswer: It combines related rows.\n"
            "5. What does COUNT do?\nAnswer: It counts rows."
        )
        oop_answer = (
            "Encapsulation bundles data and behavior. Example: "
            "`class Dog: def bark(self): return 'woof'`."
        )
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session

            session.post.return_value.json.return_value = {
                "message": {"content": sql_answer}
            }
            returned_sql = answer_question(
                self.job_seeker.id,
                "Give me 5 SQL interview questions with answers",
            )
            sql_prompt = session.post.call_args.kwargs["json"]["messages"][0][
                "content"
            ]

            session.post.return_value.json.return_value = {
                "message": {"content": oop_answer}
            }
            returned_oop = answer_question(
                self.job_seeker.id,
                "Explain Python OOP concepts with examples",
            )
            oop_prompt = session.post.call_args.kwargs["json"]["messages"][0][
                "content"
            ]
            oop_token_limit = session.post.call_args.kwargs["json"]["options"][
                "num_predict"
            ]

        self.assertEqual(returned_sql, sql_answer)
        self.assertIn("Include a concise answer", sql_prompt)
        self.assertEqual(returned_oop, oop_answer)
        self.assertIn("Include a concrete example", oop_prompt)
        self.assertGreater(oop_token_limit, 320)

    def test_interview_history_is_kept_separate_from_job_search_history(self):
        history = [
            {"role": "user", "content": "Find Python jobs"},
            {
                "role": "assistant",
                "content": "Python Engineer at Example Company",
            },
            {
                "role": "user",
                "content": "Give me Python interview questions",
            },
            {"role": "assistant", "content": "1. What is Python?"},
        ]
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.return_value = {
                "message": {"content": "1. What is a Python variable?"}
            }

            answer_question(
                self.job_seeker.id,
                "Give me more Python interview questions",
                history=history,
            )

        sent_messages = session.post.call_args.kwargs["json"]["messages"]
        self.assertNotIn("Python Engineer at Example Company", str(sent_messages))
        self.assertIn("What is Python?", str(sent_messages))

    def test_mock_interview_follow_up_keeps_only_technical_conversation(self):
        history = [
            {"role": "user", "content": "Start a Python mock interview"},
            {"role": "assistant", "content": "Question 1: What is a list?"},
            {"role": "user", "content": "My answer is a mutable sequence."},
            {"role": "assistant", "content": "Correct; lists are mutable."},
        ]
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.return_value = {
                "message": {"content": "Question 2: What is a tuple?"}
            }

            answer_question(
                self.job_seeker.id,
                "Ask me the next question",
                history=history,
            )

        sent_messages = session.post.call_args.kwargs["json"]["messages"]
        self.assertIn("What is a list?", str(sent_messages))
        self.assertIn("lists are mutable", str(sent_messages))
        self.assertNotIn("Python Engineer", str(sent_messages))

    def test_follow_up_resolves_company_and_multiple_job_references(self):
        wipro_python = self._create_job(
            "Wipro Python Developer",
            "Python",
            company="Wipro",
        )
        wipro_sql = self._create_job(
            "Wipro SQL Analyst",
            "SQL",
            company="Wipro",
        )
        self._create_job("Other Company Engineer", "Go", company="Other Company")
        history = [
            {"role": "user", "content": "Find jobs at Wipro"},
            {
                "role": "assistant",
                "content": (
                    "Wipro Python Developer at Wipro; Wipro SQL Analyst at Wipro."
                ),
            },
        ]

        company_context = build_chat_context(
            self.job_seeker.id,
            "What roles are available at that company?",
            history=history,
        )["facts"]
        multiple_context = build_chat_context(
            self.job_seeker.id,
            "Tell me about those jobs",
            history=history,
        )["facts"]

        self.assertEqual(
            {job["title"] for job in company_context["matching_active_jobs"]},
            {wipro_python.job_title, wipro_sql.job_title},
        )
        self.assertEqual(
            {job["title"] for job in multiple_context["matching_active_jobs"]},
            {wipro_python.job_title, wipro_sql.job_title},
        )

    def test_follow_up_does_not_reuse_job_context_after_interview_turn(self):
        history = [
            {"role": "user", "content": "Find Python jobs"},
            {
                "role": "assistant",
                "content": "Python Engineer at Example Company",
            },
            {
                "role": "user",
                "content": "Explain Python OOP concepts",
            },
            {"role": "assistant", "content": "General Python explanation."},
        ]

        context = build_chat_context(
            self.job_seeker.id,
            "What skills are required for this job?",
            history=history,
        )

        self.assertEqual(context["facts"]["matching_active_jobs"], [])
        self.assertEqual(context["facts"]["matching_active_jobs_total"], 0)
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            answer = answer_question(
                self.job_seeker.id,
                "What skills are required for this job?",
                history=history,
            )
        self.assertIn("No open active job matched", answer)
        session_class.assert_not_called()

    def test_unknown_question_does_not_fall_back_to_job_recommendations_or_ollama(self):
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            answer = answer_question(
                self.job_seeker.id,
                "Tell me about something unrelated",
            )

        self.assertIn("couldn't verify an answer", answer)
        session_class.assert_not_called()

    def test_saved_jobs_and_application_decision_counts_are_scoped_and_factual(self):
        SavedJob.objects.create(
            customer=self.job_seeker,
            job=self.react_job,
        )
        SavedJob.objects.create(
            customer=self.other_seeker,
            job=self.python_job,
        )

        saved_answer = answer_question(
            self.job_seeker.id,
            "Show my saved jobs",
        )
        user_pending_answer = answer_question(
            self.job_seeker.id,
            "How many applications are pending?",
        )
        user_rejected_answer = answer_question(
            self.job_seeker.id,
            "How many candidates were rejected?",
        )
        admin_rejected_answer = answer_question(
            self.admin.id,
            "How many candidates were rejected?",
        )
        user_details_answer = answer_question(
            self.job_seeker.id,
            "Show me all users and their application details",
        )
        admin_details_answer = answer_question(
            self.admin.id,
            "Show me all users and their application details",
        )

        self.assertIn("React Developer", saved_answer)
        self.assertNotIn("Python Engineer", saved_answer)
        self.assertIn("restricted to Admin", user_pending_answer)
        self.assertIn("restricted to Admin", user_rejected_answer)
        self.assertIn("Rejected: 0", admin_rejected_answer)
        self.assertIn("Only Admin accounts", user_details_answer)
        self.assertNotIn("jobseeker@example.com", user_details_answer)
        self.assertIn("does not disclose individual users", admin_details_answer)

    def test_saved_job_lookup_is_scoped_and_empty_state_is_clear(self):
        SavedJob.objects.create(
            customer=self.other_seeker,
            job=self.react_job,
        )

        empty_answer = answer_question(
            self.job_seeker.id,
            "Show my saved jobs",
        )
        SavedJob.objects.create(
            customer=self.job_seeker,
            job=self.python_job,
        )
        answer = answer_question(self.job_seeker.id, "Show my saved jobs")

        self.assertIn("Python Engineer", answer)
        self.assertIn("Skills: Python, Django", answer)
        self.assertIn("Application deadline: not specified", answer)
        self.assertNotIn("React Developer", answer)
        self.assertEqual(
            empty_answer,
            "You have no saved jobs recorded in Jobify.",
        )

    def test_application_history_and_status_use_only_the_signed_in_users_records(self):
        history_answer = answer_question(
            self.job_seeker.id,
            "Show my application history",
        )
        count_answer = answer_question(
            self.job_seeker.id,
            "How many jobs have I applied for?",
        )
        status_answer = answer_question(
            self.job_seeker.id,
            "What is the status of my applications?",
        )

        self.assertIn("1 application(s)", history_answer)
        self.assertIn("Python Engineer", history_answer)
        self.assertNotIn("React Developer", history_answer)
        self.assertEqual(count_answer, "You have applied to 1 job(s) in Jobify.")
        self.assertIn("Python Engineer", status_answer)
        self.assertIn("Current status: Applied", status_answer)

    def test_regular_users_cannot_access_admin_statistics(self):
        answer = answer_question(
            self.job_seeker.id,
            "How many users have registered?",
        )

        self.assertIn("only available to Admin accounts", answer)
        self.assertNotIn("registered job seekers", answer)


    def test_follow_up_resolves_job_from_recent_conversation(self):
        history = [
            {"role": "user", "content": "Show Python Engineer"},
            {
                "role": "assistant",
                "content": "The Python Engineer job at Example Company requires Python, Django.",
            },
        ]

        context = build_chat_context(
            self.job_seeker.id,
            "Have I applied for this job?",
            history=history,
        )

        self.assertEqual(
            context["facts"]["matching_active_jobs"][0]["title"],
            "Python Engineer",
        )
        self.assertTrue(context["facts"]["contextual_job_applied"])

        fresher_follow_up = build_chat_context(
            self.job_seeker.id,
            "Is this job suitable for a fresher?",
            history=history,
        )["facts"]
        self.assertEqual(
            [
                job["title"]
                for job in fresher_follow_up["fresher_excluded_for_experience"]
            ],
            ["Python Engineer"],
        )

        with patch("delivery.chatbot_service.requests.Session") as session_class:
            answer = answer_question(
                self.job_seeker.id,
                "Have I applied for this job?",
                history=history,
            )
        self.assertIn("You have applied for Python Engineer", answer)
        session_class.assert_not_called()

    def test_explicit_job_application_question_is_personal_and_reports_status(self):
        applied_answer = answer_question(
            self.job_seeker.id,
            "Have I already applied for Python Engineer?",
        )
        not_applied_answer = answer_question(
            self.job_seeker.id,
            "Have I already applied for React Developer?",
        )
        status_answer = answer_question(
            self.job_seeker.id,
            "What is my application status?",
        )

        self.assertIn("You have applied for Python Engineer", applied_answer)
        self.assertIn("You have not applied for React Developer", not_applied_answer)
        self.assertIn("submitted on", status_answer)
        self.assertIn("Current status: Applied", status_answer)

    def test_user_application_count_is_personal_and_zero_is_not_unavailable(self):
        zero_application_user = Customer.objects.create(
            username="noapps",
            password="password",
            email="noapps@example.com",
            mobile="4444444444",
            address="Somewhere else",
            role="user",
        )

        with patch("delivery.chatbot_service.requests.Session") as session_class:
            answer = answer_question(
                self.job_seeker.id,
                "How many applications have I submitted?",
            )
            zero_answer = answer_question(
                zero_application_user.id,
                "How many jobs have I applied to?",
            )
            zero_status_answer = answer_question(
                zero_application_user.id,
                "What is my application status?",
            )
            restricted_answer = answer_question(
                self.job_seeker.id,
                "How many applications have all users submitted?",
            )

        self.assertEqual(answer, "You have applied to 1 job(s) in Jobify.")
        self.assertEqual(
            zero_answer,
            "You have no job applications recorded in Jobify.",
        )
        self.assertIn("no applications recorded", zero_status_answer)
        self.assertIn("no application status to report", zero_status_answer)
        self.assertIn("only available to Admin", restricted_answer)
        self.assertNotIn("3 applications received", restricted_answer)
        session_class.assert_not_called()

    def test_database_statistics_are_rendered_from_verified_python_values(self):
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            answer = answer_question(
                self.admin.id,
                "How many jobs, job seekers, and applications are there?",
            )

        self.assertIn("2 jobs posted", answer)
        self.assertIn("2 registered job seekers", answer)
        self.assertIn("3 applications received", answer)
        session_class.assert_not_called()

    def test_admin_per_job_application_count_is_not_replaced_by_global_statistics(self):
        answer = answer_question(
            self.admin.id,
            "How many applications are there for Python Engineer?",
        )

        self.assertIn("Python Engineer", answer)
        self.assertIn("Applications: 2", answer)
        self.assertNotIn("3 applications received", answer)

    def test_admin_recent_application_summary_uses_records_without_applicant_details(self):
        answer = answer_question(
            self.admin.id,
            "Show a summary of recent job applications",
        )

        self.assertIn("3 total", answer)
        self.assertIn("Python Engineer", answer)
        self.assertIn("React Developer", answer)
        self.assertNotIn("chatseeker", answer)
        self.assertNotIn("seeker@example.com", answer)

    def test_answer_uses_local_ollama_and_verified_context(self):
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.return_value.json.return_value = {
                "message": {"content": "Here are general interview tips."}
            }
            with patch.dict(os.environ, {
                "JOBIFY_OLLAMA_URL": "http://127.0.0.1:11434",
                "JOBIFY_OLLAMA_MODEL": "qwen2.5:3b",
            }):
                answer = answer_question(
                    self.job_seeker.id,
                    "Give me general interview preparation tips for a Python Engineer",
                    history=[{"role": "user", "content": "Hello"}],
                )

        self.assertEqual(answer, "Here are general interview tips.")
        session.post.assert_called_once()
        self.assertEqual(
            session.post.call_args.args[0],
            "http://127.0.0.1:11434/api/chat",
        )
        sent_data = session.post.call_args.kwargs["json"]
        self.assertEqual(sent_data["model"], "qwen2.5:3b")
        self.assertNotIn("seeker-password-must-not-leak", str(sent_data))
        self.assertFalse(session.trust_env)
        session.post.return_value.raise_for_status.assert_called_once()

    def test_ollama_connection_error_is_reported_as_chatbot_error(self):
        with patch("delivery.chatbot_service.requests.Session") as session_class:
            session = session_class.return_value
            session.__enter__.return_value = session
            session.post.side_effect = requests.Timeout
            with self.assertRaisesRegex(ChatbotError, "could not reach local Ollama"):
                answer_question(
                    self.job_seeker.id,
                    "Give me interview preparation tips",
                )

    def test_external_ollama_url_is_rejected(self):
        with patch.dict(os.environ, {
            "JOBIFY_OLLAMA_URL": "https://example.com",
        }), patch("delivery.chatbot_service.requests.Session") as session_class:
            with self.assertRaisesRegex(ChatbotError, "localhost Ollama"):
                answer_question(
                    self.job_seeker.id,
                    "Give me interview preparation tips",
                )
        session_class.assert_not_called()

    def test_public_django_signup_cannot_create_an_admin(self):
        response = self.client.post("/signup/", {
            "username": "newsignup",
            "password": "signup-password",
            "email": "new@example.com",
            "mobile": "4444444444",
            "address": "New address",
            "role": "admin",
        })

        self.assertEqual(response.status_code, 302)
        customer = Customer.objects.get(username="newsignup")
        self.assertEqual(customer.role, "user")
        self.assertTrue(customer.check_password("signup-password"))
        self.assertNotEqual(customer.password, "signup-password")


class DjangoAccountSecurityTests(TestCase):
    def test_password_migration_preserves_account_and_hashes_legacy_password(self):
        customer = Customer.objects.create(
            username="legacycustomer",
            password="legacy-password-value",
            email="legacy@example.com",
            mobile="9999999999",
            address="Private address",
            role="user",
        )
        migration = import_module(
            "delivery.migrations.0004_hash_customer_passwords"
        )
        historical_apps = SimpleNamespace(
            get_model=lambda app_label, model_name: Customer
        )
        migration.hash_existing_passwords(
            historical_apps,
            SimpleNamespace(connection=connection),
        )

        customer.refresh_from_db()
        self.assertTrue(customer.check_password("legacy-password-value"))
        self.assertNotEqual(customer.password, "legacy-password-value")
        self.assertEqual(Customer.objects.filter(pk=customer.pk).count(), 1)

    def test_django_signup_and_signin_use_hashed_passwords(self):
        password = "Unique-new-account-password-2026!"
        response = self.client.post("/signup/", {
            "username": "hashedsignup",
            "password": password,
            "email": "hashed@example.com",
            "mobile": "7777777777",
            "address": "Somewhere",
            "role": "admin",
        })

        self.assertRedirects(response, "/open_signin/")
        customer = Customer.objects.get(username="hashedsignup")
        self.assertEqual(customer.role, "user")
        self.assertNotEqual(customer.password, password)
        self.assertTrue(customer.check_password(password))

        bad_response = self.client.post("/signin/", {
            "username": customer.username,
            "password": "wrong-password",
        })
        self.assertEqual(bad_response.status_code, 401)

        response = self.client.post("/signin/", {
            "username": customer.username,
            "password": password,
        })
        self.assertEqual(response.status_code, 302)
        self.assertEqual(
            self.client.session["customer_id"],
            customer.pk,
        )

    def test_existing_admin_password_hash_authenticates_to_admin_home(self):
        admin = Customer(
            username="knownadmin",
            email="knownadmin@example.com",
            mobile="8888888888",
            address="Admin",
            role="admin",
        )
        admin.set_password("Unique-admin-login-password-2026!")
        admin.save()

        response = self.client.post("/signin/", {
            "username": admin.username,
            "password": "Unique-admin-login-password-2026!",
        })

        self.assertRedirects(response, "/admin_home/")
        self.assertEqual(self.client.session["role"], "admin")
        self.assertEqual(self.client.session["customer_id"], admin.pk)


class DjangoAuthorizationTests(TestCase):
    def setUp(self):
        self.admin = Customer.objects.create(
            username="routeadmin",
            password="unused",
            email="routeadmin@example.com",
            mobile="1111111111",
            address="Admin private address",
            role="admin",
        )
        self.user = Customer.objects.create(
            username="routeuser",
            password="unused",
            email="routeuser@example.com",
            mobile="2222222222",
            address="User private address",
            role="user",
        )
        self.other_user = Customer.objects.create(
            username="routeother",
            password="unused",
            email="routeother@example.com",
            mobile="3333333333",
            address="Other private address",
            role="user",
        )
        self.job = JobNotification.objects.create(
            job_title="Secure Python Developer",
            company_name="Secure Co",
            job_description="Python and Django",
            job_role="Developer",
            required_skills="Python, Django",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
            application_deadline=timezone.localdate() + timedelta(days=30),
            job_status="Active",
        )
        self.other_job = JobNotification.objects.create(
            job_title="Private React Developer",
            company_name="Other Co",
            job_description="React",
            job_role="Developer",
            required_skills="React",
            experience_required="2 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
            application_deadline=timezone.localdate() + timedelta(days=30),
            job_status="Active",
        )
        self.own_application = AppliedJobs.objects.create(
            customer=self.user,
            job=self.job,
        )
        self.other_application = AppliedJobs.objects.create(
            customer=self.other_user,
            job=self.other_job,
        )
        self.own_saved = SavedJob.objects.create(
            customer=self.user,
            job=self.job,
        )
        self.other_saved = SavedJob.objects.create(
            customer=self.other_user,
            job=self.other_job,
        )

    def _login(self, customer):
        set_customer_session(self.client, customer)

    def test_unauthenticated_and_user_sessions_cannot_access_admin_routes(self):
        admin_paths = (
            "/admin_home/",
            "/open_add_job/",
            "/show_job/",
            f"/open_update_job/{self.job.pk}",
            f"/manage_job/{self.job.pk}",
            "/show_applications",
            f"/show_application/{self.own_application.pk}/",
        )
        for path in admin_paths:
            with self.subTest(path=path):
                self.client.get("/signout/")
                self.assertEqual(self.client.get(path).status_code, 302)

        self._login(self.user)
        for path in admin_paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)

    def test_user_personal_routes_are_owned_and_application_history_is_private(self):
        self._login(self.user)
        owned_paths = (
            f"/job_seeker_home/{self.user.username}/",
            f"/job_details/{self.job.pk}/{self.user.username}/",
            f"/saved_jobs/{self.user.username}/",
            f"/application_history/{self.user.username}/",
        )
        with patch("delivery.views._get_arbeitnow_jobs", return_value=[]):
            for path in owned_paths:
                with self.subTest(path=path):
                    self.assertEqual(self.client.get(path).status_code, 200)

        private_paths = (
            f"/job_seeker_home/{self.other_user.username}/",
            f"/job_details/{self.other_job.pk}/{self.other_user.username}/",
            f"/saved_jobs/{self.other_user.username}/",
            f"/application_history/{self.other_user.username}/",
        )
        for path in private_paths:
            with self.subTest(path=path):
                self.assertEqual(self.client.get(path).status_code, 403)

        history = self.client.get(
            f"/application_history/{self.user.username}/"
        )
        self.assertContains(history, "Secure Python Developer")
        self.assertNotContains(history, "Private React Developer")
        self.assertNotContains(history, self.other_user.email)
        self.assertContains(history, "Applied")

    def test_admin_application_views_are_protected_and_minimize_personal_data(self):
        self._login(self.admin)
        response = self.client.get("/show_applications")

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.user.username)
        self.assertContains(response, self.other_user.username)
        self.assertNotContains(response, self.user.email)
        self.assertNotContains(response, self.user.mobile)
        self.assertNotContains(response, self.user.address)

        detail = self.client.get(
            f"/show_application/{self.own_application.pk}/"
        )
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, "Secure Python Developer")
        self.assertNotContains(detail, self.other_job.job_title)

        self.assertEqual(
            self.client.get(f"/saved_jobs/{self.user.username}/").status_code,
            403,
        )

    def test_user_mutations_cannot_target_another_users_records(self):
        self._login(self.user)
        saved_count = SavedJob.objects.count()
        application_count = AppliedJobs.objects.count()
        paths = (
            f"/save_job/{self.other_job.pk}/{self.other_user.username}/",
            f"/apply_job/{self.other_job.pk}/{self.other_user.username}/",
            f"/remove_saved_job/{self.other_saved.pk}/{self.other_user.username}/",
            f"/apply_all_saved_jobs/{self.other_user.username}/",
        )
        for path in paths:
            with self.subTest(path=path):
                response = self.client.post(path)
                self.assertEqual(response.status_code, 403)

        self.assertEqual(SavedJob.objects.count(), saved_count)
        self.assertEqual(AppliedJobs.objects.count(), application_count)
        self.assertTrue(SavedJob.objects.filter(pk=self.other_saved.pk).exists())
        self.assertTrue(
            AppliedJobs.objects.filter(pk=self.other_application.pk).exists()
        )

    def test_application_action_records_application_and_mutations_require_post(self):
        self._login(self.user)
        new_job = JobNotification.objects.create(
            job_title="Application Target",
            company_name="Example",
            job_description="Open role",
            job_role="Engineer",
            required_skills="Python",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
            application_deadline=timezone.localdate() + timedelta(days=5),
            job_status="Active",
        )

        get_response = self.client.get(
            f"/apply_job/{new_job.pk}/{self.user.username}/"
        )
        self.assertEqual(get_response.status_code, 405)
        post_response = self.client.post(
            f"/apply_job/{new_job.pk}/{self.user.username}/"
        )
        self.assertEqual(post_response.status_code, 302)
        self.assertTrue(
            AppliedJobs.objects.filter(customer=self.user, job=new_job).exists()
        )
        self.assertFalse(
            SavedJob.objects.filter(customer=self.user, job=new_job).exists()
        )

    def test_user_can_save_and_remove_only_their_own_saved_job(self):
        self._login(self.user)
        save_path = f"/save_job/{self.other_job.pk}/{self.user.username}/"

        self.assertEqual(self.client.get(save_path).status_code, 405)
        response = self.client.post(save_path)

        self.assertEqual(response.status_code, 302)
        saved = SavedJob.objects.get(customer=self.user, job=self.other_job)
        response = self.client.post(
            f"/remove_saved_job/{saved.pk}/{self.user.username}/"
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(SavedJob.objects.filter(pk=saved.pk).exists())
        self.assertTrue(SavedJob.objects.filter(pk=self.other_saved.pk).exists())

    def test_admin_can_manage_jobs_and_get_delete_does_not_mutate(self):
        self._login(self.admin)
        delete_path = f"/delete_job/{self.job.pk}"
        self.assertEqual(self.client.get(delete_path).status_code, 405)

        response = self.client.post(
            f"/update_job/{self.job.pk}",
            {
                "job_title": "Updated Secure Developer",
                "company_name": self.job.company_name,
                "job_description": self.job.job_description,
                "job_role": self.job.job_role,
                "required_skills": self.job.required_skills,
                "experience_required": self.job.experience_required,
                "job_location": self.job.job_location,
                "employment_type": self.job.employment_type,
                "salary_package": self.job.salary_package,
                "number_of_openings": self.job.number_of_openings,
                "application_deadline": self.job.application_deadline.isoformat(),
                "job_status": self.job.job_status,
                "apply_link": self.job.apply_link,
                "company_logo": self.job.company_logo,
            },
        )
        self.assertEqual(response.status_code, 302)
        self.job.refresh_from_db()
        self.assertEqual(self.job.job_title, "Updated Secure Developer")

        response = self.client.post(delete_path)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(JobNotification.objects.filter(pk=self.job.pk).exists())

    def test_admin_mutation_requires_csrf_protection(self):
        csrf_client = Client(enforce_csrf_checks=True)
        set_customer_session(csrf_client, self.admin)

        response = csrf_client.post(f"/delete_job/{self.job.pk}")

        self.assertEqual(response.status_code, 403)
        self.assertTrue(JobNotification.objects.filter(pk=self.job.pk).exists())

    def test_user_role_change_invalidates_existing_django_session(self):
        self._login(self.user)
        self.user.role = "admin"
        self.user.save(update_fields=["role"])

        response = self.client.get(
            f"/job_seeker_home/{self.user.username}/"
        )

        self.assertEqual(response.status_code, 302)
        self.assertNotIn("customer_id", self.client.session)

    def test_signout_flushes_django_customer_session(self):
        self._login(self.user)

        self.assertEqual(self.client.get("/signout/").status_code, 405)
        response = self.client.post("/signout/")

        self.assertEqual(response.status_code, 302)
        self.assertNotIn("customer_id", self.client.session)
        self.assertNotIn("username", self.client.session)


class ChatbotStreamlitTests(TransactionTestCase):
    @staticmethod
    def _chat_app():
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        app = AppTest.from_string(
            "from pages._jobalert_ui import configure, require_auth\n"
            "configure('Chat Response Test')\n"
            "require_auth()\n"
        )
        return app

    @staticmethod
    def _create_streamlit_customer(username):
        return Customer.objects.create(
            username=username,
            password="password",
            email=f"{username}@example.com",
            mobile="8888888888",
            address="Somewhere",
            role="user",
        )

    def test_streamlit_signup_does_not_offer_admin_role(self):
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "signup.py")
        ).run()

        self.assertFalse(app.exception)
        self.assertFalse(app.selectbox)
        self.assertTrue(any(
            item.label == "Account Type"
            and item.value == "Job Seeker"
            for item in app.text_input
        ))

    def test_streamlit_signup_hashes_new_passwords(self):
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "signup.py")
        ).run()
        values = {
            "Username": "streamlitnewuser",
            "Password": "Unique-streamlit-password-2026!",
            "Email": "streamlitnew@example.com",
            "Mobile": "6666666666",
            "Address": "Somewhere",
        }
        for field in app.text_input:
            if field.label in values:
                field.set_value(values[field.label])

        with patch("streamlit.switch_page"):
            app.form_submit_button[0].click().run()

        self.assertFalse(app.exception)
        customer = Customer.objects.get(username="streamlitnewuser")
        self.assertTrue(customer.check_password(values["Password"]))
        self.assertNotEqual(customer.password, values["Password"])
        self.assertEqual(customer.role, "user")

    def test_streamlit_signin_verifies_hash_and_clears_previous_chat(self):
        password = "Unique-streamlit-admin-password-2026!"
        customer = Customer(
            username="streamlitadminlogin",
            email="streamlitadmin@example.com",
            mobile="7777777777",
            address="Somewhere",
            role="admin",
        )
        customer.set_password(password)
        customer.save()
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "signin.py")
        ).run()
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = 12345
        app.session_state["username"] = "previous-user"
        app.session_state["role"] = "user"
        app.session_state["jobify_ai_identity"] = (12345, "user")
        app.session_state["jobify_ai_messages_12345"] = [
            {"role": "assistant", "content": "Previous account chat"},
        ]
        app.text_input(key="signin_username").set_value(customer.username)
        app.text_input(key="signin_password").set_value(password)

        with patch("streamlit.switch_page"):
            app.form_submit_button[0].click().run()

        self.assertFalse(app.exception)
        self.assertTrue(app.session_state["authenticated"])
        self.assertEqual(app.session_state["customer_id"], customer.pk)
        self.assertEqual(app.session_state["role"], "admin")
        self.assertNotIn("jobify_ai_messages_12345", app.session_state)
        self.assertNotIn("jobify_ai_identity", app.session_state)

    def test_logout_clears_chat_and_authentication_state(self):
        app = AppTest.from_string(
            "from pages._jobalert_ui import clear_auth_session\n"
            "clear_auth_session()\n"
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = 42
        app.session_state["username"] = "logoutuser"
        app.session_state["role"] = "user"
        app.session_state["jobify_ai_identity"] = (42, "user")
        app.session_state["jobify_ai_messages_42"] = [
            {"role": "assistant", "content": "Private history"},
        ]
        app.session_state["signin_password"] = "transient-password"

        app.run()

        self.assertFalse(app.exception)
        for key in (
            "authenticated",
            "customer_id",
            "username",
            "role",
            "jobify_ai_identity",
            "jobify_ai_messages_42",
            "signin_password",
        ):
            self.assertNotIn(key, app.session_state)

    def test_authenticated_job_seeker_sees_chatbot_and_user_suggestions(self):
        customer = Customer.objects.create(
            username="streamlitseeker",
            password="not-sent-to-model",
            email="streamlit@example.com",
            mobile="5555555555",
            address="Private address",
            role="user",
        )
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        app = AppTest.from_string(
            "from pages._jobalert_ui import configure, require_auth\n"
            "configure('Chat UI Test')\n"
            "require_auth()\n"
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.id
        app.session_state["role"] = "admin"

        app.run()

        self.assertFalse(app.exception)
        self.assertTrue(any(
            item.value == "Jobify AI Assistant" for item in app.subheader
        ))
        self.assertTrue(any(
            "Welcome, Job Seeker" in item.value for item in app.info
        ))
        self.assertTrue(any(
            "Find jobs that require Python" in item.label for item in app.button
        ))
        self.assertEqual(app.session_state["role"], "user")

    def test_streamlit_user_dashboard_lists_only_open_active_jobs(self):
        customer = self._create_streamlit_customer("streamlitjobfilter")
        today = timezone.localdate()
        common = {
            "company_name": "Wipro",
            "job_description": "Python and SQL",
            "job_role": "Developer",
            "required_skills": "Python, SQL",
            "experience_required": "2 years",
            "job_location": "Bangalore",
            "employment_type": "Full-Time",
            "salary_package": "Competitive",
            "company_logo": "",
        }
        JobNotification.objects.create(
            job_title="Wipro Python Developer",
            application_deadline=today + timedelta(days=30),
            job_status="Active",
            **common,
        )
        JobNotification.objects.create(
            job_title="Expired Python Developer",
            application_deadline=today - timedelta(days=1),
            job_status="Active",
            **common,
        )
        JobNotification.objects.create(
            job_title="Closed Python Developer",
            application_deadline=today + timedelta(days=30),
            job_status="Closed",
            **common,
        )
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "user_dashboard.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.pk

        with patch("requests.get", side_effect=requests.Timeout):
            app.run(timeout=15)

        self.assertFalse(app.exception)
        visible_content = "\n".join(
            item.value
            for item in app.subheader
        ) + "\n" + "\n".join(item.value for item in app.markdown)
        self.assertIn("Wipro Python Developer", visible_content)
        self.assertNotIn("Expired Python Developer", visible_content)
        self.assertNotIn("Closed Python Developer", visible_content)

    def test_dashboard_statistics_and_recommendations_use_candidate_records(self):
        customer = self._create_streamlit_customer("dashboardcandidate")
        other = self._create_streamlit_customer("dashboardother")
        matching_job = JobNotification.objects.create(
            job_title="Python Engineer",
            company_name="Example",
            job_description="Computer Science degree required.",
            job_role="Python Engineer",
            required_skills="Python, Django",
            experience_required="2 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="",
            job_status="Active",
        )
        other_job = JobNotification.objects.create(
            job_title="React Developer",
            company_name="Other Co",
            job_description="React and frontend",
            job_role="Frontend Developer",
            required_skills="React",
            experience_required="5 years",
            job_location="New York",
            employment_type="Full-Time",
            salary_package="",
            job_status="Active",
        )
        AppliedJobs.objects.create(
            customer=customer,
            job=matching_job,
            status="Shortlisted",
        )
        AppliedJobs.objects.create(customer=other, job=other_job)
        SavedJob.objects.create(customer=customer, job=other_job)
        SavedJob.objects.create(customer=other, job=matching_job)
        CandidateProfile.objects.create(
            customer=customer,
            full_name="Dashboard Candidate",
            education="Computer Science",
            skills="Python, Django",
            experience="3 years",
            preferred_role="Python Engineer",
            preferred_location="Remote",
        )

        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "user_dashboard.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.pk

        app.run(timeout=15)

        self.assertFalse(app.exception)
        metrics = {item.label: str(item.value) for item in app.metric}
        self.assertEqual(metrics["Total Available Jobs"], "2")
        self.assertEqual(metrics["Recommended Jobs"], "1")
        self.assertEqual(metrics["Applied Jobs"], "1")
        self.assertEqual(metrics["Saved Jobs"], "1")
        self.assertEqual(metrics["Pending Applications"], "0")
        self.assertEqual(metrics["Shortlisted Applications"], "1")
        self.assertIn("Python Engineer", "\n".join(
            item.value for item in app.subheader
        ))

    def test_recommended_job_actions_create_user_owned_records(self):
        customer = self._create_streamlit_customer("dashboardactions")
        job = JobNotification.objects.create(
            job_title="Python Engineer",
            company_name="Example",
            job_description="Python and Django",
            job_role="Python Engineer",
            required_skills="Python, Django",
            experience_required="2 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="",
            job_status="Active",
        )
        CandidateProfile.objects.create(
            customer=customer,
            skills="Python",
            preferred_role="Python Engineer",
            preferred_location="Remote",
            experience="3 years",
        )
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "user_dashboard.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.pk
        app.run(timeout=15)

        self.assertFalse(app.exception)
        app.button(key=f"recommended_save_{job.pk}").click().run(timeout=15)
        self.assertTrue(SavedJob.objects.filter(customer=customer, job=job).exists())
        app.button(key=f"recommended_apply_{job.pk}").click().run(timeout=15)
        self.assertEqual(
            AppliedJobs.objects.filter(customer=customer, job=job).count(),
            1,
        )

    def test_user_account_pages_render_and_reject_admin_accounts(self):
        customer = self._create_streamlit_customer("accountpagesuser")
        project_root = str(Path(__file__).resolve().parents[2])
        page_names = ("profile.py", "resume.py", "notifications.py", "settings.py")

        for page_name in page_names:
            with self.subTest(page=page_name):
                app = AppTest.from_file(
                    str(Path(project_root) / "pages" / page_name)
                )
                app.session_state["authenticated"] = True
                app.session_state["customer_id"] = customer.pk
                app.run(timeout=15)
                self.assertFalse(app.exception)
                self.assertTrue(any(
                    button.label == "Dashboard"
                    for button in app.button
                ))

        admin = Customer.objects.create(
            username="accountpagesadmin",
            password="password",
            email="accountpagesadmin@example.com",
            mobile="7777777777",
            address="Somewhere",
            role="admin",
        )
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "profile.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = admin.pk
        app.run(timeout=15)
        self.assertTrue(any(
            "You do not have access to this page." in item.value
            for item in app.error
        ))

    def test_admin_can_update_application_status(self):
        admin = Customer.objects.create(
            username="applicationstatusadmin",
            password="password",
            email="applicationstatusadmin@example.com",
            mobile="7777777777",
            address="Somewhere",
            role="admin",
        )
        applicant = self._create_streamlit_customer("applicationstatususer")
        job = JobNotification.objects.create(
            job_title="Status Test Role",
            company_name="Example",
            job_description="Role",
            job_role="Engineer",
            required_skills="Python",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="",
        )
        application = AppliedJobs.objects.create(customer=applicant, job=job)
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "applications.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = admin.pk
        app.run(timeout=15)

        self.assertFalse(app.exception)
        app.selectbox[0].set_value("Shortlisted")
        app.form_submit_button[1].click().run(timeout=15)
        application.refresh_from_db()
        self.assertEqual(application.status, "Shortlisted")

    def test_admin_can_access_admin_page_and_admin_chatbot_suggestions(self):
        customer = Customer.objects.create(
            username="streamlitadmin",
            password="not-a-login-test",
            email="streamlitadmin@example.com",
            mobile="4444444444",
            address="Private address",
            role="admin",
        )
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        app = AppTest.from_string(
            "from pages._jobalert_ui import configure, require_auth\n"
            "configure('Admin Access Test')\n"
            "require_auth('admin')\n"
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.pk

        app.run()

        self.assertFalse(app.exception)
        self.assertTrue(any(
            "Welcome, Admin" in item.value for item in app.info
        ))
        self.assertTrue(any(
            "Show the latest job postings" in item.label for item in app.button
        ))

    def test_streamlit_admin_route_rejects_job_seeker_session(self):
        customer = self._create_streamlit_customer("streamlitnotadmin")
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
        app = AppTest.from_string(
            "from pages._jobalert_ui import configure, require_auth\n"
            "configure('Admin Authorization Test')\n"
            "require_auth('admin')\n"
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.pk

        app.run()

        self.assertTrue(any(
            "You do not have access to this page." in item.value
            for item in app.error
        ))
        self.assertFalse(app.subheader)

    def test_streamlit_admin_applications_omit_candidate_contact_details(self):
        admin = Customer.objects.create(
            username="applicationadmin",
            password="not-used",
            email="admin-private@example.com",
            mobile="5555555555",
            address="Admin private address",
            role="admin",
        )
        applicant = Customer.objects.create(
            username="applicationcandidate",
            password="not-used",
            email="candidate-private@example.com",
            mobile="6666666666",
            address="Candidate private address",
            role="user",
        )
        job = JobNotification.objects.create(
            job_title="Application UI Role",
            company_name="Example",
            job_description="Role",
            job_role="Engineer",
            required_skills="Python",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
        )
        AppliedJobs.objects.create(customer=applicant, job=job)
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "applications.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = admin.pk

        app.run()

        self.assertFalse(app.exception)
        self.assertEqual(len(app.dataframe), 1)
        frame = app.dataframe[0].value
        self.assertNotIn("Candidate Details", frame.columns)
        self.assertIn("Applicant", frame.columns)
        self.assertNotIn(applicant.email, frame.to_string())
        self.assertNotIn(applicant.mobile, frame.to_string())
        self.assertNotIn(applicant.address, frame.to_string())
        self.assertIn("applicationcandidate", frame.to_string())

    def test_streamlit_user_applications_only_show_own_records(self):
        customer = self._create_streamlit_customer("applicationowner")
        other = self._create_streamlit_customer("applicationother")
        own_job = JobNotification.objects.create(
            job_title="Own Application Role",
            company_name="Own Co",
            job_description="Role",
            job_role="Engineer",
            required_skills="Python",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
        )
        other_job = JobNotification.objects.create(
            job_title="Other Application Role",
            company_name="Other Co",
            job_description="Role",
            job_role="Engineer",
            required_skills="SQL",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
        )
        AppliedJobs.objects.create(customer=customer, job=own_job)
        AppliedJobs.objects.create(customer=other, job=other_job)
        project_root = str(Path(__file__).resolve().parents[2])
        app = AppTest.from_file(
            str(Path(project_root) / "pages" / "applications.py")
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.pk

        app.run()

        self.assertFalse(app.exception)
        frame = app.dataframe[0].value
        self.assertIn("Own Application Role", frame.to_string())
        self.assertNotIn("Other Application Role", frame.to_string())

    def test_chat_history_is_cleared_when_database_role_changes(self):
        customer = Customer.objects.create(
            username="rolechange",
            password="password",
            email="rolechange@example.com",
            mobile="6666666666",
            address="Somewhere",
            role="user",
        )
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        app = AppTest.from_string(
            "from pages._jobalert_ui import configure, require_auth\n"
            "configure('Chat Role Test')\n"
            "require_auth()\n"
        )
        history_key = f"jobify_ai_messages_{customer.id}"
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.id
        app.session_state["role"] = "user"
        app.session_state["jobify_ai_identity"] = (customer.id, "user")
        app.session_state[history_key] = [
            {"role": "assistant", "content": "Previous user-only chat"}
        ]
        app.run()
        self.assertIn(history_key, app.session_state.keys())

        customer.role = "admin"
        customer.save(update_fields=["role"])
        app.run()

        self.assertFalse(app.exception)
        self.assertEqual(app.session_state[history_key], [])
        self.assertEqual(
            app.session_state["jobify_ai_identity"],
            (customer.id, "admin"),
        )
        self.assertFalse(any(
            "Previous user-only chat" in item.value
            for item in app.markdown
        ))

    def test_chat_ui_shows_ollama_error_without_crashing(self):
        customer = Customer.objects.create(
            username="ollamaerror",
            password="password",
            email="ollamaerror@example.com",
            mobile="7777777777",
            address="Somewhere",
            role="user",
        )
        project_root = str(Path(__file__).resolve().parents[2])
        if project_root not in sys.path:
            sys.path.insert(0, project_root)

        app = AppTest.from_string(
            "from pages._jobalert_ui import configure, require_auth\n"
            "configure('Chat Error Test')\n"
            "require_auth()\n"
        )
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.id
        app.session_state["role"] = "user"
        app.run()
        app.text_input(key=f"jobify_ai_draft_{customer.id}").set_value(
            "Give me interview preparation tips"
        )

        with patch(
            "delivery.chatbot_service.answer_question",
            side_effect=ChatbotError("Local Ollama is unavailable."),
        ):
            app.form_submit_button[0].click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any(
            "Local Ollama is unavailable." in item.value
            for item in app.markdown
        ))

    def test_chat_ui_displays_successful_assistant_response(self):
        customer = self._create_streamlit_customer("streamlitsuccess")
        app = self._chat_app()
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.id
        app.run()
        app.text_input(key=f"jobify_ai_draft_{customer.id}").set_value(
            "Explain Python OOP concepts with examples"
        )

        with patch(
            "delivery.chatbot_service.answer_question",
            return_value="Encapsulation groups data and behavior.",
        ):
            app.form_submit_button[0].click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any(
            "Encapsulation groups data and behavior." in item.value
            for item in app.markdown
        ))
        messages = app.session_state[f"jobify_ai_messages_{customer.id}"]
        self.assertEqual(
            [message["role"] for message in messages],
            ["user", "assistant"],
        )
        self.assertEqual(
            messages[-1]["content"],
            "Encapsulation groups data and behavior.",
        )

    def test_chat_ui_reports_empty_model_response_without_blank_message(self):
        customer = self._create_streamlit_customer("streamlitempty")
        app = self._chat_app()
        app.session_state["authenticated"] = True
        app.session_state["customer_id"] = customer.id
        app.run()
        app.text_input(key=f"jobify_ai_draft_{customer.id}").set_value(
            "Give me Python interview questions"
        )

        with patch(
            "delivery.chatbot_service.answer_question",
            return_value="   ",
        ):
            app.form_submit_button[0].click().run()

        self.assertFalse(app.exception)
        messages = app.session_state[f"jobify_ai_messages_{customer.id}"]
        self.assertEqual([message["role"] for message in messages], [
            "user",
            "assistant",
        ])
        self.assertTrue(messages[-1]["content"])
        self.assertIn("returned an empty response", messages[-1]["content"])
        self.assertTrue(any(
            "returned an empty response" in item.value
            for item in app.markdown
        ))


class EnhancedFeatureTests(TestCase):
    def setUp(self):
        self.user = Customer.objects.create(
            username="enhanceduser",
            password="unused",
            email="enhanced@example.com",
            mobile="1234567890",
            address="Test address",
            role="user",
        )
        self.admin = Customer.objects.create(
            username="enhancedadmin",
            password="unused",
            email="enhancedadmin@example.com",
            mobile="0987654321",
            address="Admin address",
            role="admin",
        )

    def test_resume_analysis_identifies_skills_and_gap(self):
        text = """
        Education: Bachelor of Technology
        Experience: Developed Django APIs and SQL dashboards
        Projects: Python analytics project
        Certifications: AWS Certified
        """
        analysis = analyze_resume(text, "Python", "Python Django SQL Docker")
        self.assertIn("Python", analysis["skills"])
        self.assertIn("Django", analysis["skills"])
        self.assertIn("SQL", analysis["skills"])
        self.assertIn("Docker", analysis["missing_skills"])
        self.assertGreaterEqual(analysis["quality_score"], 0)

    def test_roadmap_and_salary_normalization_are_realistic(self):
        roadmap = generate_roadmap("Python Developer")
        self.assertIn("Python", roadmap["required_skills"])
        self.assertEqual(len(roadmap["weekly_plan"]), len(roadmap["required_skills"]))
        annual = normalize_salary("12 lakh per year")
        monthly = normalize_salary("100000 per month")
        self.assertEqual(annual["annual_amount"], 1200000)
        self.assertEqual(monthly["annual_amount"], 1200000)
        self.assertIsNone(normalize_salary("Competitive"))

    def test_skill_gap_and_interview_answer_scoring(self):
        gap = skill_gap("Python, SQL", "Python, SQL, Docker")
        self.assertEqual(gap["match_percentage"], 67)
        self.assertIn("Docker", gap["missing_skills"])
        score = score_answer(
            "For example, I used Docker in my project to package a Django API "
            "and tested the result with an automated test."
        )
        self.assertGreater(score, 60)

    def test_verification_report_and_pipeline_models_preserve_history(self):
        job = JobNotification.objects.create(
            job_title="Django Engineer",
            company_name="Example",
            job_description="Build and test Django services.",
            job_role="Backend Developer",
            required_skills="Python, Django",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="12 lakh per year",
            verification_status="Pending",
        )
        report = JobReport.objects.create(
            job=job,
            reporter=self.user,
            reason="Application link appears suspicious.",
        )
        self.assertEqual(report.job.verification_status, "Pending")
        job.verification_status = "Approved"
        job.verified_by = self.admin
        job.verified_at = timezone.now()
        job.save()
        JobApprovalHistory.objects.create(
            job=job,
            admin=self.admin,
            status="Approved",
            reason="Details reviewed.",
        )

        application = AppliedJobs.objects.create(customer=self.user, job=job)
        application.status = "Interview Scheduled"
        application.admin_notes = "Interview on Friday."
        application.save(update_fields=("status", "admin_notes"))
        history = ApplicationStatusHistory.objects.create(
            application=application,
            admin=self.admin,
            old_status="Applied",
            new_status="Interview Scheduled",
            note="Interview on Friday.",
        )
        self.assertEqual(history.new_status, "Interview Scheduled")

    def test_saved_feature_records_are_user_scoped(self):
        job = JobNotification.objects.create(
            job_title="Python Analyst",
            company_name="Example",
            job_description="Analyze Python datasets.",
            job_role="Data Analyst",
            required_skills="Python, SQL",
            experience_required="0 years",
            job_location="Remote",
            employment_type="Full-Time",
            salary_package="Competitive",
        )
        reminder = ApplicationReminder.objects.create(
            customer=self.user,
            title="Prepare documents",
            reminder_date=timezone.localdate() + timedelta(days=3),
        )
        comparison = JobComparison.objects.create(
            customer=self.user,
            name="My comparison",
        )
        comparison.jobs.add(job)
        portfolio = PortfolioProject.objects.create(
            customer=self.user,
            title="SQL Dashboard",
            description="A safe portfolio project.",
            technologies="Python, SQL",
        )
        self.assertEqual(reminder.customer, self.user)
        self.assertEqual(comparison.customer, self.user)
        self.assertEqual(portfolio.customer, self.user)

    def test_salary_ranges_are_not_converted_to_fake_single_values(self):
        range_salary = normalize_salary("700000 - 1000000")
        monthly = normalize_salary("100000 per month")
        self.assertEqual(range_salary["annual_min"], 700000)
        self.assertEqual(range_salary["annual_max"], 1000000)
        self.assertIsNone(range_salary["annual_amount"])
        self.assertEqual(monthly["annual_amount"], 1200000)

    def test_notifications_are_unique_per_customer_and_event(self):
        notification, created = Notification.objects.get_or_create(
            customer=self.user,
            event_key="application:99:Applied",
            defaults={
                "title": "Application submitted",
                "message": "Application submitted for Python Developer.",
            },
        )
        duplicate, duplicate_created = Notification.objects.get_or_create(
            customer=self.user,
            event_key="application:99:Applied",
            defaults={
                "title": "Changed",
                "message": "Changed",
            },
        )
        self.assertTrue(created)
        self.assertFalse(duplicate_created)
        self.assertEqual(notification.pk, duplicate.pk)

    def test_assessment_history_is_user_scoped_and_model_importable(self):
        assessment = CodingAssessment.objects.create(
            language="Python",
            difficulty="Easy",
            title="Python Easy",
            questions=[],
            time_limit_minutes=15,
        )
        own_result = AssessmentResult.objects.create(
            customer=self.user,
            assessment=assessment,
            answers={"0": "def"},
            score=100,
            total_points=1,
        )
        other_result = AssessmentResult.objects.create(
            customer=self.admin,
            assessment=assessment,
            answers={"0": "function"},
            score=0,
            total_points=1,
        )
        own_results = AssessmentResult.objects.filter(customer=self.user)
        self.assertIn(own_result, own_results)
        self.assertNotIn(other_result, own_results)
