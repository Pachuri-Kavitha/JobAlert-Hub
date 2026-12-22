from pathlib import Path
import sys
import io

import streamlit as st
from django.core.files.base import ContentFile
from django.utils import timezone

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from delivery_db import (
    AppliedJobs,
    AssessmentResult,
    CareerRoadmap,
    CodingAssessment,
    CoverLetter,
    Customer,
    InterviewResponse,
    JobNotification,
    MockInterview,
    ResumeAnalysis,
    SkillGapAnalysis,
)
from delivery.ai_features import (
    ASSESSMENT_QUESTIONS,
    INTERVIEW_QUESTION_BANK,
    analyze_resume,
    extract_resume_text,
    generate_roadmap,
    score_answer,
    skill_gap,
)
from pages._jobalert_ui import configure, require_auth
from user_dashboard_utils import get_or_create_profile, render_user_sidebar


configure("AI Career Tools", sidebar_state="auto", hide_default_navigation=True)
require_auth("user")

customer = Customer.objects.get(pk=st.session_state.customer_id)
profile = get_or_create_profile(customer)
render_user_sidebar(customer, "ai_career")

st.title("AI career tools")
st.caption("Analyze resumes, plan careers, practice interviews, assess skills, and build applications.")

tabs = st.tabs([
    "Resume analyzer",
    "Career roadmap",
    "Mock interview",
    "Coding assessment",
    "Cover letter",
    "Skill gap",
])

with tabs[0]:
    st.subheader("AI resume analyzer")
    uploaded = st.file_uploader(
        "Upload resume",
        type=("pdf", "docx"),
        help="PDF or DOCX, maximum 5 MB.",
    )
    job = st.selectbox(
        "Match against job",
        options=[None] + list(JobNotification.objects.filter(job_status="Active", verification_status="Approved").order_by("-posted_date")),
        format_func=lambda item: "No job selected" if item is None else f"{item.job_title} · {item.company_name}",
    )
    if uploaded:
        if uploaded.size > 5 * 1024 * 1024:
            st.error("Resume files must be 5 MB or smaller.")
        elif st.button("Analyze resume", type="primary", key="analyze_resume"):
            try:
                text = extract_resume_text(uploaded)
                if not text.strip():
                    st.error("No readable text was found in this resume.")
                else:
                    job_description = job.job_description if job else ""
                    analysis = analyze_resume(text, profile.skills, job_description)
                    profile.resume.save(
                        Path(uploaded.name).name,
                        ContentFile(uploaded.getvalue()),
                        save=True,
                    )
                    saved = ResumeAnalysis.objects.create(
                        customer=customer,
                        resume=profile.resume,
                        extracted_text=text[:20000],
                        **analysis,
                    )
                    st.metric("Resume quality", f"{saved.quality_score}/100")
                    if job:
                        st.metric("Resume-to-job match", f"{saved.job_match_score}/100")
                    st.write("**Skills identified:**", ", ".join(saved.skills) or "None detected")
                    if saved.education:
                        st.write("**Education:**", saved.education[:1500])
                    if saved.experience:
                        st.write("**Experience:**", saved.experience[:1500])
                    if saved.projects:
                        st.write("**Projects:**")
                        for project in saved.projects[:10]:
                            st.write(f"- {project}")
                    if saved.certifications:
                        st.write("**Certifications:**")
                        for certification in saved.certifications[:10]:
                            st.write(f"- {certification}")
                    st.write("**Missing or relevant skills:**")
                    st.write(", ".join(saved.missing_skills) or "No obvious missing skills detected")
                    st.write("**Suggestions:**")
                    for suggestion in saved.suggestions:
                        st.write(f"- {suggestion}")
            except Exception as exc:
                st.error(f"Resume analysis could not be completed: {exc}")

    history = ResumeAnalysis.objects.filter(customer=customer).order_by("-created_at")[:5]
    if history:
        st.divider()
        st.subheader("Recent resume analyses")
        for item in history:
            st.caption(f"{item.created_at.strftime('%b %d, %Y')} · Quality {item.quality_score}/100 · Job match {item.job_match_score}/100")

