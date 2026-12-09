import re


EMAIL_RE = re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.I)
PHONE_RE = re.compile(r"(?:\+55\s*)?(?:\(?\d{2}\)?[\s.-]*)\d{4,5}[\s.-]*\d{4}")
SKILL_WORDS = (
    "python", "django", "javascript", "sql", "excel", "power bi", "scrum",
    "gestão", "recrutamento", "entrevista", "rh", "recursos humanos",
    "java", "html", "css", "react", "node", "aws", "linux",
)


def extract_basic(text):
    email = EMAIL_RE.search(text)
    phone = PHONE_RE.search(text)
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    name = lines[0][:200] if lines else ""
    lowered = text.lower()
    skills = [skill for skill in SKILL_WORDS if skill in lowered]
    return {
        "name": name,
        "email": email.group(0) if email else "",
        "phone": phone.group(0).strip() if phone else "",
        "skills": ", ".join(skills),
    }