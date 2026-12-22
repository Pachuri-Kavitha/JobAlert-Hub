import os
import sys
from pathlib import Path

import django

ROOT = Path(__file__).resolve().parent
DJANGO_PROJECT = ROOT / "jobify"
if str(DJANGO_PROJECT) not in sys.path:
    sys.path.insert(0, str(DJANGO_PROJECT))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "jobify.settings")
django.setup()

from delivery.models import (
    AppliedJobs,
    ApplicationReminder,
    ApplicationStatusHistory,
    AssessmentResult,
    CareerRoadmap,
    CandidateProfile,
    CodingAssessment,
    CoverLetter,
    Customer,
    InterviewResponse,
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

__all__ = [
    "AppliedJobs",
    "CandidateProfile",
    "Customer",
    "JobNotification",
    "SavedJob",
    "ApplicationReminder",
    "ApplicationStatusHistory",
    "AssessmentResult",
    "CareerRoadmap",
    "CodingAssessment",
    "CoverLetter",
    "InterviewResponse",
    "JobApprovalHistory",
    "JobComparison",
    "JobReport",
    "MockInterview",
    "Notification",
    "PortfolioProject",
    "ResumeAnalysis",
    "SkillGapAnalysis",
]
