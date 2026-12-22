import logging
from datetime import datetime, timezone as datetime_timezone
from functools import wraps
from urllib.parse import urlsplit

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.http import (
    HttpResponse,
    HttpResponseForbidden,
    HttpResponseNotAllowed,
)
from django.core.cache import cache
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone

import requests

from .models import AppliedJobs, Customer, Job, JobNotification, SavedJob

ARBEITNOW_API_URL = "https://arbeitnow.com/api/job-board-api"
ARBEITNOW_CACHE_KEY = "arbeitnow_jobs"
ARBEITNOW_CACHE_TIMEOUT = 15 * 60

logger = logging.getLogger(__name__)


def _session_customer(request):
    customer_id = request.session.get("customer_id")
    if customer_id is None:
        return None

    customer = Customer.objects.filter(pk=customer_id).first()
    if (
        customer is None
        or request.session.get("username") != customer.username
        or request.session.get("role") != customer.role
    ):
        request.session.flush()
        return None
    return customer


def _role_required(role, require_matching_username=False):
    def decorate(view):
        @wraps(view)
        def guarded_view(request, *args, **kwargs):
            customer = _session_customer(request)
            if customer is None:
                return redirect("open_signin")
            if customer.role != role:
                return HttpResponseForbidden("You are not authorized to view this page.")
            if (
                require_matching_username
                and kwargs.get("username") != customer.username
            ):
                return HttpResponseForbidden(
                    "You are not authorized to access this account's data."
                )
            request.jobify_customer = customer
            return view(request, *args, **kwargs)

        return guarded_view

    return decorate


admin_required = _role_required("admin")
user_required = _role_required("user", require_matching_username=True)


def _get_arbeitnow_jobs():
    cached_jobs = cache.get(ARBEITNOW_CACHE_KEY)
    if cached_jobs is not None:
        return cached_jobs

    response = requests.get(ARBEITNOW_API_URL, timeout=5)
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Arbeitnow returned an unexpected response.")

    jobs = []
    for item in payload["data"]:
        if not isinstance(item, dict):
            continue

        title = item.get("title")
        company_name = item.get("company_name")
        job_url = item.get("url")
        if not all(
            isinstance(value, str) and value.strip()
            for value in (title, company_name, job_url)
        ):
            continue

        try:
            parsed_url = urlsplit(job_url)
        except ValueError:
            continue
        if parsed_url.scheme not in ("http", "https") or not parsed_url.netloc:
            continue

        tags = item.get("tags")
        job_types = item.get("job_types")
        created_at = item.get("created_at")
        if isinstance(created_at, (int, float)) and not isinstance(created_at, bool):
            try:
                created_at = datetime.fromtimestamp(
                    created_at,
                    tz=datetime_timezone.utc,
                )
            except (OverflowError, OSError, ValueError):
                created_at = None

        jobs.append({
            "title": title,
            "company_name": company_name,
            "location": item.get("location") or "Not specified",
            "tags": [str(tag) for tag in tags] if isinstance(tags, list) else [],
            "job_types": (
                [str(job_type) for job_type in job_types]
                if isinstance(job_types, list) else []
            ),
            "remote": item.get("remote") is True,
            "created_at": created_at,
            "url": job_url,
        })

    cache.set(ARBEITNOW_CACHE_KEY, jobs, ARBEITNOW_CACHE_TIMEOUT)
    return jobs


# Create your views here.
def index(request):
    return render(request,'delivery/index.html')

def open_signup(request):
    return render(request,'delivery/signup.html')

def signup(request):
    if request.method == "POST":
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        email = (request.POST.get("email") or "").strip()
        mobile = (request.POST.get("mobile") or "").strip()
        address = (request.POST.get("address") or "").strip()
        if not all((username, password, email, mobile, address)):
            return HttpResponse("All fields are required.", status=400)
        if Customer.objects.filter(username=username).exists():
            return HttpResponse("Duplicate username", status=409)
        try:
            validate_password(password)
        except ValidationError as exc:
            return HttpResponse(" ".join(exc.messages), status=400)

        customer = Customer(
            username=username,
            email=email,
            mobile=mobile,
            address=address,
            role="user",
        )
        customer.set_password(password)
        customer.save()
        return redirect("open_signin")

    return render(request, 'delivery/signin.html')

