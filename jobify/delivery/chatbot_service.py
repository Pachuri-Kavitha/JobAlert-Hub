import os
import re
from urllib.parse import urlsplit

import requests
from django.db.models import Count, Q
from django.utils import timezone

from .models import AppliedJobs, Customer, JobNotification, SavedJob


MAX_QUESTION_LENGTH = 1000
MAX_HISTORY_MESSAGES = 8
MAX_JOB_RESULTS = 6
MAX_APPLICATION_RESULTS = 12

_SEARCH_STOP_WORDS = {
    "a", "about", "all", "already", "an", "and", "application", "applications",
    "applied", "are", "at", "based", "be", "can", "count", "do", "for", "from",
    "have", "has", "how", "i", "in", "is", "it", "job", "jobs", "latest", "me",
    "many", "my", "of", "on", "or", "please", "posted", "provide", "recent",
    "show", "status", "statistic", "statistics", "stats", "submitted", "the",
    "that", "there", "this", "to", "total",
    "user", "users", "what", "which", "who", "with",
    "recommend", "recommendation", "recommendations", "suitable", "fresher",
    "freshers", "entry", "level", "experience", "experienced",
    "active", "available", "currently", "open", "opportunities", "position",
    "positions", "require", "required", "requirements", "requiring",
    "find", "search", "browse", "list",
    "any", "current", "now", "you", "new", "newest", "listing", "listings",
    "opening", "openings", "vacancy", "vacancies",
    "display", "every",
    "skill", "skills", "beginner", "beginners", "junior", "entry-level",
    "zero", "year", "years",
}

_JOB_FIELDS = (
    "job_title",
    "company_name",
    "job_role",
    "required_skills",
    "experience_required",
    "job_location",
    "job_description",
)


class ChatbotError(Exception):
    """A safe, user-facing chatbot configuration or service error."""


def _validate_question(question):
    if not isinstance(question, str):
        raise ChatbotError("Please enter a text question.")

    question = question.strip()
    if not question:
        raise ChatbotError("Please enter a question.")
    if len(question) > MAX_QUESTION_LENGTH:
        raise ChatbotError(
            f"Questions must be {MAX_QUESTION_LENGTH} characters or fewer."
        )
    return question


def _get_customer_role(customer_id):
    if (
        isinstance(customer_id, bool)
        or not isinstance(customer_id, int)
        or customer_id < 1
    ):
        raise ChatbotError("Your sign-in session is invalid. Please sign in again.")

    role = Customer.objects.filter(pk=customer_id).values_list("role", flat=True).first()
    if role not in ("admin", "user"):
        raise ChatbotError("Your Jobify account could not be verified. Please sign in again.")
    return role


def _search_terms(question):
    terms = re.findall(r"[\w+#.-]{2,}", question.casefold())
    return list(dict.fromkeys(
        term for term in terms
        if term not in _SEARCH_STOP_WORDS and not term.isdigit()
    ))[:8]


def _active_jobs(today=None):
    """Return active listings whose application window is still open."""
    today = today or timezone.localdate()
    return JobNotification.objects.filter(
        job_status="Active",
        verification_status="Approved",
    ).filter(
        Q(application_deadline__isnull=True)
        | Q(application_deadline__gte=today)
    )


def _is_general_active_listing_request(question):
    mentions_listings = bool(re.search(
        r"\b(?:jobs?|positions?|roles?|opportunities|openings?|vacancies|"
        r"listings?)\b",
        question.casefold(),
    ))
    requests_listings = bool(re.search(
        r"\b(?:show|list|display|find|browse|available|open|"
        r"active|current|latest|recent)\b",
        question.casefold(),
    )) or bool(re.search(
        r"\b(?:what|which)\s+(?:jobs?|positions?|roles?|opportunities|"
        r"openings?|vacancies|listings?)\b",
        question.casefold(),
    ))
    return (
        mentions_listings
        and requests_listings
        and not _search_terms(question)
    )


def _job_search(question, jobs=None):
    terms = _search_terms(question)
    jobs = jobs if jobs is not None else JobNotification.objects.all()
    if not terms:
        return jobs.none()

    query = Q()
    for term in terms:
        term_query = Q()
        for field in _JOB_FIELDS:
            pattern = rf"(?<![\w+#]){re.escape(term)}s?(?![\w+#])"
            term_query |= Q(**{f"{field}__iregex": pattern})
        query &= term_query
    return jobs.filter(query)


def _fresher_suitable(experience_required):
    experience = (experience_required or "").casefold()
    numeric_requirement = re.search(
        r"(?<!\w)(\d+(?:\.\d+)?)(?:\s*(?:-|to)\s*\d+(?:\.\d+)?)?"
        r"\s*(?:\+|plus)?\s*(?:years?|yrs?)\b",
        experience,
    )
    if numeric_requirement:
        return float(numeric_requirement.group(1)) == 0
    return bool(
        re.search(r"\bfreshers?\b|\bno experience(?: required| needed)?\b", experience)
    )


def _is_fresher_request(question):
    question_lower = question.casefold()
    mentions_jobs = bool(re.search(
        r"\b(?:jobs?|positions?|roles?|opportunities|openings?)\b",
        question_lower,
    ))
    mentions_freshers = bool(re.search(
        r"\bfreshers?\b|\bnew graduates?\b",
        question_lower,
    ))
    explicit_entry_level = bool(re.search(
        r"\bentry[\s-]+level\b|\b0\s*(?:years?|yrs?)\b|\bzero years?\b"
        r"|\bno experience\b",
        question_lower,
    ))
    return (mentions_freshers and mentions_jobs) or (
        explicit_entry_level and mentions_jobs
    )