with tabs[1]:
    st.subheader("Career roadmap generator")
    target_role = st.selectbox(
        "Target role",
        ["Python Developer", "Full Stack Developer", "Data Analyst", "Java Developer",
         "Software Engineer", "Frontend Developer", "Backend Developer"],
    )
    if st.button("Generate roadmap", type="primary", key="generate_roadmap"):
        roadmap = generate_roadmap(target_role)
        CareerRoadmap.objects.create(customer=customer, target_role=target_role, **roadmap)
        st.success("Career roadmap created.")

    roadmap = CareerRoadmap.objects.filter(customer=customer).order_by("-created_at").first()
    if roadmap:
        st.write("**Required skills:**", ", ".join(roadmap.required_skills))
        for phase in roadmap.learning_path:
            with st.container(border=True):
                st.markdown(f"**{phase['level']}**")
                st.write(phase["goal"])
                st.write(", ".join(phase["skills"]))
        st.subheader("Weekly plan")
        progress = dict(roadmap.progress or {})
        changed = False
        for week in roadmap.weekly_plan:
            key = f"roadmap_week_{roadmap.pk}_{week['week']}"
            checked = st.checkbox(
                f"Week {week['week']} · {week['focus']}",
                value=bool(progress.get(str(week["week"]), False)),
                key=key,
            )
            progress[str(week["week"])] = checked
            st.caption(week["tasks"])
            changed = changed or checked
        roadmap.progress = progress
        roadmap.completion_percentage = round(
            100 * sum(bool(value) for value in progress.values()) / max(1, len(roadmap.weekly_plan))
        )
        roadmap.save(update_fields=("progress", "completion_percentage"))
        st.progress(roadmap.completion_percentage / 100, text=f"{roadmap.completion_percentage}% complete")
        st.write("**Recommended projects:**")
        for project in roadmap.projects:
            st.write(f"- {project}")
        st.write("**Practice tasks:**")
        for task in roadmap.practice_tasks:
            st.write(f"- {task}")

with tabs[2]:
    st.subheader("AI mock interview")
    interview_type = st.selectbox("Interview type", list(INTERVIEW_QUESTION_BANK))
    role = st.text_input("Role", value=profile.preferred_role)
    if st.button("Start interview", type="primary", key="start_interview"):
        questions = INTERVIEW_QUESTION_BANK[interview_type][:2]
        interview = MockInterview.objects.create(
            customer=customer,
            interview_type=interview_type,
            role=role,
            questions=questions,
        )
        st.session_state.active_mock_interview = interview.pk
        st.success("Interview started.")

    interview_id = st.session_state.get("active_mock_interview")
    interview = MockInterview.objects.filter(pk=interview_id, customer=customer).first() if interview_id else None
    if interview and not interview.completed:
        for index, question in enumerate(interview.questions):
            existing = InterviewResponse.objects.filter(interview=interview, question=question).first()
            answer = st.text_area(
                f"Question {index + 1}: {question}",
                value=existing.answer if existing else "",
                key=f"interview_answer_{interview.pk}_{index}",
                height=100,
            )
            if st.button(f"Submit answer {index + 1}", key=f"submit_answer_{index}") and answer.strip():
                response_score = score_answer(answer)
                feedback = (
                    "Good structure. Add a concrete example and quantify the result."
                    if response_score < 80
                    else "Strong answer with clear detail. Keep examples concise and relevant."
                )
                InterviewResponse.objects.update_or_create(
                    interview=interview,
                    question=question,
                    defaults={"answer": answer, "score": response_score, "feedback": feedback},
                )
                st.success(f"Answer score: {response_score}/100")
                st.caption(feedback)
        if st.button("Complete interview", type="primary", key="complete_interview"):
            responses = InterviewResponse.objects.filter(interview=interview)
            scores = [item.score for item in responses]
            final_score = round(sum(scores) / len(scores)) if scores else 0
            interview.final_score = final_score
            interview.completed = True
            interview.feedback = (
                "Strong performance." if final_score >= 75
                else "Continue practicing structured answers and use specific examples."
            )
            interview.save(update_fields=("final_score", "completed", "feedback"))
            st.session_state.pop("active_mock_interview", None)
            st.success(f"Final interview score: {final_score}/100")

    histories = MockInterview.objects.filter(customer=customer).order_by("-created_at")[:5]
    if histories:
        st.divider()
        st.subheader("Interview history")
        for item in histories:
            st.caption(f"{item.interview_type} · {item.created_at.strftime('%b %d, %Y')} · {item.final_score}/100")

with tabs[3]:
    st.subheader("Coding and SQL assessment")
    st.warning("Secure MCQ and SQL modes are enabled. Direct code execution is disabled.")
    language = st.selectbox("Language", ["Python", "SQL", "Java", "JavaScript"])
    difficulty = st.selectbox("Difficulty", ["Easy", "Medium", "Hard"])
    questions = ASSESSMENT_QUESTIONS.get((language, difficulty), [])
    if difficulty != "Easy":
        st.info("Only Easy question sets are available until additional approved question banks are added.")
    if questions:
        assessment, _ = CodingAssessment.objects.get_or_create(
            language=language,
            difficulty=difficulty,
            defaults={
                "title": f"{language} {difficulty} assessment",
                "questions": questions,
                "time_limit_minutes": 15,
            },
        )
        with st.form(f"assessment_{assessment.pk}"):
            answers = {}
            for index, question in enumerate(questions):
                answers[str(index)] = st.radio(
                    question["prompt"],
                    question["options"],
                    key=f"assessment_{assessment.pk}_{index}",
                )
            submitted = st.form_submit_button("Submit assessment")
        if submitted:
            correct = sum(
                1
                for index, question in enumerate(questions)
                if answers[str(index)] == question["answer"]
            )
            total = len(questions)
            score_value = round(100 * correct / total)
            AssessmentResult.objects.create(
                customer=customer,
                assessment=assessment,
                answers=answers,
                score=score_value,
                total_points=total,
                completed_at=timezone.now(),
            )
            st.metric("Assessment score", f"{score_value}/100")
            st.caption(f"{correct} of {total} questions correct")

    results = AssessmentResult.objects.filter(customer=customer).select_related("assessment").order_by("-started_at")[:10]
    if results:
        st.divider()
        st.subheader("Assessment history")
        for result in results:
            st.caption(
                f"{result.assessment.language} · {result.assessment.difficulty} · "
                f"{result.score}/100 · {result.started_at.strftime('%b %d, %Y')}"
            )