def open_signin(request):
    return render(request,'delivery/signin.html')

def signin(request):
    if request.method == 'POST':
        username = (request.POST.get("username") or "").strip()
        password = request.POST.get("password") or ""
        customer = Customer.objects.filter(username=username).first()
        if customer is None or not customer.check_password(password):
            return HttpResponse("Invalid username or password", status=401)

        request.session.flush()
        request.session["customer_id"] = customer.pk
        request.session["username"] = customer.username
        request.session["role"] = customer.role
        if customer.role == "admin":
            return redirect("admin_home")
        if customer.role == "user":
            return redirect("job_seeker_home", username=customer.username)
        request.session.flush()
        return HttpResponseForbidden("This account role is not permitted.")

    return redirect('open_signin')

def signout(request):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    request.session.flush()
    return redirect('open_signin')


@admin_required
def open_add_job(request):
    return render(request,'delivery/add_job.html')

@admin_required
def add_job(request):

    if request.method == 'POST':
        customer = request.jobify_customer

        job_title = request.POST.get('job_title')
        company_name = request.POST.get('company_name')
        job_description = request.POST.get('job_description')
        job_role = request.POST.get('job_role')
        required_skills = request.POST.get('required_skills')
        experience_required = request.POST.get('experience_required')
        job_location = request.POST.get('job_location')
        employment_type = request.POST.get('employment_type')
        salary_package = request.POST.get('salary_package')
        number_of_openings = request.POST.get('number_of_openings')
        application_deadline = request.POST.get('application_deadline')
        job_status = request.POST.get('job_status')
        apply_link = request.POST.get('apply_link')
        company_logo = request.POST.get('company_logo')

        # Check duplicate company and job title
        if JobNotification.objects.filter(
            company_name=company_name,
            job_title=job_title
        ).exists():
            return HttpResponse("This job already exists for this company!")

        # Create job notification
        JobNotification.objects.create(
            job_title=job_title,
            company_name=company_name,
            job_description=job_description,
            job_role=job_role,
            required_skills=required_skills,
            experience_required=experience_required,
            job_location=job_location,
            employment_type=employment_type,
            salary_package=salary_package,
            number_of_openings=number_of_openings,
            application_deadline=application_deadline,
            job_status=job_status,
            apply_link=apply_link,
            company_logo=company_logo,
            posted_by=customer,
            verification_status="Pending",
        )

        return HttpResponse("Job notification added successfully!")

    return redirect('admin_home')

@admin_required
def admin_home(request):
    return render(request, 'delivery/admin_home.html')


@admin_required
def show_job(request):
    jobs = JobNotification.objects.all()
    return render(request,'delivery/show_job.html', {
        'jobList':jobs
    })

@admin_required
def open_update_job(request,job_id):
    try:
        job = JobNotification.objects.get(id = job_id)
        return render(request, 'delivery/update_job.html', {'job':job})
    except JobNotification.DoesNotExist:
        return HttpResponse("Job not found.")

@admin_required
def update_job(request, job_id):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])

    job = get_object_or_404(JobNotification, id=job_id)

    job.job_title = request.POST.get('job_title')
    job.company_name = request.POST.get('company_name')
    job.job_description = request.POST.get('job_description')
    job.job_role = request.POST.get('job_role')
    job.required_skills = request.POST.get('required_skills')
    job.experience_required = request.POST.get('experience_required')
    job.job_location = request.POST.get('job_location')
    job.employment_type = request.POST.get('employment_type')
    job.salary_package = request.POST.get('salary_package')
    job.number_of_openings = request.POST.get('number_of_openings')
    job.application_deadline = request.POST.get('application_deadline') or None
    job.job_status = request.POST.get('job_status')
    job.apply_link = request.POST.get('apply_link')
    job.company_logo = request.POST.get('company_logo')
    job.save()
    return redirect('show_job')


