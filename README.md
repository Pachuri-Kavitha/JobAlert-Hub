# JobAlert Hub

JobAlert Hub is an existing Streamlit and Django ORM application using SQLite.
It keeps the existing user/admin authentication, job listings, saved jobs,
applications, profile/resume management, notifications, recommendations, and
Ollama/Qwen chatbot.

## New features

1. AI resume analyzer for PDF and DOCX resumes.
2. Career roadmap generator with progress tracking.
3. Mock interview simulator with saved answers and scores.
4. Coding assessment with Python, SQL, Java, and JavaScript MCQs.
5. Job-specific cover letter editor and text/PDF download.
6. Skill gap analyzer.
7. Saved multi-job comparison.
8. Application calendar and editable reminders.
9. Career portfolio preview and projects.
10. Salary insights with salary-unit normalization.
11. Advanced admin analytics.
12. Pending job verification and suspicious-job reports.

Direct code execution is intentionally disabled. Coding assessments use
multiple-choice and SQL-question-safe modes only.

## Requirements

- Windows with Python 3.13 recommended
- Django 6.0
- Streamlit 1.68
- The existing `myenv` virtual environment
- Optional local Ollama service with the `qwen2.5` model

## Install

```powershell
cd "C:\Users\kavit\OneDrive\Desktop\JobAlert Hub"
.\myenv\Scripts\python.exe -m pip install -r requirements.txt
```

## Environment variables

Set a secret key before starting Django or Streamlit:

```powershell
$env:DJANGO_SECRET_KEY="replace-with-a-long-random-secret"
$env:DJANGO_DEBUG="True"
$env:DJANGO_ALLOWED_HOSTS="127.0.0.1,localhost"
```

Do not commit a real secret key. For local development, `DJANGO_SECURE_SSL_REDIRECT`
defaults to off while `DJANGO_DEBUG=True`.

Optional Ollama setup:

```powershell
ollama serve
ollama pull qwen2.5
```

The application continues working when Ollama is unavailable. AI-dependent
features use deterministic local fallbacks where possible.

## Database migrations

The existing SQLite database is preserved. Apply migrations with:

```powershell
cd "C:\Users\kavit\OneDrive\Desktop\JobAlert Hub\jobify"
$env:DJANGO_SECRET_KEY="replace-with-a-long-random-secret"
$env:DJANGO_DEBUG="True"
& "..\myenv\Scripts\python.exe" manage.py migrate
```

## Run the application

```powershell
cd "C:\Users\kavit\OneDrive\Desktop\JobAlert Hub"
$env:DJANGO_SECRET_KEY="replace-with-a-long-random-secret"
$env:DJANGO_DEBUG="True"
.\myenv\Scripts\python.exe -m streamlit run landingpage.py --server.headless=true
```

Open `http://localhost:8501`.

## Deploy a free demo on Render

The root `render.yaml` defines a free Streamlit web service and free PostgreSQL
database. In Render, create a **Blueprint** from this GitHub repository and
approve the two resources. Render generates the Django secret key; database
migrations run when the service starts.

This is a demo configuration, not durable hosting: the free web service can
sleep when idle, the free PostgreSQL database expires after 30 days, and
uploaded resume files are not preserved across service restarts or deploys.
Back up any data you need before the database expires.

## Testing

```powershell
cd "C:\Users\kavit\OneDrive\Desktop\JobAlert Hub\jobify"
$env:DJANGO_SECRET_KEY="replace-with-a-long-random-secret"
$env:DJANGO_DEBUG="True"
& "..\myenv\Scripts\python.exe" manage.py makemigrations --check --dry-run
& "..\myenv\Scripts\python.exe" manage.py check
& "..\myenv\Scripts\python.exe" manage.py test delivery --verbosity=1

cd ..
& ".\myenv\Scripts\python.exe" -m compileall -q .
```

## Using the new features

Sign in as a user, then open:

- **AI Career Tools:** resume analysis, roadmap, mock interview, assessments,
  cover letters, and skill-gap analysis.
- **Career Tools:** job comparison, calendar/reminders, portfolio, and salary
  insights.
- **My Profile:** maintain GitHub, LinkedIn, certificates, skills, and resume
  details.
- **Job Details:** report suspicious jobs.

Sign in as an admin, open **Admin Dashboard**, then:

- **Advanced Analytics:** live database statistics and charts.
- **Job Verification:** approve/reject pending jobs and review reports.

Existing Django routes and Streamlit pages remain available. New jobs enter
pending verification and are visible to users only after admin approval.