def _is_application_decision_count_request(question):
    mentions_decision = re.search(
        r"\b(?:pending|accepted|rejected|declined|shortlisted)\b",
        question.casefold(),
    )
    asks_count = re.search(
        r"\b(?:how many|count|number of|total)\b",
        question.casefold(),
    )
    asks_candidate_outcome = re.search(
        r"\b(?:candidates?|applicants?)\b.*\b(?:rejected|accepted|declined)\b",
        question.casefold(),
    )
    return bool(mentions_decision and (asks_count or asks_candidate_outcome))


def _is_private_customer_data_request(question):
    return bool(re.search(
        r"\b(?:all|every)\s+(?:users?|candidates?|job seekers?)\b"
        r".*\b(?:applications?|application details|contact details|personal details)\b",
        question.casefold(),
    ))


def _has_contextual_reference(question):
    return bool(re.search(
        r"\b(?:this|that)\s+(?:job|role|position|company|one)\b"
        r"|\b(?:these|those)\s+(?:jobs|roles|positions|companies)\b"
        r"|\b(?:it|that one|this one|that company)\b",
        question.casefold(),
    ))


def _resolve_contextual_jobs(role, history, question):
    if not history:
        return []

    jobs = _active_jobs() if role == "user" else JobNotification.objects.all()
    job_records = list(jobs.values("id", "job_title", "company_name"))
    normalized_history = _normalize_history(history)
    last_user_index = next(
        (
            index for index in range(len(normalized_history) - 1, -1, -1)
            if normalized_history[index]["role"] == "user"
        ),
        None,
    )
    if last_user_index is None:
        return []

    last_question = normalized_history[last_user_index]["content"]
    if _is_general_guidance_request(last_question):
        return []
    exchange = " ".join(
        message["content"].casefold()
        for message in normalized_history[last_user_index:]
    )

    if re.search(r"\b(?:that|this)\s+company\b", question.casefold()):
        company_matches = [
            job for job in job_records
            if job["company_name"] and job["company_name"].casefold() in exchange
        ]
        if company_matches:
            return list(dict.fromkeys(job["id"] for job in company_matches))

    title_matches = [
        job for job in job_records
        if job["job_title"] and job["job_title"].casefold() in exchange
    ]
    title_matches.sort(key=lambda job: len(job["job_title"]), reverse=True)
    distinct_matches = []
    for job in title_matches:
        if not any(
            job["job_title"].casefold() in existing["job_title"].casefold()
            for existing in distinct_matches
        ):
            distinct_matches.append(job)

    if distinct_matches:
        if re.search(r"\b(?:those|these)\s+(?:jobs|roles|positions)\b", question.casefold()):
            return [job["id"] for job in distinct_matches]
        if len(distinct_matches) == 1:
            return [distinct_matches[0]["id"]]
        return []

    if re.search(r"\bcompany\b", question.casefold()):
        company_matches = [
            job for job in job_records
            if job["company_name"] and job["company_name"].casefold() in exchange
        ]
        return list(dict.fromkeys(job["id"] for job in company_matches))
    return []


def _fresher_skill_terms(question):
    match = re.search(
        r"\bwith\s+(.+?)\s+skills?\b",
        question,
        re.IGNORECASE,
    )
    return _search_terms(match.group(1)) if match else []


def _fresher_recommendation_facts(question, contextual_job_ids=None):
    today = timezone.localdate()
    active_jobs = _active_jobs(today)
    if contextual_job_ids:
        active_jobs = active_jobs.filter(pk__in=contextual_job_ids)
    search_terms = _search_terms(question)
    skill_terms = _fresher_skill_terms(question)
    if skill_terms:
        matching_jobs = active_jobs
        for term in skill_terms:
            matching_jobs = matching_jobs.filter(
                required_skills__icontains=term
            )
    else:
        matching_jobs = (
            _job_search(question, active_jobs) if search_terms else active_jobs
        )
    matches = []
    excluded = []

    job_fields = (
        "job_title",
        "company_name",
        "job_role",
        "job_location",
        "required_skills",
        "experience_required",
        "employment_type",
        "salary_package",
        "job_status",
        "application_deadline",
        "posted_date",
        "job_description",
    )
    for job in matching_jobs.order_by("-posted_date").values(*job_fields):
        record = _job_record(job)
        if _fresher_suitable(job["experience_required"]):
            requirement = (job["experience_required"] or "").strip()
            reason = (
                "The listing explicitly accepts freshers."
                if re.search(r"\bfreshers?\b", requirement, re.IGNORECASE)
                and not re.search(
                    r"(?<!\w)[1-9]\d*(?:\.\d+)?\s*(?:\+|plus)?\s*(?:years?|yrs?)\b",
                    requirement,
                    re.IGNORECASE,
                )
                else "The listed minimum experience requirement is 0 years."
            )
            record["match_reason"] = reason
            matches.append(record)
        else:
            record["match_reason"] = (
                "Not recommended for freshers: the listing requires "
                f"{job['experience_required'] or 'unspecified experience'}."
            )
            excluded.append(record)

    expired_jobs = JobNotification.objects.filter(
        job_status="Active",
        application_deadline__lt=today,
    )
    if contextual_job_ids:
        expired_jobs = expired_jobs.filter(pk__in=contextual_job_ids)
    elif search_terms:
        expired_jobs = _job_search(question, expired_jobs)
    expired_jobs = expired_jobs.order_by("-posted_date").values(*job_fields)
    expired_records = []
    for job in expired_jobs:
        record = _job_record(job)
        record["match_reason"] = (
            f"The application deadline passed on "
            f"{job['application_deadline'].isoformat()}."
        )
        expired_records.append(record)

    return {
        "as_of_date": today.isoformat(),
        "fresher_skill_terms": skill_terms,
        "fresher_recommendations_total": len(matches),
        "fresher_recommendations": matches[:MAX_JOB_RESULTS],
        "fresher_excluded_for_experience_total": len(excluded),
        "fresher_excluded_for_experience": excluded[:MAX_JOB_RESULTS],
        "fresher_excluded_for_expired_deadline_total": len(expired_records),
        "fresher_excluded_for_expired_deadline": expired_records[:MAX_JOB_RESULTS],
        "fresher_recommendations_returned": min(len(matches), MAX_JOB_RESULTS),
    }


