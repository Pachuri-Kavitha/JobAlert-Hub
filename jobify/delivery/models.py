from django.contrib.auth.hashers import check_password, make_password
from django.db import models
from django.utils import timezone

# Create your models here.
class Customer(models.Model):

    ROLE_CHOICES = (
        ('admin', 'Admin'),
        ('user', 'User'),
    )

    username = models.CharField(max_length=20)
    password = models.CharField(max_length=128)
    email = models.CharField(max_length=254)
    mobile = models.CharField(max_length=10)
    address = models.CharField(max_length=50)
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    role = models.CharField(
        max_length=10,
        choices=ROLE_CHOICES,
        default='user'
    )

    def __str__(self):
        return self.username

    def set_password(self, raw_password):
        self.password = make_password(raw_password)

    def check_password(self, raw_password):
        return check_password(raw_password, self.password)

    @property
    def is_admin(self):
        return self.role == "admin"


class CandidateProfile(models.Model):
    customer = models.OneToOneField(
        Customer,
        on_delete=models.CASCADE,
        related_name="candidate_profile",
    )
    full_name = models.CharField(max_length=100, blank=True)
    education = models.TextField(blank=True)
    skills = models.TextField(blank=True)
    experience = models.CharField(max_length=100, blank=True)
    preferred_role = models.CharField(max_length=150, blank=True)
    preferred_location = models.CharField(max_length=150, blank=True)
    resume = models.FileField(upload_to="resumes/", blank=True)
    github_url = models.URLField(max_length=500, blank=True)
    linkedin_url = models.URLField(max_length=500, blank=True)
    certificates = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Profile for {self.customer.username}"


class JobNotification(models.Model):
    EMPLOYMENT_TYPES = (
        ('Full-Time','Full-Time'),
        ('Part-Time', 'Part-Time'),
        ('Internship', 'Internship'),
    )
    STATUS_CHOICES = (
        ('Active','Active'),
        ('Closed', 'Closed'),
    )
    VERIFICATION_CHOICES = (
        ('Pending', 'Pending'),
        ('Approved', 'Approved'),
        ('Rejected', 'Rejected'),
    )

    job_title = models.CharField(max_length=200)
    company_name = models.CharField(max_length=200)
    job_description = models.TextField()
    job_role = models.CharField(max_length=150)
    required_skills = models.CharField(max_length=300)
    experience_required = models.CharField(max_length=100)
    job_location = models.CharField(max_length=150)
    employment_type = models.CharField(max_length=50, choices=EMPLOYMENT_TYPES, default='FULL-TIME')
    salary_package = models.CharField(max_length=100)
    application_deadline = models.DateField(null=True, blank=True)
    number_of_openings = models.IntegerField(default=1)
    apply_link = models.URLField(max_length=500,blank=True, default='')
    posted_date = models.DateTimeField(auto_now_add=True)
    job_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='Active')
    company_logo = models.URLField(max_length=500, blank=True, default='https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=400&q=80')
    posted_by = models.ForeignKey(Customer, on_delete=models.SET_NULL,null=True,blank=True, related_name='posted_jobs')
    verification_status = models.CharField(
        max_length=20,
        choices=VERIFICATION_CHOICES,
        default='Approved',
    )
    suspicious_flag = models.BooleanField(default=False)
    suspicious_reason = models.TextField(blank=True)
    verified_by = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='verified_jobs',
    )
    verified_at = models.DateTimeField(null=True, blank=True)

Job = JobNotification

class SavedJob(models.Model):
    job = models.ForeignKey(JobNotification, on_delete=models.CASCADE, related_name='saved_by_customers')
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='saved_jobs')
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('customer','job') # ensure a customer can save a job only once

    def __str__(self):
        return f"{self.customer.username} saved {self.job.job_title}"


class AppliedJobs(models.Model):
    STATUS_CHOICES = (
        ("Applied", "Applied"),
        ("Under Review", "Under Review"),
        ("Shortlisted", "Shortlisted"),
        ("Interview Scheduled", "Interview Scheduled"),
        ("Rejected", "Rejected"),
        ("Selected", "Selected"),
    )

    job = models.ForeignKey(JobNotification, on_delete=models.CASCADE, related_name='applications')
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='applied_jobs')
    applied_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="Applied",
    )
    admin_notes = models.TextField(blank=True)

    class Meta:
        unique_together = ('customer','job') # ensure a customer can apply for a job only once
    def __str__(self):
        return f"{self.customer.username} applied for {self.job.job_title}"


class ResumeAnalysis(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='resume_analyses')
    resume = models.FileField(upload_to='resume_analyses/', blank=True)
    extracted_text = models.TextField(blank=True)
    quality_score = models.PositiveSmallIntegerField(default=0)
    skills = models.JSONField(default=list, blank=True)
    education = models.TextField(blank=True)
    experience = models.TextField(blank=True)
    projects = models.JSONField(default=list, blank=True)
    certifications = models.JSONField(default=list, blank=True)
    suggestions = models.JSONField(default=list, blank=True)
    missing_skills = models.JSONField(default=list, blank=True)
    job_match_score = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)