@admin_required
def delete_job(request, job_id):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    job = get_object_or_404(Job, id=job_id)
    job.delete()
    return redirect('show_job')

@admin_required
def manage_job(request,job_id):
    # Get the selected job
    selected_job = get_object_or_404(Job, id=job_id)
    # Get all jobs belonging to the selected company
    all_jobs = Job.objects.filter(
        company_name=selected_job.company_name).order_by('-id')
    # Search by job title
    search = request.GET.get('search', '')
    if search:
        all_jobs = all_jobs.filter(job_title__icontains=search)
    # Filter by location
    location = request.GET.get('location', '')
    if location:
        all_jobs = all_jobs.filter(job_location__icontains=location)
    # Filter by employment type
    employment = request.GET.get('employment', '')
    if employment:
        all_jobs = all_jobs.filter(employment_type=employment)
    # Filter by experience
    experience = request.GET.get('experience', '')
    if experience:
        all_jobs = all_jobs.filter(
            experience_required__icontains=experience
        )
    # Filter by job status
    status = request.GET.get('status', '')
    if status:
        all_jobs = all_jobs.filter(job_status=status)
    # Company statistics (not affected by filters)
    company_all_jobs = Job.objects.filter(
        company_name=selected_job.company_name
    )
    total_jobs = company_all_jobs.count()
    active_jobs = company_all_jobs.filter(job_status='Active').count()
    inactive_jobs = company_all_jobs.filter(job_status='Closed').count()
    # Job expiry alerts
    today = timezone.localdate()
    expiring_jobs = []
    for j in company_all_jobs:
        if j.application_deadline:
            deadline = j.application_deadline
            if hasattr(deadline, 'date'):
                deadline = deadline.date()
            days_left = (deadline - today).days
            if 0 <= days_left <= 3 and j.job_status == 'Active':
                expiring_jobs.append({
                    'job': j,
                    'days_left': days_left
                })
    context = {
        'company_name': selected_job.company_name,
        'jobs': all_jobs,
        'total_jobs': total_jobs,
        'active_jobs': active_jobs,
        'inactive_jobs': inactive_jobs,
        'expiring_jobs': expiring_jobs,
        'search': search,
        'location': location,
        'employment': employment,
        'experience': experience,
        'status': status,
    }
    return render(request, 'delivery/manage_job.html', context)

@user_required
def job_seeker_home(request, username):
    """Display the job seeker home page with customer details and jobs."""
    customer = request.jobify_customer

    today = timezone.localdate()
    jobs = JobNotification.objects.filter(
        job_status="Active",
        verification_status="Approved",
    ).filter(
        Q(application_deadline__isnull=True)
        | Q(application_deadline__gte=today)
    )
    query = request.GET.get("q", "").strip()
    location = request.GET.get("location", "").strip()
    skills = request.GET.get("skills", "").strip()
    experience = request.GET.get("experience", "").strip()
    employment_type = request.GET.get("employment_type", "All").strip()
    if query:
        jobs = jobs.filter(
            Q(job_title__icontains=query)
            | Q(company_name__icontains=query)
            | Q(job_role__icontains=query)
        )
    if location:
        jobs = jobs.filter(job_location__icontains=location)
    if skills:
        jobs = jobs.filter(required_skills__icontains=skills)
    if experience:
        jobs = jobs.filter(experience_required__icontains=experience)
    if employment_type and employment_type != "All":
        jobs = jobs.filter(employment_type=employment_type)
    jobs = jobs.order_by("-posted_date")

    try:
        arbeitnow_jobs = _get_arbeitnow_jobs()
        arbeitnow_error = False
    except (requests.RequestException, ValueError) as exc:
        logger.warning("Unable to load jobs from Arbeitnow: %s", exc)
        arbeitnow_jobs = []
        arbeitnow_error = True

    return render(
        request,
        'delivery/job_seeker_home.html',
        {
            'customer': customer,
            'job': jobs,
            'username': customer.username,
            'q': query,
            'location': location,
            'skills': skills,
            'experience': experience,
            'employment_type': employment_type,
            'saved_jobs': set(
                SavedJob.objects.filter(customer=customer)
                .values_list("job_id", flat=True)
            ),
            'applied_jobs_ids': set(
                AppliedJobs.objects.filter(customer=customer)
                .values_list("job_id", flat=True)
            ),
            'arbeitnow_jobs': arbeitnow_jobs,
            'arbeitnow_error': arbeitnow_error,
        }
    )