def _job_record(job, include_description=False):
    record = {
        "title": job["job_title"],
        "company": job["company_name"],
        "role": job["job_role"],
        "location": job["job_location"],
        "required_skills": job["required_skills"],
        "experience_required": job["experience_required"],
        "employment_type": job["employment_type"],
        "salary": job["salary_package"],
        "status": job.get("job_status"),
        "application_deadline": (
            job["application_deadline"].isoformat()
            if job["application_deadline"] else None
        ),
        "posted_at": (
            job["posted_date"].isoformat() if job["posted_date"] else None
        ),
    }
    if "application_count" in job:
        record["applications"] = job["application_count"]
    if include_description:
        record["description"] = (job.get("job_description") or "")[:1600]
    return record


def _admin_context(question, contextual_job_ids=None):
    matching_job_query = _job_search(question)
    if contextual_job_ids:
        matching_job_query = JobNotification.objects.filter(
            pk__in=contextual_job_ids
        )
    matching_job_count = matching_job_query.count()
    matching_jobs = matching_job_query.annotate(
        application_count=Count("applications")
    ).order_by("-posted_date").values(
        "job_title",
        "company_name",
        "job_role",
        "job_location",
        "required_skills",
        "experience_required",
        "employment_type",
        "salary_package",
        "job_status",
        "application_deadline",
        "posted_date",
        "job_description",
        "application_count",
    )[:MAX_JOB_RESULTS]

    latest_job_query = JobNotification.objects.order_by("-posted_date")
    latest_jobs = latest_job_query.values(
        "job_title",
        "company_name",
        "job_role",
        "job_location",
        "required_skills",
        "experience_required",
        "employment_type",
        "salary_package",
        "job_status",
        "application_deadline",
        "posted_date",
    )[:5]

    most_applied_query = JobNotification.objects.annotate(
        application_count=Count("applications")
    ).order_by("-application_count", "-posted_date")
    most_applied_jobs = most_applied_query.values(
        "job_title",
        "company_name",
        "job_role",
        "job_location",
        "required_skills",
        "experience_required",
        "employment_type",
        "salary_package",
        "job_status",
        "application_deadline",
        "posted_date",
        "application_count",
    )[:5]

    recent_application_query = AppliedJobs.objects.select_related("job").order_by(
        "-applied_at"
    )
    recent_applications = recent_application_query.values(
        "job__job_title",
        "job__company_name",
        "applied_at",
        "status",
    )[:MAX_APPLICATION_RESULTS]
    application_status_counts = {
        row["status"]: row["total"]
        for row in AppliedJobs.objects.values("status").annotate(
            total=Count("id")
        )
    }

    return {
        "statistics": {
            "posted_jobs": JobNotification.objects.count(),
            "registered_job_seekers": Customer.objects.filter(role="user").count(),
            "applications_received": AppliedJobs.objects.count(),
        },
        "latest_jobs_returned": min(latest_job_query.count(), 5),
        "top_jobs_returned": min(most_applied_query.count(), 5),
        "matching_jobs_total": matching_job_count,
        "latest_jobs": [
            _job_record(job) for job in latest_jobs
        ],
        "most_applied_jobs": [
            _job_record(job) for job in most_applied_jobs
        ],
        "matching_jobs": [
            _job_record(job, include_description=True) for job in matching_jobs
        ],
        "recent_applications": [
            {
                "job_title": application["job__job_title"],
                "company": application["job__company_name"],
                "applied_at": application["applied_at"].isoformat(),
                "status": application["status"],
            }
            for application in recent_applications
        ],
        "recent_applications_returned": min(
            recent_application_query.count(),
            MAX_APPLICATION_RESULTS,
        ),
        "recent_applications_total": recent_application_query.count(),
        "application_status_tracking": (
            "Recorded application status totals: "
            + ", ".join(
                f"{status}: {application_status_counts.get(status, 0)}"
                for status, _ in AppliedJobs.STATUS_CHOICES
            )
        ),
    }