class CareerRoadmap(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='career_roadmaps')
    target_role = models.CharField(max_length=150)
    required_skills = models.JSONField(default=list, blank=True)
    learning_path = models.JSONField(default=list, blank=True)
    weekly_plan = models.JSONField(default=list, blank=True)
    projects = models.JSONField(default=list, blank=True)
    practice_tasks = models.JSONField(default=list, blank=True)
    progress = models.JSONField(default=dict, blank=True)
    completion_percentage = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class MockInterview(models.Model):
    INTERVIEW_TYPES = (
        ('Technical', 'Technical'),
        ('HR', 'HR'),
        ('Python', 'Python'),
        ('SQL', 'SQL'),
        ('Django', 'Django'),
        ('Web', 'HTML/CSS/JavaScript'),
        ('Role-based', 'Role-based'),
    )
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='mock_interviews')
    interview_type = models.CharField(max_length=30, choices=INTERVIEW_TYPES)
    role = models.CharField(max_length=150, blank=True)
    questions = models.JSONField(default=list, blank=True)
    final_score = models.PositiveSmallIntegerField(default=0)
    feedback = models.TextField(blank=True)
    completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class InterviewResponse(models.Model):
    interview = models.ForeignKey(MockInterview, on_delete=models.CASCADE, related_name='responses')
    question = models.CharField(max_length=500)
    answer = models.TextField()
    score = models.PositiveSmallIntegerField(default=0)
    feedback = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class CodingAssessment(models.Model):
    LANGUAGES = (
        ('Python', 'Python'),
        ('SQL', 'SQL'),
        ('Java', 'Java'),
        ('JavaScript', 'JavaScript'),
    )
    DIFFICULTIES = (
        ('Easy', 'Easy'),
        ('Medium', 'Medium'),
        ('Hard', 'Hard'),
    )
    language = models.CharField(max_length=20, choices=LANGUAGES)
    difficulty = models.CharField(max_length=10, choices=DIFFICULTIES)
    title = models.CharField(max_length=200)
    questions = models.JSONField(default=list)
    time_limit_minutes = models.PositiveIntegerField(default=15)


class AssessmentResult(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='assessment_results')
    assessment = models.ForeignKey(CodingAssessment, on_delete=models.CASCADE, related_name='results')
    answers = models.JSONField(default=dict)
    score = models.PositiveSmallIntegerField(default=0)
    total_points = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)


class CoverLetter(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='cover_letters')
    job = models.ForeignKey(JobNotification, on_delete=models.SET_NULL, null=True, blank=True)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


class SkillGapAnalysis(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='skill_gap_analyses')
    job = models.ForeignKey(JobNotification, on_delete=models.CASCADE)
    existing_skills = models.JSONField(default=list)
    matching_skills = models.JSONField(default=list)
    missing_skills = models.JSONField(default=list)
    match_percentage = models.PositiveSmallIntegerField(default=0)
    recommendations = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)


class JobComparison(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='job_comparisons')
    name = models.CharField(max_length=150, default='Job comparison')
    jobs = models.ManyToManyField(JobNotification, related_name='comparisons')
    created_at = models.DateTimeField(auto_now_add=True)


class ApplicationReminder(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='application_reminders')
    application = models.ForeignKey(
        AppliedJobs,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reminders',
    )
    title = models.CharField(max_length=200)
    reminder_date = models.DateField()
    reminder_time = models.TimeField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class PortfolioProject(models.Model):
    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='portfolio_projects')
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    technologies = models.CharField(max_length=300, blank=True)
    github_url = models.URLField(max_length=500, blank=True)
    project_url = models.URLField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class JobReport(models.Model):
    job = models.ForeignKey(JobNotification, on_delete=models.CASCADE, related_name='reports')
    reporter = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name='job_reports')
    reason = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    resolved = models.BooleanField(default=False)


class JobApprovalHistory(models.Model):
    job = models.ForeignKey(JobNotification, on_delete=models.CASCADE, related_name='approval_history')
    admin = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=20)
    reason = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ApplicationStatusHistory(models.Model):
    application = models.ForeignKey(AppliedJobs, on_delete=models.CASCADE, related_name='status_history')
    admin = models.ForeignKey(Customer, on_delete=models.SET_NULL, null=True)
    old_status = models.CharField(max_length=30)
    new_status = models.CharField(max_length=30)
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Notification(models.Model):
    customer = models.ForeignKey(
        Customer,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    event_key = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('customer', 'event_key')
        ordering = ('-created_at',)