@user_required
def job_details(request, job_id, username):
    """Display complete details of a selected job notification."""

    job = get_object_or_404(
        JobNotification,
        id=job_id
    )

    return render(
        request,
        'delivery/job_details.html',
        {
            'job': job,
            'username': request.jobify_customer.username,
            'is_applied': AppliedJobs.objects.filter(
                customer=request.jobify_customer,
                job=job,
            ).exists(),
            'is_saved': SavedJob.objects.filter(
                customer=request.jobify_customer,
                job=job,
            ).exists(),
        }
    )

@user_required
def save_job(request, job_id, username):
    """Save a job notification for a specific user."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    job = get_object_or_404(JobNotification, id=job_id)
    SavedJob.objects.get_or_create(customer=request.jobify_customer, job=job)
    return redirect("saved_jobs", username=request.jobify_customer.username)

@user_required
def saved_jobs(request, username):
    """Display all saved jobs for a specific user."""
    customer = request.jobify_customer
    saved_entries = (
        SavedJob.objects.filter(customer=customer)
        .select_related("job")
        .order_by("-saved_at")
    )
    return render(request,'delivery/saved_jobs.html',
        {
            'saved_entries': saved_entries,
            'username': customer.username
        }
    )

@user_required
def remove_saved_job(request, saved_id, username):
    """Remove a saved job notification for a specific user."""
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    saved_job = get_object_or_404(
        SavedJob,
        id=saved_id,
        customer=request.jobify_customer,
    )
    saved_job.delete()
    return redirect("saved_jobs", username=request.jobify_customer.username)

@user_required
def apply_job(request, job_id, username):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    job = get_object_or_404(JobNotification, id=job_id)
    if (
        job.job_status != "Active"
        or (
            job.application_deadline is not None
            and job.application_deadline < timezone.localdate()
        )
    ):
        return HttpResponse(
            "This job is no longer accepting applications.",
            status=409,
        )
    AppliedJobs.objects.get_or_create(customer=request.jobify_customer, job=job)
    return redirect("application_history", username=request.jobify_customer.username)

@user_required
def application_history(request, username):
    customer = request.jobify_customer
    applied_jobs = (
        AppliedJobs.objects
        .filter(customer=customer)
        .select_related('job')
        .order_by('-applied_at')
    )
    return render(request, 'delivery/applications.html',
                  {'applied_jobs': applied_jobs, 'username': username})

@user_required
def apply_all_saved_jobs(request, username):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    customer = request.jobify_customer
    saved_entries = SavedJob.objects.filter(customer=customer).select_related("job")
    for entry in saved_entries:
        if (
            entry.job.job_status == "Active"
            and (
                entry.job.application_deadline is None
                or entry.job.application_deadline >= timezone.localdate()
            )
        ):
            AppliedJobs.objects.get_or_create(customer=customer, job=entry.job)
    return redirect("application_history", username=customer.username)


@admin_required
def show_applications(request):
    applications = (
        AppliedJobs.objects
        .select_related('customer', 'job')
        .order_by('-applied_at')
    )
    return render(
        request,
        'delivery/applications.html',
        {
            'applied_jobs': applications,
            'is_admin_view': True,
        }
    )


@admin_required
def show_application(request, application_id):
    application = get_object_or_404(
        AppliedJobs.objects.select_related('customer', 'job'),
        id=application_id,
    )
    return render(
        request,
        'delivery/applications.html',
        {
            'applied_jobs': [application],
            'username': application.customer.username,
            'is_admin_view': True,
        }
    )