def _user_context(customer_id, question, contextual_job_ids=None):
    active_jobs = _active_jobs()
    search_terms = _search_terms(question)
    general_listing_request = _is_general_active_listing_request(question)
    mentions_jobs = bool(re.search(
        r"\b(?:job|jobs|position|positions|role|roles|opportunities|"
        r"openings?|vacancies|listings?)\b",
        question.casefold(),
    ))
    asks_about_application = bool(re.search(
        r"\b(?:applied|application|applications)\b",
        question.casefold(),
    ))
    matching_job_query = (
        active_jobs if general_listing_request
        else _job_search(question, active_jobs)
        if search_terms
        else active_jobs.none() if _has_contextual_reference(question)
        else active_jobs if mentions_jobs and not asks_about_application
        else active_jobs.none()
    )
    if contextual_job_ids:
        matching_job_query = active_jobs.filter(pk__in=contextual_job_ids)
    matching_job_query = matching_job_query.order_by("-posted_date")
    matching_job_values = matching_job_query.values(
        "job_title",
        "company_name",
        "job_role",
        "job_location",
        "required_skills",
        "experience_required",
        "employment_type",
        "salary_package",
        "job_status",
        "application_deadline",
        "posted_date",
        "job_description",
    )
    matching_jobs = (
        matching_job_values
        if general_listing_request
        else matching_job_values[:MAX_JOB_RESULTS]
    )

    latest_job_query = active_jobs.order_by("-posted_date")
    latest_jobs = latest_job_query.values(
        "job_title",
        "company_name",
        "job_role",
        "job_location",
        "required_skills",
        "experience_required",
        "employment_type",
        "salary_package",
        "job_status",
        "application_deadline",
        "posted_date",
    )[:5]

    application_query = AppliedJobs.objects.filter(
        customer_id=customer_id
    ).select_related("job").order_by("-applied_at")
    saved_job_query = SavedJob.objects.filter(
        customer_id=customer_id
    ).select_related("job").order_by("-saved_at")
    application_terms = _search_terms(question)
    matching_application_query = application_query
    if contextual_job_ids:
        matching_application_query = application_query.filter(
            job_id__in=contextual_job_ids
        )
    elif application_terms:
        application_match = Q()
        for term in application_terms:
            application_match |= Q(job__job_title__icontains=term)
            application_match |= Q(job__company_name__icontains=term)
            application_match |= Q(job__job_role__icontains=term)
        matching_application_query = application_query.filter(application_match)
    else:
        matching_application_query = application_query.none()

    applications = application_query.values(
        "job__job_title",
        "job__company_name",
        "job__job_role",
        "job__job_location",
        "applied_at",
        "status",
    )[:MAX_APPLICATION_RESULTS]
    matching_applications = matching_application_query.values(
        "job__job_title",
        "job__company_name",
        "job__job_role",
        "job__job_location",
        "applied_at",
        "status",
    )[:MAX_JOB_RESULTS]
    saved_jobs = saved_job_query.values(
        "job__job_title",
        "job__company_name",
        "job__job_role",
        "job__job_location",
        "job__required_skills",
        "job__experience_required",
        "job__application_deadline",
        "saved_at",
    )[:MAX_APPLICATION_RESULTS]
    application_count = application_query.count()
    matching_application_count = matching_application_query.count()

    def application_record(application):
        return {
            "job_title": application["job__job_title"],
            "company": application["job__company_name"],
            "role": application["job__job_role"],
            "location": application["job__job_location"],
            "applied_at": application["applied_at"].isoformat(),
            "recorded_status": application["status"],
            "status": application["status"],
        }

    facts = {
        "latest_active_jobs_total": latest_job_query.count(),
        "matching_active_jobs_total": matching_job_query.count(),
        "general_active_listing_request": general_listing_request,
        "latest_active_jobs": [
            _job_record(job) for job in latest_jobs
        ],
        "matching_active_jobs": [
            _job_record(job, include_description=True) for job in matching_jobs
        ],
        "my_applications": [
            application_record(application) for application in applications
        ],
        "matching_my_applications": [
            application_record(application) for application in matching_applications
        ],
        "my_applications_total": application_count,
        "my_applications_returned": min(
            application_count,
            MAX_APPLICATION_RESULTS,
        ),
        "matching_my_applications_total": matching_application_count,
        "my_saved_jobs": [
            {
                "job_title": saved_job["job__job_title"],
                "company": saved_job["job__company_name"],
                "role": saved_job["job__job_role"],
                "location": saved_job["job__job_location"],
                "required_skills": saved_job["job__required_skills"],
                "experience_required": saved_job["job__experience_required"],
                "application_deadline": (
                    saved_job["job__application_deadline"].isoformat()
                    if saved_job["job__application_deadline"] else None
                ),
                "saved_at": saved_job["saved_at"].isoformat(),
            }
            for saved_job in saved_jobs
        ],
        "my_saved_jobs_total": saved_job_query.count(),
        "my_saved_jobs_returned": min(
            saved_job_query.count(),
            MAX_APPLICATION_RESULTS,
        ),
        "contextual_job_applied": (
            application_query.filter(job_id=contextual_job_ids[0]).exists()
            if contextual_job_ids and len(contextual_job_ids) == 1 else None
        ),
        "profile_matching": (
            "No candidate skills, qualifications, or preferred-location profile "
            "fields exist in the database. Match jobs only against details the "
            "job seeker shares in the current conversation."
        ),
        "application_workflow": (
            "Job seekers apply using the Apply Now control on a Jobify job listing "
            "or details page. The assistant is read-only and cannot submit an "
            "application."
        ),
    }
    if _is_fresher_request(question):
        facts.update(
            _fresher_recommendation_facts(question, contextual_job_ids)
        )
    return facts


