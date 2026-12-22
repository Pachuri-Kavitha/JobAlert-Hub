import io
import re
from datetime import timedelta

import requests
from django.utils import timezone


OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_MODEL = "qwen2.5"


def extract_resume_text(uploaded_file):
    name = (getattr(uploaded_file, "name", "") or "").casefold()
    content = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if name.endswith(".docx"):
        from docx import Document

        document = Document(io.BytesIO(content))
        paragraphs = [paragraph.text for paragraph in document.paragraphs]
        for table in document.tables:
            for row in table.rows:
                paragraphs.append(" | ".join(cell.text for cell in row.cells))
        return "\n".join(paragraphs)
    raise ValueError("Only PDF and DOCX resume files are supported.")


def analyze_resume(text, profile_skills="", job_description=""):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    normalized = " ".join(lines)
    skills_catalog = {
        "Python", "Java", "JavaScript", "SQL", "Django", "Flask", "React",
        "Angular", "Vue", "HTML", "CSS", "Node.js", "REST", "API",
        "Git", "Docker", "Kubernetes", "AWS", "Azure", "GCP", "Machine Learning",
        "Data Analysis", "Excel", "Pandas", "NumPy", "Linux", "TypeScript",
    }
    found = sorted({
        skill for skill in skills_catalog
        if re.search(rf"(?<![a-z0-9]){re.escape(skill)}(?![a-z0-9])", normalized, re.I)
    })

    profile_terms = {
        value.strip().casefold()
        for value in re.split(r"[,;\n]+", profile_skills)
        if value.strip()
    }
    for skill in found:
        profile_terms.add(skill.casefold())

    job_skills = {
        skill for skill in skills_catalog
        if re.search(rf"(?<![a-z0-9]){re.escape(skill)}(?![a-z0-9])", job_description, re.I)
    }
    missing = sorted(job_skills - {skill for skill in found if skill in job_skills})
    if job_skills:
        job_match = round(100 * len(job_skills & set(found)) / len(job_skills))
    else:
        job_match = 0

    quality = 30
    quality += 20 if len(normalized) >= 500 else 10
    quality += 15 if re.search(r"\beducation\b|\bdegree\b|\buniversity\b|\bcollege\b", normalized, re.I) else 0
    quality += 15 if re.search(r"\bexperience\b|\bworked\b|\bdeveloped\b|\bmanaged\b", normalized, re.I) else 0
    quality += 10 if re.search(r"\bproject\b", normalized, re.I) else 0
    quality += 10 if len(found) >= 5 else 5
    quality = min(100, quality)

    suggestions = []
    if len(normalized) < 500:
        suggestions.append("Expand the resume with measurable outcomes and project impact.")
    if not re.search(r"\b(project|projects)\b", normalized, re.I):
        suggestions.append("Add a dedicated projects section with technologies and outcomes.")
    if not re.search(r"\b(certification|certifications|certificate)\b", normalized, re.I):
        suggestions.append("Add relevant certifications if they are genuine and verifiable.")
    if missing:
        suggestions.append("Add only the listed skills you genuinely possess: " + ", ".join(missing) + ".")
    suggestions.append("Use action verbs and quantify achievements with numbers where truthful.")

    projects = []
    certifications = []
    in_projects = False
    in_certifications = False
    for line in lines:
        lower = line.casefold()
        if re.search(r"\bprojects?\b", lower):
            in_projects = True
            in_certifications = False
            continue
        if re.search(r"\bcertifications?\b", lower):
            in_certifications = True
            in_projects = False
            continue
        if in_projects and line:
            projects.append(line[:300])
        if in_certifications and line:
            certifications.append(line[:300])

    education_match = re.search(
        r"(Education|Qualifications).*?(?=\n[A-Z][A-Za-z /&]{2,}:|\Z)",
        text,
        re.I | re.S,
    )
    experience_match = re.search(
        r"(Experience|Employment).*?(?=\n[A-Z][A-Za-z /&]{2,}:|\Z)",
        text,
        re.I | re.S,
    )
    return {
        "quality_score": quality,
        "skills": found,
        "education": education_match.group(0).strip()[:4000] if education_match else "",
        "experience": experience_match.group(0).strip()[:4000] if experience_match else "",
        "projects": projects[:20],
        "certifications": certifications[:20],
        "suggestions": suggestions,
        "missing_skills": missing,
        "job_match_score": job_match,
    }


