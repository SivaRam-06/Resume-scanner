# ═══════════════════════════════════════════════════════════════════════════════
# RESUME SCANNER APP - Flask Backend with AI Resume Analysis
# ═══════════════════════════════════════════════════════════════════════════════

# Import necessary libraries
from flask import Flask, render_template, request, jsonify  # Web framework & utilities
from werkzeug.utils import secure_filename  # Secure file upload handling
from groq import Groq  # AI API for chat responses
from dotenv import load_dotenv  # Load environment variables from .env file
import pdfplumber  # Extract text from PDF files
import docx  # Extract text from Word (.docx) files
import os  # Operating system utilities
import re  # Regular expressions for pattern matching

# Load environment variables (like API keys) from .env file
load_dotenv()

# Initialize Flask application
app = Flask(__name__)

# ───────────────────────────────────────────────────────────────────────────────
# CONFIGURATION
# ───────────────────────────────────────────────────────────────────────────────

# Set up file upload folder for storing user-uploaded resumes
UPLOAD_FOLDER = "uploads"
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)  # Create folder if it doesn't exist

# Initialize Groq AI client for chatbot responses
groq_client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

# ───────────────────────────────────────────────────────────────────────────────
# SKILL KEYWORDS DATABASE
# ───────────────────────────────────────────────────────────────────────────────

# List of technical and soft skills to scan for in resume
SKILLS = [
    "python", "java", "sql", "html", "css", "javascript", "react", "node",
    "django", "flask", "machine learning", "deep learning", "data analysis",
    "excel", "power bi", "tableau", "aws", "docker", "git", "linux",
    "c", "c++", "php", "mongodb", "mysql", "postgresql", "rest api",
    "communication", "teamwork", "leadership", "problem solving"
]

# ───────────────────────────────────────────────────────────────────────────────
# JOB ROLE KEYWORDS - Keywords required for different job positions
# ───────────────────────────────────────────────────────────────────────────────

JOB_ROLE_KEYWORDS = {
    "Python Developer": ["python", "django", "flask", "api", "sql", "automation", "aws", "docker"],
    "Data Analyst": ["data analysis", "sql", "excel", "power bi", "tableau", "python", "statistics", "visualization"],
# ───────────────────────────────────────────────────────────────────────────────
# RESUME SECTION KEYWORDS - Detect required sections in resume
# ───────────────────────────────────────────────────────────────────────────────

    "Full Stack Developer": ["javascript", "react", "node", "html", "css", "api", "mongodb", "sql", "docker"],
    "Software Engineer": ["algorithms", "data structures", "coding", "java", "python", "c++", "system design", "testing"]
}

SECTION_KEYWORDS = {
    "Summary": ["summary", "professional summary", "about me", "profile", "career objective"],
    "Skills": ["skills", "technical skills", "core skills"],
    "Experience": ["experience", "work experience", "professional experience", "employment"],
    "Projects": ["projects", "personal projects", "key projects"],
    "Education": ["education", "degree", "bachelor", "master", "msc", "bs", "mba"],
    "Certifications": ["certification", "certified", "certificate", "training"]
}

# ═══════════════════════════════════════════════════════════════════════════════
# HELPER FUNCTIONS - Utility functions for resume analysis
# ═══════════════════════════════════════════════════════════════════════════════

def normalize(text):
    """
    Clean and standardize text for analysis.
    Converts to lowercase and removes extra whitespace.
    Example: "  Hello   WORLD  " → "hello world"
    """
    return re.sub(r"\s+", " ", text.strip().lower())


def read_resume(path):
    text = ""
    if path.lower().endswith(".pdf"):
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + " "
    elif path.lower().endswith(".docx"):
        doc = docx.Document(path)
        for para in doc.paragraphs:
            if para.text:
                text += para.text + " "
    return text.strip()


def extract_job_terms(job):
    words = re.findall(r"[a-zA-Z\+\#]+", job.lower())
    return [w for w in words if len(w) > 3]


def compute_role_matches(text):
    matches = []
    for role, terms in JOB_ROLE_KEYWORDS.items():
        found = [term for term in terms if term in text]
        missing = [term for term in terms if term not in text]
        pct = int(round((len(found) / len(terms)) * 100))
        matches.append({
            "role": role,
            "percentage": pct,
            "found": found,
            "missing": missing[:4]
        })
    return matches


def detect_sections(text):
    sections = []
    for label, terms in SECTION_KEYWORDS.items():
        found = any(term in text for term in terms)
        sections.append({"label": label, "found": found})
    return sections


def build_issues(text, skills, sections, length):
    issues = []
    if not re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text):
        issues.append("Missing contact details")
    if not re.search(r"\b\d{3}[-.\s]?\d{3}[-.\s]?\d{4}\b", text):
        issues.append("No phone number found")
    if not any(section["label"] == "Summary" and section["found"] for section in sections):
        issues.append("Weak or missing summary")
    if not any(section["label"] == "Skills" and section["found"] for section in sections):
        issues.append("Skills section needs improvement")
    if not any(section["label"] == "Experience" and section["found"] for section in sections):
        issues.append("Experience section is not clear")
    if not any(section["label"] == "Education" and section["found"] for section in sections):
        issues.append("Missing education details")
    if not any(section["label"] == "Projects" and section["found"] for section in sections):
        issues.append("Add project highlights")
    if len(skills) < 5:
        issues.append("Too few relevant keywords")
    if length < 280:
        issues.append("Resume may be too short")
    if length > 1000:
        issues.append("Resume may be too long")
    if len(issues) < 6:
        issues.append("Review formatting and consistency")
    return issues[:8]