def build_chat_context(customer_id, question, history=None):
    """Retrieve role-scoped, non-sensitive facts using the existing ORM models."""
    question = _validate_question(question)
    role = _get_customer_role(customer_id)
    contextual_job_ids = (
        _resolve_contextual_jobs(role, history, question)
        if _has_contextual_reference(question)
        else []
    )
    facts = (
        _admin_context(question, contextual_job_ids)
        if role == "admin"
        else _user_context(customer_id, question, contextual_job_ids)
    )
    return {"role": role, "facts": facts}


def _format_jobs(jobs):
    if not jobs:
        return "No matching job records were returned."

    lines = []
    for job in jobs:
        title = job.get("title") or "Untitled job"
        company = job.get("company") or "Company not listed"
        details = [f"- {title} at {company}"]
        if job.get("location"):
            details.append(f"Location: {job['location']}")
        if job.get("required_skills"):
            details.append(f"Skills: {job['required_skills']}")
        if job.get("experience_required"):
            details.append(f"Experience: {job['experience_required']}")
        if job.get("application_deadline"):
            details.append(f"Application deadline: {job['application_deadline']}")
        if job.get("applications") is not None:
            details.append(f"Applications: {job['applications']}")
        if job.get("match_reason"):
            details.append(job["match_reason"])
        lines.append(" | ".join(details))
    return "\n".join(lines)