def ollama_generate(prompt, timeout=8):
    try:
        response = requests.post(
            OLLAMA_URL,
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=timeout,
        )
        response.raise_for_status()
        payload = response.json()
        return payload.get("response", "").strip()
    except (requests.RequestException, ValueError):
        return ""


ROADMAP_TEMPLATES = {
    "Python Developer": ["Python", "Django", "SQL", "Git", "REST APIs", "Testing"],
    "Full Stack Developer": ["HTML", "CSS", "JavaScript", "React", "Python", "Django", "SQL", "Git"],
    "Data Analyst": ["Excel", "SQL", "Python", "Pandas", "Data visualization", "Statistics"],
    "Java Developer": ["Java", "Spring", "SQL", "Git", "REST APIs", "Testing"],
    "Software Engineer": ["Data structures", "Algorithms", "Git", "SQL", "System design", "Testing"],
    "Frontend Developer": ["HTML", "CSS", "JavaScript", "React", "TypeScript", "Accessibility"],
    "Backend Developer": ["Python", "Java", "SQL", "REST APIs", "Databases", "Docker", "Testing"],
}


def generate_roadmap(target_role):
    skills = ROADMAP_TEMPLATES.get(target_role, ["Programming fundamentals", "Git", "SQL", "Problem solving", "Testing"])
    learning_path = [
        {"level": "Beginner", "skills": skills[:2], "goal": "Build a strong foundation"},
        {"level": "Intermediate", "skills": skills[2:4], "goal": "Create connected applications"},
        {"level": "Advanced", "skills": skills[4:], "goal": "Build, test, and deploy portfolio projects"},
    ]
    weekly_plan = [
        {"week": index + 1, "focus": skill, "tasks": f"Study {skill}, complete exercises, and document one example"}
        for index, skill in enumerate(skills)
    ]
    projects = [
        f"{target_role} practice application",
        f"API-integrated {target_role} project",
        f"Capstone {target_role} portfolio project",
    ]
    practice_tasks = [
        "Complete 5 coding exercises",
        "Review and refactor one project",
        "Write a short technical explanation",
        "Prepare a 2-minute project demo",
    ]
    return {
        "required_skills": skills,
        "learning_path": learning_path,
        "weekly_plan": weekly_plan,
        "projects": projects,
        "practice_tasks": practice_tasks,
    }


INTERVIEW_QUESTION_BANK = {
    "Technical": ["Explain time complexity and when it matters.", "How do you debug a production issue?"],
    "HR": ["Tell me about a challenge and how you solved it.", "Why do you want this role?"],
    "Python": ["Explain Python decorators.", "How does garbage collection work in Python?"],
    "SQL": ["What is the difference between WHERE and HAVING?", "Explain a left join and provide an example."],
    "Django": ["How does Django routing work?", "Explain Django model relationships."],
    "Web": ["Explain semantic HTML.", "How would you fix a layout issue across devices?"],
    "Role-based": ["What does a strong professional in this role prioritize?", "How would you manage competing deadlines?"],
}


def score_answer(answer):
    words = re.findall(r"\b[\w+#.-]+\b", answer)
    length_score = min(40, len(words) * 2)
    structure_score = 20 if re.search(r"\b(because|first|then|example|result|therefore)\b", answer, re.I) else 10
    example_score = 20 if re.search(r"\b(example|for instance|in my project)\b", answer, re.I) else 5
    technical_score = 20 if re.search(r"\b(model|query|data|test|api|function|class|algorithm|system)\b", answer, re.I) else 10
    return min(100, length_score + structure_score + example_score + technical_score)