def build_suggestions(text, skills, missing_keywords, sections):
    suggestions = []
    if not any(section["label"] == "Summary" and section["found"] for section in sections):
        suggestions.append("Add a concise summary that highlights your strongest achievements.")
    suggestions.append("Use action verbs and metrics in bullet points for every experience item.")
    if len(skills) < 5:
        suggestions.append("Include stronger technical keywords from the job description.")
    if missing_keywords:
        suggestions.append(f"Add keywords like {', '.join(missing_keywords[:5])} to improve ATS match.")
    if not any(section["label"] == "Projects" and section["found"] for section in sections):
        suggestions.append("Add a short projects section to showcase measurable results.")
    if not any(section["label"] == "Certifications" and section["found"] for section in sections):
        suggestions.append("List certifications, training, or courses relevant to your role.")
    suggestions.append("Use clean headings, consistent spacing, and a modern resume layout.")
    suggestions.append("Keep sentences focused and remove any unnecessary filler language.")
    return suggestions[:7]


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/scan", methods=["POST"])
def scan():
    file = request.files.get("resume")
    job = request.form.get("jobdesc", "")
    if not file:
        return render_template("index.html", error="Please upload a resume file.")

    filename = secure_filename(file.filename)
    path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(path)

    resume_text = read_resume(path)
    normalized = normalize(resume_text)
    job_terms = extract_job_terms(job)
    unique_job_terms = list(dict.fromkeys(job_terms))

    found_skills = [skill for skill in SKILLS if skill in normalized]
    job_matches = [term for term in unique_job_terms if term in normalized]
    matched_count = len(job_matches)
    raw_score = int(round((matched_count / max(len(unique_job_terms), 1)) * 100))

    section_checks = detect_sections(normalized)
    issues = build_issues(normalized, found_skills, section_checks, len(normalized.split()))
    missing_keywords = [term for term in unique_job_terms if term not in normalized][:12]
    suggestions = build_suggestions(normalized, found_skills, missing_keywords, section_checks)
    role_matches = compute_role_matches(normalized)

    ats_score = min(100, raw_score + len(found_skills) * 2)
    ats_friendly = ats_score >= 65 and any(section["label"] == "Experience" and section["found"] for section in section_checks)
    heading_issues = [section["label"] for section in section_checks if not section["found"]]

    if raw_score >= 75:
        label = "Excellent"
        color = "success"
        tip = "Your resume is highly aligned. Polish the details and submit confidently."
    elif raw_score >= 50:
        label = "Good"
        color = "warning"
        tip = "You have a solid foundation. Add more role-specific keywords and measurable metrics."
    else:
        label = "Needs Improvement"
        color = "danger"
        tip = "Tailor your resume with keywords, results, and clear section headings to improve its impact."

    analysis_score = min(100, max(raw_score, 20 + len(found_skills) * 3))

    return render_template(
        "results.html",
        filename=filename,
        score=analysis_score,
        label=label,
        color=color,
        tip=tip,
        skills=found_skills,
        issues=issues,
        suggestions=suggestions,
        missing_keywords=missing_keywords,
        ats_score=ats_score,
        ats_friendly="Yes" if ats_friendly else "No",
        heading_issues=heading_issues,
        role_matches=role_matches,
        section_checks=section_checks,
        job_matches=job_matches,
        job_terms=unique_job_terms,
        job_description=job
    )


@app.route("/chat", methods=["POST"])
def chat():
    data = request.get_json(silent=True) or {}
    user_message = (data.get("message") or "").strip()
    report = data.get("report")  # dict or None

    if not user_message:
        return jsonify({"reply": "Please type a message."}), 400

    if not groq_client.api_key:
        return jsonify({"reply": "Groq API key is not configured."}), 500

    # Build system prompt — inject full report data when available for smart answers
    system_parts = [
        "You are a concise, expert resume assistant embedded in a resume scanner app.",
        "Answer only questions related to resumes, ATS systems, job applications, and career advice.",
        "Keep replies under 150 words. Use plain text — no markdown, no bullet symbols.",
        "When the user asks about their score, keywords, issues, or improvements, always reference their actual data.",
    ]
    if report:
        score       = report.get("score", "N/A")
        label       = report.get("label", "")
        ats_score   = report.get("ats_score", "N/A")
        ats         = report.get("ats_friendly", "")
        issues      = ", ".join(report.get("issues", [])[:6])
        missing     = ", ".join(report.get("missing_keywords", [])[:8])
        suggestions = ", ".join(report.get("suggestions", [])[:4])
        skills      = ", ".join(report.get("skills", [])[:8])
        job_matches = ", ".join(report.get("job_matches", [])[:6])
        roles       = "; ".join(
            f"{m['role']} {m['percentage']}%"
            for m in report.get("role_matches", [])[:4]
        )
        sections_missing = ", ".join(
            s["label"] for s in report.get("section_checks", []) if not s.get("found")
        )
        system_parts.append(
            f"RESUME ANALYSIS DATA — score: {score}% ({label}), ATS score: {ats_score}%, ATS friendly: {ats}. "
            f"Skills found: {skills or 'none'}. Keywords matched from JD: {job_matches or 'none'}. "
            f"Missing keywords: {missing or 'none'}. Missing sections: {sections_missing or 'none'}. "
            f"Top issues: {issues or 'none'}. Top suggestions: {suggestions or 'none'}. "
            f"Role match scores: {roles or 'none'}. "
            "Use this data to give specific, personalised advice. Never give generic answers when data is available."
        )

    system_prompt = " ".join(system_parts)

    try:
        completion = groq_client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_message},
            ],
            max_tokens=220,
            temperature=0.5,
        )
        reply = completion.choices[0].message.content.strip()
    except Exception as exc:
        reply = f"Sorry, I couldn't get a response right now. ({exc})"

    return jsonify({"reply": reply})


if __name__ == "__main__":
    app.run(debug=True)