def _database_factual_answer(question, context):
    role = context["role"]
    facts = context["facts"]
    question_lower = question.casefold()
    asks_count = bool(re.search(
        r"\b(?:how many|count|number of|total|statistics|stats)\b",
        question_lower,
    ))
    asks_admin_statistics = asks_count and bool(re.search(
        r"\b(?:jobs?|applications?|users?|job seekers?)\b",
        question_lower,
    ))
    asks_application = bool(re.search(
        r"\bapplications?\b|\bapplied jobs?\b|\bapplied\b",
        question_lower,
    ))

    if _is_private_customer_data_request(question):
        if role != "admin":
            return (
                "Only Admin accounts may access administrative data, and this "
                "assistant does not disclose individual users' private "
                "application or contact details."
            )
        return (
            "This assistant does not disclose individual users' private "
            "application or contact details. I can provide authorized "
            "aggregate application statistics instead."
        )

    if _is_application_decision_count_request(question):
        if role != "admin":
            return (
                "Admin-wide application decision counts are restricted to Admin "
                "accounts. You can review your own application statuses in your "
                "application history."
            )
        return facts["application_status_tracking"]

    if (
        role == "admin"
        and asks_count
        and asks_application
        and facts["matching_jobs_total"]
        and re.search(r"\b(?:for|on)\b", question_lower)
    ):
        return (
            f"Found {facts['matching_jobs_total']} matching job(s):\n"
            + _format_jobs(facts["matching_jobs"])
        )

    if role == "admin" and asks_admin_statistics:
        stats = facts["statistics"]
        return (
            f"Verified Jobify totals: {stats['posted_jobs']} jobs posted, "
            f"{stats['registered_job_seekers']} registered job seekers, and "
            f"{stats['applications_received']} applications received. "
            f"{facts['application_status_tracking']}"
        )

    if (
        role == "admin"
        and asks_application
        and re.search(r"\b(?:latest|recent|summary|summarize)\b", question_lower)
    ):
        applications = facts["recent_applications"]
        if not applications:
            return "There are no application records in Jobify."
        partial = (
            f" (showing {facts['recent_applications_returned']} of "
            f"{facts['recent_applications_total']})"
            if facts["recent_applications_returned"]
            < facts["recent_applications_total"]
            else ""
        )
        return (
            f"Recent Jobify application submissions{partial} "
            f"({facts['recent_applications_total']} total):\n"
            + "\n".join(
                f"- {application['job_title']} at {application['company']} "
                f"(submitted {application['applied_at']})"
                for application in applications
            )
        )

    if role == "user" and asks_admin_statistics and not (
        "my" in question_lower or "i " in question_lower
    ):
        return (
            "Admin-wide job, user, and application statistics are only available "
            "to Admin accounts. Your personal application count is available by "
            "asking how many jobs you have applied to."
        )

    if role == "user" and asks_application and (
        "my" in question_lower
        or "i " in question_lower
        or "have i" in question_lower
        or "did i" in question_lower
    ):
        contextual_applied = facts.get("contextual_job_applied")
        if contextual_applied is not None and _has_contextual_reference(question):
            job = (facts.get("matching_active_jobs") or [{}])[0]
            title = job.get("title", "that job")
            return (
                f"You {'have' if contextual_applied else 'have not'} applied "
                f"for {title}."
            )

        if asks_count:
            count = facts["my_applications_total"]
            if count == 0:
                return "You have no job applications recorded in Jobify."
            return f"You have applied to {count} job(s) in Jobify."

        if (
            "applied" in question_lower
            and facts["matching_active_jobs_total"] == 1
        ):
            job = facts["matching_active_jobs"][0]
            applied = any(
                application["job_title"] == job["title"]
                and application["company"] == job["company"]
                for application in facts["matching_my_applications"]
            )
            return (
                f"You {'have' if applied else 'have not'} applied for "
                f"{job['title']} at {job['company']}."
            )

        if "status" in question_lower:
            applications = facts["matching_my_applications"]
            if not applications:
                if facts["my_applications_total"] == 0:
                    return (
                        "You have no applications recorded in Jobify, so there "
                        "is no application status to report."
                    )
                if not _search_terms(question):
                    applications = facts["my_applications"]
                else:
                    return (
                        "I couldn't find a matching application in your records. "
                        "Check the job title or company and try again."
                    )
            application = applications[0]
            return (
                f"Your application for {application['job_title']} at "
                f"{application['company']} was submitted on "
                f"{application['applied_at']}. Current status: "
                f"{application['status']}."
            )

        if "applied" in question_lower or "application" in question_lower:
            applications = facts["my_applications"]
            if not applications:
                return "You have no job applications recorded in Jobify."
            return (
                f"You have {facts['my_applications_total']} application(s). "
                "The latest recorded applications are:\n"
                + "\n".join(
                    f"- {application['job_title']} at {application['company']} "
                    f"(submitted {application['applied_at']})"
                    for application in applications
                )
            )

    if role == "user" and re.search(
        r"\b(?:saved|bookmarked|shortlisted)\s+jobs?\b"
        r"|\bjobs?\s+(?:i\s+)?saved\b",
        question_lower,
    ):
        saved_jobs = facts["my_saved_jobs"]
        if not saved_jobs:
            return "You have no saved jobs recorded in Jobify."
        details = "\n".join(
            f"- {job['job_title']} at {job['company']} | Role: {job['role']} | "
            f"Location: {job['location']} | Skills: {job['required_skills']} | "
            f"Experience: {job['experience_required']} | "
            f"Application deadline: {job['application_deadline'] or 'not specified'}"
            for job in saved_jobs
        )
        partial = (
            f" (showing {facts['my_saved_jobs_returned']} of "
            f"{facts['my_saved_jobs_total']})"
            if facts["my_saved_jobs_returned"] < facts["my_saved_jobs_total"]
            else ""
        )
        return (
            f"Your saved jobs{partial} "
            f"({facts['my_saved_jobs_total']} total):\n{details}"
        )

    if role == "user" and _is_fresher_request(question):
        recommendation_count = facts["fresher_recommendations_total"]
        as_of = facts["as_of_date"]
        if recommendation_count:
            response = (
                f"Found {recommendation_count} open job(s) suitable for freshers "
                f"as of {as_of}. These listings require 0 years of experience or "
                "explicitly accept freshers; listings with past deadlines are "
                "excluded:\n"
                + _format_jobs(facts["fresher_recommendations"])
            )
            excluded_count = facts["fresher_excluded_for_experience_total"]
            if excluded_count:
                response += (
                    f"\nNot recommended: {excluded_count} matching open "
                    "listing(s) require experience above 0 years.\n"
                    + _format_jobs(facts["fresher_excluded_for_experience"])
                )
            expired_count = facts[
                "fresher_excluded_for_expired_deadline_total"
            ]
            if expired_count:
                response += (
                    f"\nExcluded {expired_count} matching active listing(s) "
                    "because their application deadline passed:\n"
                    + _format_jobs(
                        facts["fresher_excluded_for_expired_deadline"]
                    )
                )
            return response

        open_count = facts["latest_active_jobs_total"]
        excluded_count = facts["fresher_excluded_for_experience_total"]
        expired_count = facts["fresher_excluded_for_expired_deadline_total"]
        explanation = (
            f"No matching open job met the fresher criteria as of {as_of}. "
            f"There are {open_count} open active listing(s) in total."
        )
        if excluded_count:
            explanation += (
                f" {excluded_count} matching open listing(s) require experience "
                "above 0 years and were not recommended."
            )
        if expired_count:
            explanation += (
                f" {expired_count} matching active listing(s) with expired "
                "application deadlines were excluded."
            )
        if facts["fresher_excluded_for_experience"]:
            explanation += "\n" + _format_jobs(
                facts["fresher_excluded_for_experience"]
            )
        if facts["fresher_excluded_for_expired_deadline"]:
            explanation += "\n" + _format_jobs(
                facts["fresher_excluded_for_expired_deadline"]
            )
        return explanation

    if role == "user" and (
        "latest" in question_lower
        or "recent" in question_lower
        or "opportunit" in question_lower
    ):
        jobs = facts["latest_active_jobs"]
        if not jobs:
            return (
                "There are no active job listings with an open application "
                "deadline in Jobify right now."
            )
        return (
            f"Latest open active Jobify listings "
            f"({facts['latest_active_jobs_total']} total):\n{_format_jobs(jobs)}"
        )

    if role == "user" and facts.get("general_active_listing_request"):
        jobs = facts["matching_active_jobs"]
        if not jobs:
            return "There are no open active job listings in Jobify right now."
        return (
            f"All open active Jobify listings "
            f"({facts['matching_active_jobs_total']} total):\n"
            + _format_jobs(jobs)
        )

    if role == "user" and (
        "profile" in question_lower or "recommend" in question_lower
    ):
        jobs = facts["latest_active_jobs"]
        response = (
            "Jobify does not store candidate skills, qualifications, or preferred "
            "location in a profile, so I cannot claim a profile-based match."
        )
        if jobs:
            response += (
                " Here are current open listings to review:\n"
                + _format_jobs(jobs)
            )
        else:
            response += " There are no active listings with open deadlines right now."
        return response

    if role == "user" and asks_application and (
        "application" in question_lower or "applied" in question_lower
    ):
        count = facts["my_applications_total"]
        if count == 0:
            return "You have no job applications recorded in Jobify."
        return f"You have {count} application(s) recorded in Jobify."

    matching_jobs = (
        facts.get("matching_jobs", [])
        if role == "admin"
        else facts.get("matching_active_jobs", [])
    )
    matching_total = (
        facts.get("matching_jobs_total", 0)
        if role == "admin"
        else facts.get("matching_active_jobs_total", 0)
    )

    if role == "admin" and (
        "most applications" in question_lower
        or "highest number of applications" in question_lower
        or "top job" in question_lower
    ):
        return (
            "Jobs ranked by recorded application count:\n"
            + _format_jobs(facts["most_applied_jobs"])
        )

    if matching_jobs and (
        _has_contextual_reference(question)
        or re.search(
            r"\b(?:skills?|experience|eligibility|requirements?|deadline|"
            r"applied|applications?|jobs?|positions?|roles?|openings?|"
            r"listings?|vacancies)\b",
            question_lower,
        )
    ):
        if role == "admin" and asks_application:
            return (
                f"Found {matching_total} matching job(s):\n"
                + _format_jobs(matching_jobs)
            )
        if role == "user" and asks_application and matching_total == 1:
            job = matching_jobs[0]
            applied = any(
                application["job_title"] == job["title"]
                and application["company"] == job["company"]
                for application in facts["matching_my_applications"]
            )
            return (
                f"You {'have' if applied else 'have not'} applied for "
                f"{job['title']} at {job['company']}."
            )
        return (
            f"Found {matching_total} matching "
            f"{'job' if matching_total == 1 else 'jobs'}:\n"
            + _format_jobs(matching_jobs)
        )

    if role == "user" and re.search(
        r"\b(?:jobs?|positions?|roles?|openings?|listings?|vacancies|"
        r"skills?|eligibility|experience)\b",
        question_lower,
    ):
        return (
            "No open active job matched those search terms. The search uses "
            "current active listings with no deadline or a deadline that has "
            "not passed. Try a job title, company, skill, or location."
        )

    if role == "admin" and (
        "latest" in question_lower or "recent" in question_lower
    ):
        jobs = facts["latest_jobs"]
        return (
            "Latest job postings:\n" + _format_jobs(jobs)
            if jobs else "There are no job postings in Jobify."
        )

    if role == "user" and (
        "apply" in question_lower and "how" in question_lower
    ):
        return facts["application_workflow"]

    return None