with tabs[4]:
    st.subheader("AI cover letter generator")
    jobs = list(JobNotification.objects.filter(job_status="Active", verification_status="Approved").order_by("-posted_date"))
    if not jobs:
        st.info("No active jobs are available.")
    else:
        selected_job = st.selectbox(
            "Select job",
            jobs,
            format_func=lambda item: f"{item.job_title} · {item.company_name}",
        )
        if st.button("Generate cover letter", type="primary", key="generate_cover_letter"):
            name = profile.full_name or customer.username
            skills = profile.skills or "the skills listed in my profile"
            content = (
                f"Dear Hiring Team,\n\n"
                f"I am applying for the {selected_job.job_title} position at "
                f"{selected_job.company_name}. My experience includes {profile.experience or 'relevant transferable experience'}, "
                f"and my profile highlights {skills}. "
                f"I am particularly interested in contributing to {selected_job.job_role} work based on "
                f"{selected_job.job_description[:500]}.\n\n"
                f"Thank you for considering my application.\n\nSincerely,\n{name}"
            )
            CoverLetter.objects.create(customer=customer, job=selected_job, content=content)
            st.session_state.edited_cover_letter = content
        letter = st.text_area(
            "Cover letter",
            value=st.session_state.get("edited_cover_letter", ""),
            height=260,
            key="cover_letter_editor",
        )
        if letter:
            if st.button("Save edited cover letter", key="save_cover_letter"):
                existing = CoverLetter.objects.filter(customer=customer, job=selected_job).order_by("-created_at").first()
                if existing:
                    existing.content = letter
                    existing.save(update_fields=("content", "updated_at"))
                else:
                    CoverLetter.objects.create(customer=customer, job=selected_job, content=letter)
                st.success("Cover letter saved.")
            st.download_button(
                "Download as text",
                data=letter,
                file_name="cover_letter.txt",
                mime="text/plain",
                width="stretch",
            )
            try:
                from reportlab.lib.pagesizes import letter as pdf_letter
                from reportlab.pdfgen import canvas

                pdf_buffer = io.BytesIO()
                pdf = canvas.Canvas(pdf_buffer, pagesize=pdf_letter)
                text_object = pdf.beginText(72, 720)
                text_object.setFont("Helvetica", 11)
                for line in letter.splitlines():
                    text_object.textLine(line[:120])
                pdf.drawText(text_object)
                pdf.save()
                st.download_button(
                    "Download as PDF",
                    data=pdf_buffer.getvalue(),
                    file_name="cover_letter.pdf",
                    mime="application/pdf",
                    width="stretch",
                )
            except Exception as exc:
                st.warning(f"PDF download is unavailable: {exc}")

with tabs[5]:
    st.subheader("Skill gap analyzer")
    jobs = list(JobNotification.objects.filter(job_status="Active", verification_status="Approved").order_by("-posted_date"))
    if not jobs:
        st.info("No active jobs are available.")
    else:
        selected_job = st.selectbox(
            "Job",
            jobs,
            format_func=lambda item: f"{item.job_title} · {item.company_name}",
            key="skill_gap_job",
        )
        if st.button("Analyze skill gap", type="primary", key="analyze_skill_gap"):
            analysis = skill_gap(profile.skills, selected_job.required_skills)
            SkillGapAnalysis.objects.create(
                customer=customer,
                job=selected_job,
                existing_skills=analysis["existing_skills"],
                matching_skills=analysis["matching_skills"],
                missing_skills=analysis["missing_skills"],
                match_percentage=analysis["match_percentage"],
                recommendations=analysis["recommendations"],
            )
            st.metric("Skill match", f"{analysis['match_percentage']}%")
            c1, c2 = st.columns(2)
            c1.write("**Matching skills:**")
            c1.write(", ".join(analysis["matching_skills"]) or "None")
            c2.write("**Missing skills:**")
            c2.write(", ".join(analysis["missing_skills"]) or "None")
            st.write("**Priority levels:**")
            for item in analysis["priority"]:
                st.write(f"- {item['skill']} · {item['priority']} priority")
            st.write("**Recommended resources:**")
            for resource in analysis["recommendations"]:
                st.write(f"- {resource}")
            st.write("**Suggested project:**")
            for project in analysis["projects"]:
                st.write(f"- {project}")