ASSESSMENT_QUESTIONS = {
    ("Python", "Easy"): [
        {"prompt": "Which keyword creates a function in Python?", "options": ["def", "function", "func", "define"], "answer": "def"},
        {"prompt": "Which collection is ordered and mutable?", "options": ["set", "tuple", "list", "frozenset"], "answer": "list"},
        {"prompt": "What does len([1, 2, 3]) return?", "options": ["2", "3", "4", "Error"], "answer": "3"},
    ],
    ("SQL", "Easy"): [
        {"prompt": "Which SQL clause filters rows?", "options": ["WHERE", "GROUP BY", "ORDER BY", "JOIN"], "answer": "WHERE"},
        {"prompt": "Which keyword removes duplicate result rows?", "options": ["UNIQUE", "DISTINCT", "GROUP", "ONLY"], "answer": "DISTINCT"},
        {"prompt": "Which join returns every row from the left table?", "options": ["INNER JOIN", "LEFT JOIN", "RIGHT JOIN", "CROSS JOIN"], "answer": "LEFT JOIN"},
    ],
    ("Java", "Easy"): [
        {"prompt": "Which method starts a Java application?", "options": ["start()", "main()", "run()", "init()"], "answer": "main()"},
        {"prompt": "Which keyword creates a Java class instance?", "options": ["create", "new", "make", "instance"], "answer": "new"},
        {"prompt": "What is an interface used for?", "options": ["A contract of methods", "Memory allocation", "A database", "A loop"], "answer": "A contract of methods"},
    ],
    ("JavaScript", "Easy"): [
        {"prompt": "Which keyword declares a block-scoped variable?", "options": ["var", "let", "static", "dim"], "answer": "let"},
        {"prompt": "Which operator checks value and type?", "options": ["=", "==", "===", "!="], "answer": "==="},
        {"prompt": "What is the typeof [] result in JavaScript?", "options": ["array", "object", "list", "undefined"], "answer": "object"},
    ],
}


def normalize_salary(value):
    text = (value or "").strip().casefold()
    if not text or text in {"competitive", "negotiable", "not disclosed", "not specified"}:
        return None
    number_matches = re.findall(r"\d[\d,]*(?:\.\d+)?", text)
    if not number_matches:
        return None
    amounts = [float(match.replace(",", "")) for match in number_matches]
    range_values = len(amounts) > 1
    period = "annual"
    if "lakh" in text:
        amounts = [amount * 100000 for amount in amounts]
    elif "crore" in text:
        amounts = [amount * 10000000 for amount in amounts]
    elif "$" in text or "usd" in text:
        period = "annual" if "year" in text or "annual" in text or "/year" in text else "monthly" if "month" in text or "/month" in text else "annual"
    elif "year" in text or "annual" in text or "/year" in text:
        period = "annual"
    elif "month" in text or "/month" in text:
        period = "monthly"

    annual_amounts = [
        amount * 12 if period == "monthly" else amount
        for amount in amounts
    ]
    if range_values:
        annual_min = round(min(annual_amounts), 2)
        annual_max = round(max(annual_amounts), 2)
        return {
            "annual_amount": None,
            "annual_min": annual_min,
            "annual_max": annual_max,
            "period": period,
            "raw": value,
        }
    annual_amount = round(annual_amounts[0], 2)
    return {
        "annual_amount": annual_amount,
        "annual_min": annual_amount,
        "annual_max": annual_amount,
        "period": period,
        "raw": value,
    }


def skill_gap(existing_skills, required_skills):
    existing = {
        item.strip().casefold()
        for item in re.split(r"[,;\n]+", existing_skills)
        if item.strip()
    }
    required = {
        item.strip()
        for item in re.split(r"[,;\n]+", required_skills)
        if item.strip()
    }
    required_lower = {item.casefold(): item for item in required}
    matching = sorted(
        required_lower[key].title()
        for key in required_lower
        if key in existing or any(key in value for value in existing)
    )
    missing = sorted(
        required_lower[key].title()
        for key in required_lower
        if key not in existing and not any(key in value for value in existing)
    )
    percentage = round(100 * len(matching) / len(required_lower)) if required_lower else 0
    resources = [
        f"{skill}: official documentation, hands-on tutorials, and guided practice"
        for skill in missing
    ]
    projects = [
        f"Build a small project that uses {', '.join(missing[:3])}."
    ] if missing else ["Complete an advanced project that combines all required skills."]
    priority = [
        {"skill": skill, "priority": "High" if index < 2 else "Medium"}
        for index, skill in enumerate(missing)
    ]
    return {
        "existing_skills": sorted(existing),
        "matching_skills": matching,
        "missing_skills": missing,
        "match_percentage": percentage,
        "recommendations": resources,
        "projects": projects,
        "priority": priority,
    }