def _is_general_guidance_request(question):
    question_lower = question.casefold()
    if re.search(
        r"\b(?:interviews?|mock interview|coding questions?|coding exercises?)\b",
        question_lower,
    ):
        return True

    asks_technical_explanation = bool(re.search(
        r"\b(?:explain|teach|learn|learning|difference between|what is|what are|"
        r"how does|how do|how can|concepts?|beginner[- ]level)\b",
        question_lower,
    ))
    mentions_technical_topic = bool(re.search(
        r"\b(?:python|sql|django|html|css|javascript|oop|object[- ]oriented|"
        r"programming|inner join|left join|tuple|list)\b",
        question_lower,
    ))
    asks_about_job_record = bool(re.search(
        r"\b(?:job|jobs|position|positions|application|applications|deadline|"
        r"company|employer|qualification|qualifications|salary|location)\b",
        question_lower,
    )) or _has_contextual_reference(question)
    return (
        asks_technical_explanation
        and mentions_technical_topic
        and not asks_about_job_record
    )


def _is_job_data_request(question):
    return bool(re.search(
        r"\b(?:jobs?|positions?|applications?|saved|bookmarked|applied|"
        r"users?|candidates?|statistics|stats|admin)\b",
        question.casefold(),
    )) or _has_contextual_reference(question)


def _is_general_guidance_follow_up(question, history):
    if _is_general_guidance_request(question):
        return True
    if _is_job_data_request(question):
        return False

    for message in reversed(history):
        if message["role"] != "user":
            continue
        previous_question = message["content"]
        if _is_general_guidance_request(previous_question):
            return True
        if _is_job_data_request(previous_question):
            return False
    return False


def _ollama_configuration():
    base_url = os.environ.get(
        "JOBIFY_OLLAMA_URL",
        "http://127.0.0.1:11434",
    ).strip()
    model = os.environ.get("JOBIFY_OLLAMA_MODEL", "qwen2.5:3b").strip()
    try:
        timeout = float(os.environ.get("JOBIFY_OLLAMA_TIMEOUT", "90"))
        parsed_url = urlsplit(base_url)
        hostname = parsed_url.hostname
        parsed_url.port
    except (TypeError, ValueError) as exc:
        raise ChatbotError("The local Ollama settings are invalid.") from exc

    if (
        parsed_url.scheme not in ("http", "https")
        or hostname not in ("localhost", "127.0.0.1", "::1")
        or parsed_url.username is not None
        or parsed_url.password is not None
        or parsed_url.path not in ("", "/")
        or parsed_url.query
        or parsed_url.fragment
    ):
        raise ChatbotError(
            "Jobify AI is configured for local Ollama only. "
            "Set JOBIFY_OLLAMA_URL to a localhost Ollama address."
        )
    if not model or len(model) > 100:
        raise ChatbotError("Set JOBIFY_OLLAMA_MODEL to a valid local model name.")
    if not 1 <= timeout <= 300:
        raise ChatbotError("JOBIFY_OLLAMA_TIMEOUT must be between 1 and 300 seconds.")

    return f"{base_url.rstrip('/')}/api/chat", model, timeout


def _normalize_history(history):
    if not isinstance(history, list):
        return []

    normalized = []
    for message in history[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        content = message.get("content")
        if role in ("user", "assistant") and isinstance(content, str):
            normalized.append({
                "role": role,
                "content": content[:MAX_QUESTION_LENGTH],
            })
    return normalized


def _guidance_history(history):
    guidance_messages = []
    pending_user_message = None
    guidance_conversation = False
    for message in history:
        if message["role"] == "user":
            pending_user_message = message
            if _is_general_guidance_request(message["content"]):
                guidance_conversation = True
            elif _is_job_data_request(message["content"]):
                guidance_conversation = False
        elif message["role"] == "assistant" and pending_user_message:
            if guidance_conversation:
                guidance_messages.extend((pending_user_message, message))
            pending_user_message = None
    return guidance_messages[-MAX_HISTORY_MESSAGES:]


def _requested_item_count(question):
    match = re.search(
        r"\b(\d{1,2})\b(?:\s+\w+){0,5}\s+\bquestions?\b",
        question,
        re.IGNORECASE,
    )
    if not match:
        return None
    count = int(match.group(1))
    return count if 1 <= count <= 20 else None


def _is_mock_interview_request(question):
    question_lower = question.casefold()
    return bool(
        re.search(r"\bmock interview\b", question_lower)
        and re.search(r"\b(?:start|begin|run|conduct)\b", question_lower)
    )


def _ollama_response(question, history):
    endpoint, model, timeout = _ollama_configuration()
    requested_count = _requested_item_count(question)
    mock_interview = _is_mock_interview_request(question)
    exact_count_instruction = (
        f"Return exactly {requested_count} numbered questions, from 1 to "
        f"{requested_count}, with no extra questions."
        if requested_count else ""
    )
    mock_interview_instruction = (
        "Start a mock interview by asking exactly one relevant interview "
        "question. Do not include an answer, hints, or another question. "
        "After the question, briefly invite the user to answer and then wait."
        if mock_interview else ""
    )
    examples_requested = bool(
        re.search(r"\bwith examples?\b", question, re.IGNORECASE)
    )
    oop_examples_requested = (
        examples_requested
        and bool(re.search(r"\b(?:oop|object[- ]oriented)\b", question, re.IGNORECASE))
    )
    requested_content_instruction = ""
    if re.search(r"\bwith answers?\b", question, re.IGNORECASE):
        requested_content_instruction = (
            "Include a concise answer immediately after each requested question."
        )
    elif examples_requested:
        requested_content_instruction = (
            "Include a concrete example for each requested concept. Keep the "
            "answer concise and make every example complete."
        )
    if oop_examples_requested:
        requested_content_instruction += (
            " For broad Python OOP explanations, cover classes and objects, "
            "inheritance, encapsulation, and polymorphism with short examples; "
            "do not begin an extra section unless you can finish it."
        )
    system_prompt = (
        "You are Jobify AI Assistant. Answer interview-preparation and technical "
        "learning questions in a beginner-friendly way. Use accurate, established "
        "technical knowledge; if unsure, say so instead of inventing facts. "
        "Provide answers only when requested. "
        f"{exact_count_instruction} {mock_interview_instruction} "
        f"{requested_content_instruction} "
        "This is general technical guidance, never a request to search or "
        "recommend Jobify jobs. Do not invent listings, counts, application "
        "statuses, user records, or administrative information."
    )
    messages = [
        {"role": "system", "content": system_prompt},
        *history,
        {"role": "user", "content": question},
    ]

    try:
        with requests.Session() as session:
            session.trust_env = False
            response = session.post(
                endpoint,
                json={
                    "model": model,
                    "messages": messages,
                    "stream": False,
                    "options": {
                        "temperature": 0.2,
                        "num_predict": (
                            180 if mock_interview
                            else 1400 if oop_examples_requested
                            else 900 if examples_requested
                            else 700 if requested_count
                            else 320
                        ),
                    },
                },
                timeout=timeout,
            )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise ChatbotError(
            "Jobify AI could not reach local Ollama. Start Ollama and confirm "
            "the configured model is available."
        ) from exc

    try:
        payload = response.json()
    except ValueError as exc:
        raise ChatbotError("Local Ollama returned an invalid response.") from exc

    if not isinstance(payload, dict) or payload.get("error"):
        raise ChatbotError("Local Ollama could not generate a response.")
    message = payload.get("message")
    answer = message.get("content") if isinstance(message, dict) else None
    if not isinstance(answer, str) or not answer.strip():
        raise ChatbotError("Local Ollama returned an empty response.")

    answer = answer.strip()
    if requested_count:
        item_numbers = re.findall(r"(?m)^\s*(\d+)[.)]\s+", answer)
        if item_numbers != [str(number) for number in range(1, requested_count + 1)]:
            raise ChatbotError(
                "The local model did not return exactly "
                f"{requested_count} numbered questions. Please try again."
            )
    if mock_interview and answer.count("?") != 1:
        raise ChatbotError(
            "The local model did not start the mock interview with exactly "
            "one question. Please try again."
        )
    if examples_requested and answer.count("```") % 2:
        raise ChatbotError(
            "Local Ollama returned an incomplete code example. Please try again."
        )
    return answer


def answer_question(customer_id, question, history=None):
    """Route verified Jobify lookups separately from general technical guidance."""
    question = _validate_question(question)
    history = _normalize_history(history)
    if _is_general_guidance_follow_up(question, history):
        _get_customer_role(customer_id)
        return _ollama_response(question, _guidance_history(history))

    context = build_chat_context(customer_id, question, history=history)
    verified_answer = _database_factual_answer(question, context)
    if verified_answer is not None:
        return verified_answer

    return (
        "I couldn't verify an answer from the available Jobify records. "
        "Try asking about current listings, job requirements, your own "
        "applications, or an Admin statistic."
    )
