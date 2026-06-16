from datetime import datetime, timedelta
import os
import re
import secrets
import sqlite3
from urllib.parse import quote_plus, urlparse

import requests
from bs4 import BeautifulSoup
from flask import Flask, jsonify, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash


def load_dotenv_file(path=".env"):
    if path == ".env":
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if not os.path.exists(path):
        return
    with open(path, "r", encoding="utf-8") as env_file:
        for line in env_file:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_dotenv_file()


app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", secrets.token_hex(32))

DB_PATH = "users.db"
MAX_CONTEXT_CHARS = 9000
RATE_LIMIT_MAX = 30
RATE_LIMIT_WINDOW = timedelta(minutes=10)
rate_limits = {}

REFUSAL_MESSAGE = (
    "This looks outside my study and career purpose. I can help only with studies, exams, skills, "
    "courses, jobs, internships, and career guidance. Please ask a valid study/career question or send a related URL."
)

SYSTEM_PROMPT = (
    "You are a student study and career assistant. Only help with studies, exams, courses, skills, "
    "jobs, internships, resumes, interviews, roadmaps, career guidance, and education-related URLs. "
    "If the topic is unrelated, refuse politely and ask for a valid study/career question. "
    "Be practical, brief, and give next steps, useful links, and learning videos when relevant."
)

STUDY_CAREER_KEYWORDS = {
    "study", "studies", "student", "school", "college", "university", "class", "exam", "exams",
    "test", "marks", "grade", "subject", "syllabus", "assignment", "homework", "project",
    "career", "job", "jobs", "internship", "resume", "cv", "interview", "placement",
    "course", "courses", "degree", "diploma", "certificate", "certification", "scholarship",
    "admission", "learn", "learning", "skill", "skills", "roadmap", "salary", "quiz",
    "coding", "programming", "python", "java", "javascript", "html", "css", "data",
    "science", "math", "physics", "chemistry", "biology", "commerce", "arts",
    "engineering", "medical", "doctor", "law", "mba", "btech", "ai", "machine",
    "frontend", "backend", "developer", "designer", "analyst", "marketing",
    "cybersecurity", "security", "cloud", "aws", "azure", "android", "app",
    "mobile", "finance", "accounting", "teacher", "teaching", "nursing",
    "architecture", "animation", "product", "manager", "aptitude", "communication",
}

OFF_TOPIC_KEYWORDS = {
    "anime", "movie", "movies", "film", "films", "series", "webseries", "netflix", "prime",
    "song", "songs", "music", "sports", "cricket", "football", "celebrity",
    "manga", "cartoon", "trailer", "episode", "entertainment",
}

CAREER_LIBRARY = {
    "ai engineer": {
        "aliases": ["ai", "artificial intelligence", "machine learning", "ml"],
        "skills": ["Python", "math basics", "machine learning", "deep learning", "prompting", "model evaluation"],
        "tools": ["Python", "Jupyter", "scikit-learn", "TensorFlow/PyTorch", "Git", "APIs"],
        "roles": ["AI Engineer", "ML Engineer", "Prompt Engineer", "Data Scientist"],
        "projects": ["Build a chatbot", "Create an image classifier", "Make a resume-screening model"],
        "salary": "Entry salaries vary widely by country; AI roles are generally high-growth and skill-heavy.",
        "links": [
            ("AI jobs", "https://aijobs.ai/"),
            ("Machine Learning courses", "https://www.coursera.org/browse/data-science/machine-learning"),
            ("Google ML education", "https://developers.google.com/machine-learning"),
        ],
        "videos": [
            ("AI, Machine Learning, Deep Learning and Generative AI Explained", "https://www.youtube.com/watch?v=qYNweeDHiyU"),
            ("Learn Python - Full Course for Beginners", "https://www.youtube.com/watch?v=rfscVS0vtbw"),
        ],
    },
    "data analyst": {
        "aliases": ["data", "analyst", "analytics", "sql", "data scientist"],
        "skills": ["Excel", "SQL", "Python", "statistics", "dashboarding", "storytelling"],
        "tools": ["Excel", "SQL", "Power BI/Tableau", "Python", "Kaggle"],
        "roles": ["Data Analyst", "Business Analyst", "BI Analyst", "Junior Data Scientist"],
        "projects": ["Sales dashboard", "Student marks analysis", "Customer churn report"],
        "salary": "Beginner-friendly data roles exist in most industries; salary grows with SQL, dashboards, and business knowledge.",
        "links": [
            ("Data science courses", "https://www.coursera.org/browse/data-science"),
            ("Kaggle Learn", "https://www.kaggle.com/learn"),
        ],
        "videos": [
            ("SQL Tutorial - Full Database Course", "https://www.youtube.com/watch?v=HXV3zeQKqGY"),
            ("Learn Python - Full Course for Beginners", "https://www.youtube.com/watch?v=rfscVS0vtbw"),
        ],
    },
    "web developer": {
        "aliases": ["web", "frontend", "backend", "html", "css", "javascript"],
        "skills": ["HTML", "CSS", "JavaScript", "responsive design", "backend basics", "deployment"],
        "tools": ["VS Code", "Git", "React", "Node/Flask", "Browser DevTools"],
        "roles": ["Frontend Developer", "Backend Developer", "Full Stack Developer", "Web Designer"],
        "projects": ["Portfolio website", "Todo app", "Student dashboard", "E-commerce mockup"],
        "salary": "Web development is project-friendly; internships often value portfolio quality.",
        "links": [
            ("Frontend roadmap", "https://roadmap.sh/frontend"),
            ("Backend roadmap", "https://roadmap.sh/backend"),
            ("freeCodeCamp", "https://www.freecodecamp.org/learn/"),
        ],
        "videos": [
            ("HTML and CSS Tutorial - Full Course", "https://www.youtube.com/watch?v=mU6anWqZJcc"),
            ("Learn JavaScript - Full Course", "https://www.youtube.com/watch?v=PkZNo7MFNFg"),
        ],
    },
    "ui ux designer": {
        "aliases": ["design", "ui", "ux", "designer"],
        "skills": ["user research", "wireframes", "visual design", "prototyping", "usability testing"],
        "tools": ["Figma", "Canva", "Notion", "Miro", "Portfolio sites"],
        "roles": ["UI Designer", "UX Designer", "Product Designer", "UX Researcher"],
        "projects": ["Redesign a college app", "Create a food-ordering app prototype", "Portfolio case study"],
        "salary": "Design roles reward strong portfolios and clear case studies.",
        "links": [
            ("Google UX Design certificate", "https://www.coursera.org/professional-certificates/google-ux-design"),
            ("UX courses", "https://www.coursera.org/courses?query=ux%20design"),
        ],
        "videos": [],
    },
    "cybersecurity analyst": {
        "aliases": ["cybersecurity", "cyber security", "security"],
        "skills": ["networking", "Linux", "security basics", "threat analysis", "ethical hacking basics"],
        "tools": ["Linux", "Wireshark", "TryHackMe", "Nmap", "SIEM basics"],
        "roles": ["Security Analyst", "SOC Analyst", "Ethical Hacker", "Cloud Security Associate"],
        "projects": ["Home lab", "Network scan report", "Phishing awareness guide"],
        "salary": "Cybersecurity is strong long-term, but it needs discipline and hands-on practice.",
        "links": [
            ("Cybersecurity roadmap", "https://roadmap.sh/cyber-security"),
            ("TryHackMe", "https://tryhackme.com/"),
        ],
        "videos": [("What Is Cyber Security", "https://www.youtube.com/watch?v=inWWhr5tnEA")],
    },
    "digital marketer": {
        "aliases": ["marketing", "digital marketing", "seo", "social media"],
        "skills": ["SEO", "content writing", "analytics", "ads basics", "social media strategy"],
        "tools": ["Google Analytics", "Search Console", "Canva", "Meta Ads", "Google Ads"],
        "roles": ["Digital Marketer", "SEO Analyst", "Content Marketer", "Social Media Manager"],
        "projects": ["SEO audit", "Instagram content plan", "Ad campaign mockup"],
        "salary": "Marketing rewards proof: campaigns, analytics reports, and content samples.",
        "links": [
            ("Google Digital Garage", "https://learndigital.withgoogle.com/digitalgarage"),
            ("Digital marketing courses", "https://www.coursera.org/courses?query=digital%20marketing"),
        ],
        "videos": [],
    },
    "game developer": {
        "aliases": ["game developer", "game development", "gaming engineer", "game engineer", "unity", "unreal"],
        "skills": ["programming", "game logic", "math basics", "physics basics", "level design", "debugging"],
        "tools": ["Unity", "Unreal Engine", "C#", "C++", "Blender", "Git"],
        "roles": ["Game Developer", "Gameplay Programmer", "Unity Developer", "Unreal Developer"],
        "projects": ["2D platformer", "simple racing game", "quiz game", "basic multiplayer prototype"],
        "salary": "Game roles are portfolio-heavy; strong projects matter more than only certificates.",
        "links": [
            ("Unity Learn", "https://learn.unity.com/"),
            ("Unreal Engine learning", "https://dev.epicgames.com/community/learning"),
            ("Game developer roadmap", "https://roadmap.sh/game-developer"),
        ],
        "videos": [
            ("Unity Beginner Tutorial", "https://www.youtube.com/results?search_query=unity+beginner+tutorial+full+course"),
            ("Unreal Engine Beginner Tutorial", "https://www.youtube.com/results?search_query=unreal+engine+beginner+tutorial+full+course"),
        ],
    },
}

QUIZZES = {
    "career": {
        "title": "Which career suits me?",
        "questions": [
            ("Which activity do you enjoy most?", ["Coding", "Analyzing data", "Designing screens", "Talking to people"]),
            ("Which subject feels easiest?", ["Computer", "Math", "Arts/design", "Commerce/management"]),
            ("Preferred work style?", ["Building products", "Solving patterns", "Creative work", "Planning/leading"]),
        ],
    },
    "python": {
        "title": "Python Basics Quiz",
        "questions": [
            ("Which keyword creates a function?", ["def", "func", "method", "make"]),
            ("Which type stores true/false?", ["boolean", "list", "string", "tuple"]),
            ("What does a loop help with?", ["Repeat tasks", "Style pages", "Store files", "Create passwords"]),
        ],
    },
    "aptitude": {
        "title": "Aptitude Test",
        "questions": [
            ("If 5 pens cost 50, one pen costs?", ["10", "5", "50", "25"]),
            ("Next number: 2, 4, 8, 16", ["32", "24", "20", "18"]),
            ("Opposite of expand?", ["contract", "increase", "open", "grow"]),
        ],
    },
    "communication": {
        "title": "Communication Skill Test",
        "questions": [
            ("Best first step before replying?", ["Listen fully", "Interrupt", "Guess", "Ignore"]),
            ("Good presentation habit?", ["Clear structure", "Read fast", "No eye contact", "No examples"]),
            ("In an interview, answers should be?", ["Clear and honest", "Very long", "Unrelated", "Memorized only"]),
        ],
    },
    "uiux": {
        "title": "UI/UX Interest Test",
        "questions": [
            ("UX mainly focuses on?", ["User experience", "Only colors", "Database", "Server speed"]),
            ("A wireframe is?", ["Basic layout", "Final logo", "Backend code", "Ad copy"]),
            ("Good design starts with?", ["User needs", "Random colors", "More buttons", "No testing"]),
        ],
    },
}


def get_db():
    return sqlite3.connect(DB_PATH)


def init_db():
    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE,
            password TEXT,
            email TEXT,
            is_admin INTEGER DEFAULT 0,
            reset_token TEXT,
            reset_expires TEXT
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS history(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            role TEXT,
            message TEXT,
            source_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS profiles(
            username TEXT PRIMARY KEY,
            interests TEXT,
            subjects TEXT,
            skills TEXT,
            marks TEXT,
            education_level TEXT,
            work_style TEXT,
            salary_goals TEXT,
            suggested_career TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS goals(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            title TEXT,
            completed INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS bookmarks(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            label TEXT,
            url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS resources(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            label TEXT,
            url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS quiz_results(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT,
            quiz_type TEXT,
            result TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """
    )

    for table, columns in {
        "users": {"email": "TEXT", "is_admin": "INTEGER DEFAULT 0", "reset_token": "TEXT", "reset_expires": "TEXT"},
        "history": {"role": "TEXT DEFAULT 'assistant'", "message": "TEXT", "source_url": "TEXT"},
    }.items():
        cursor.execute(f"PRAGMA table_info({table})")
        existing = {row[1] for row in cursor.fetchall()}
        for column, definition in columns.items():
            if column not in existing:
                cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    conn.commit()
    conn.close()


def clean_text(text):
    return re.sub(r"\s+", " ", text or "").strip()


def valid_email(value):
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value or ""))


def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(24)
    return session["csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


def check_csrf():
    token = request.form.get("csrf_token") or (request.get_json(silent=True) or {}).get("csrf_token")
    return token and token == session.get("csrf_token")


def rate_limited(username):
    now = datetime.utcnow()
    events = [t for t in rate_limits.get(username, []) if now - t < RATE_LIMIT_WINDOW]
    if len(events) >= RATE_LIMIT_MAX:
        rate_limits[username] = events
        return True
    events.append(now)
    rate_limits[username] = events
    return False


def login_required():
    return "user" in session


def admin_required():
    return bool(session.get("is_admin"))


def save_message(username, role, message, source_url=None):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        "INSERT INTO history(username, role, message, source_url) VALUES(?,?,?,?)",
        (username, role, message, source_url),
    )
    conn.commit()
    conn.close()


def extract_url(text):
    match = re.search(r"https?://[^\s]+", text or "")
    return match.group(0).rstrip(".,)") if match else None


def has_any_term(text, terms):
    lowered = (text or "").lower()
    words = set(re.findall(r"[a-z0-9]+", lowered))
    for term in terms:
        term = term.lower()
        if " " in term and term in lowered:
            return True
        if " " not in term and term in words:
            return True
    return False


def is_study_or_career_topic(text):
    lowered = (text or "").lower()
    words = set(re.findall(r"[a-z0-9]+", lowered))
    return match_career(text)[0] is not None or any(keyword in lowered if " " in keyword else keyword in words for keyword in STUDY_CAREER_KEYWORDS)


def detect_off_topic(text):
    lowered = (text or "").lower()
    words = set(re.findall(r"[a-z0-9]+", lowered))
    for keyword in OFF_TOPIC_KEYWORDS:
        if keyword in lowered if " " in keyword else keyword in words:
            return keyword
    return None


def is_career_intent(text):
    lowered = (text or "").lower()
    career_terms = [
        "career", "job", "jobs", "role", "salary", "roadmap", "internship", "placement",
        "become", "get into", "pursue", "engineer", "developer", "analyst", "designer",
        "marketer", "manager", "resume", "interview",
    ]
    return any(term in lowered for term in career_terms) or match_career(text)[0] is not None


def is_weak_ai_reply(reply):
    if not reply:
        return True
    lowered = reply.lower()
    weak_phrases = [
        "hello. i can answer questions",
        "send a related question",
        "i can help with studies",
        "please provide more",
    ]
    return len(reply.strip()) < 120 or any(phrase in lowered for phrase in weak_phrases)


def match_career(text):
    for career, data in CAREER_LIBRARY.items():
        if has_any_term(text, [career] + data["aliases"]):
            return career, data
    return None, None


def format_links(links):
    return "\n".join(f"- {label}: {url}" for label, url in links)


def extract_learning_topic(text):
    cleaned = re.sub(r"https?://\S+", " ", text or "")
    cleaned = re.sub(r"[^a-zA-Z0-9+#.\s]", " ", cleaned).lower()
    stop_words = {
        "i", "me", "my", "want", "wants", "to", "be", "become", "career", "guidance",
        "for", "about", "help", "learn", "learning", "study", "studies", "explain",
        "what", "how", "is", "are", "the", "a", "an", "in", "on", "of", "and",
        "student", "students", "course", "courses", "job", "jobs",
    }
    words = [word for word in cleaned.split() if word not in stop_words]
    return " ".join(words[:5]).strip() or "career guidance for students"


def youtube_learning_searches(topic):
    searches = [
        f"{topic} roadmap for beginners",
        f"{topic} full course for beginners",
        f"{topic} projects for students",
        f"{topic} interview preparation",
        f"how to become {topic}",
    ]
    return [(f"YouTube search: {query}", f"https://www.youtube.com/results?search_query={quote_plus(query)}") for query in searches]


def career_links_for(text):
    career, data = match_career(text)
    links = data["links"][:] if data else [
        ("Coursera Career Academy", "https://www.coursera.org/career-academy/"),
        ("roadmap.sh", "https://roadmap.sh/"),
        ("freeCodeCamp", "https://www.freecodecamp.org/learn/"),
    ]
    return links[:6]


def video_links_for(text):
    career, data = match_career(text)
    topic = career or extract_learning_topic(text)
    links = data["videos"][:] if data else []
    links.extend(youtube_learning_searches(topic))

    unique = []
    seen = set()
    for label, url in links:
        if url not in seen:
            unique.append((label, url))
            seen.add(url)
    return unique[:8]


def wants_single_resource(text):
    lowered = (text or "").lower()
    single_terms = ["one", "single", "only one", "1 ", "best", "good link", "useful link"]
    resource_terms = ["link", "url", "website", "youtube", "video", "resource"]
    return any(term in lowered for term in single_terms) and any(term in lowered for term in resource_terms)


def best_single_resource_reply(text):
    lowered = (text or "").lower()
    if any(word in lowered for word in ["youtube", "video"]):
        label, url = video_links_for(text)[0]
        return f"Best video recommendation:\n{label}\n{url}\n\nWhy: It is a focused starting point for this study/career topic."

    if any(word in lowered for word in ["study", "studying", "learn", "learning", "student"]):
        return (
            "Best study link:\n"
            "Khan Academy\n"
            "https://www.khanacademy.org/\n\n"
            "Why: It is free, beginner-friendly, and useful for school/college subjects like math, science, history, and programming basics."
        )

    label, url = career_links_for(text)[0]
    return f"Best resource recommendation:\n{label}\n{url}\n\nWhy: It is the strongest starting point for this topic."


def career_roadmap_text(text):
    career, data = match_career(text)
    if not data:
        links = format_links(career_links_for(text))
        videos = format_links(video_links_for(text))
        return (
            "Career roadmap:\n"
            "1. Learn the basics of the field.\n"
            "2. Build beginner projects.\n"
            "3. Create a portfolio or resume.\n"
            "4. Practice interviews and apply for internships.\n\n"
            f"Useful links:\n{links}\n\nLearning videos:\n{videos}"
        )

    return (
        f"Career roadmap for {career.title()}:\n\n"
        f"Required skills: {', '.join(data['skills'])}\n"
        f"Tools to learn: {', '.join(data['tools'])}\n"
        f"Beginner roadmap: basics -> guided practice -> 2-3 projects -> portfolio -> internship applications.\n"
        f"Project ideas: {', '.join(data['projects'])}\n"
        f"Job roles: {', '.join(data['roles'])}\n"
        f"Salary idea: {data['salary']}\n"
        "Interview preparation: revise fundamentals, explain your projects clearly, practice common questions, and prepare examples of problem solving.\n\n"
        f"Courses/resources:\n{format_links(data['links'])}\n\n"
        f"Learning videos:\n{format_links(video_links_for(career))}"
    )


def recommend_career_from_profile(profile):
    text = " ".join(str(value or "") for value in profile.values()).lower()
    scores = {}
    for career, data in CAREER_LIBRARY.items():
        score = sum(1 for term in data["aliases"] + data["skills"] if term.lower() in text)
        if career == "data analyst" and any(word in text for word in ["math", "statistics", "excel"]):
            score += 2
        if career == "ui ux designer" and any(word in text for word in ["design", "creative", "drawing"]):
            score += 2
        if career == "digital marketer" and any(word in text for word in ["communication", "social", "business"]):
            score += 2
        scores[career] = score
    return max(scores, key=scores.get) if scores and max(scores.values()) > 0 else "web developer"


def support_mode_for(message):
    lowered = message.lower()
    if any(word in lowered for word in ["roadmap", "salary", "job role", "interview", "skills", "tools"]):
        return "roadmap"
    if any(word in lowered for word in ["explain", "concept", "meaning", "what is", "how does"]):
        return "explain"
    if any(word in lowered for word in ["write", "draft", "letter", "email", "resume", "cv", "essay", "content"]):
        return "write"
    if any(word in lowered for word in ["brainstorm", "ideas", "project ideas", "topics"]):
        return "brainstorm"
    if any(word in lowered for word in ["question", "answer", "solve", "doubt"]):
        return "answer"
    return "chat"


def fetch_website_text(url):
    parsed = urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError("Please provide a valid website URL.")

    response = requests.get(
        url,
        timeout=12,
        headers={"User-Agent": "Mozilla/5.0 CareerStudyBot/1.0"},
    )
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "header", "footer", "nav"]):
        tag.decompose()

    title = clean_text(soup.title.string if soup.title else "")
    parts = [clean_text(p.get_text(" ")) for p in soup.find_all(["h1", "h2", "h3", "p", "li"])]
    content = " ".join(part for part in parts if len(part) > 25)
    return title, content[:MAX_CONTEXT_CHARS]


def useful_url_summary(question, title, context, url):
    if not context:
        return "I could open the website, but I could not find readable study/career text on it."

    combined = f"{question} {title} {context[:3000]}"
    off_topic = detect_off_topic(combined)
    if off_topic and not is_study_or_career_topic(combined):
        return f"This website looks like it is about {off_topic}. This chatbot is only for study and career purpose. Please send a valid study/career URL."
    if not is_study_or_career_topic(combined):
        return REFUSAL_MESSAGE

    sentences = re.split(r"(?<=[.!?])\s+", context)
    keywords = set(re.findall(r"[a-zA-Z]{4,}", question.lower()))
    ranked = []
    for sentence in sentences:
        lowered = sentence.lower()
        score = sum(1 for keyword in keywords if keyword in lowered)
        if score or len(ranked) < 8:
            ranked.append((score, sentence))

    best = [sentence for _, sentence in sorted(ranked, reverse=True)[:6]]
    summary = " ".join(best)
    useful = "Yes, this looks useful for study/career learning." if is_study_or_career_topic(combined) else "Maybe, but it needs checking."
    links = format_links(career_links_for(combined))
    videos = format_links(video_links_for(combined))
    return (
        f"I read {title or url}.\n\n"
        f"Usefulness: {useful}\n\n"
        f"Important points:\n{summary}\n\n"
        f"Related courses/resources:\n{links}\n\n"
        f"Related learning videos:\n{videos}\n\n"
        f"Source: {url}"
    )


def call_openai(message):
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        return None
    response = requests.post(
        "https://api.openai.com/v1/responses",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": os.getenv("OPENAI_MODEL", "gpt-4.1-mini"),
            "input": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
        },
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data.get("output_text")


def call_gemini(message):
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        return None
    model = os.getenv("GEMINI_MODEL", "gemini-1.5-flash")
    response = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}",
        json={"contents": [{"parts": [{"text": f"{SYSTEM_PROMPT}\n\nUser: {message}"}]}]},
        timeout=30,
    )
    response.raise_for_status()
    parts = response.json()["candidates"][0]["content"]["parts"]
    return "\n".join(part.get("text", "") for part in parts).strip()


def call_groq(message):
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        return None
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": os.getenv("GROQ_MODEL", "llama-3.1-8b-instant"),
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": message},
            ],
            "temperature": 0.5,
        },
        timeout=30,
    )
    response.raise_for_status()
    data = response.json()
    return data["choices"][0]["message"]["content"].strip()


def ai_reply(message):
    provider = os.getenv("LLM_PROVIDER", "").lower()
    try:
        if provider == "groq":
            return call_groq(message)
        if provider == "gemini":
            return call_gemini(message)
        if provider == "openai":
            return call_openai(message)
        return call_groq(message) or call_openai(message) or call_gemini(message)
    except Exception:
        return None


def local_assistant_reply(message):
    lowered = message.lower()
    if wants_single_resource(message):
        return best_single_resource_reply(message)

    if has_any_term(lowered, ["hello", "hi", "hey"]):
        return (
            "Hello. I can answer questions, explain concepts, write study/career content, brainstorm ideas, "
            "read useful study/career URLs, suggest roadmaps, and recommend videos/courses."
        )
    if lowered in {"ok", "okay", "yes", "yeah", "hmm", "fine"}:
        return (
            "Sure. Tell me what you need help with:\n"
            "- a career roadmap\n"
            "- study plan\n"
            "- concept explanation\n"
            "- resume or interview help\n"
            "- project ideas\n"
            "- a study/career website URL to summarize"
        )

    off_topic = detect_off_topic(message)
    if off_topic and not is_study_or_career_topic(message):
        return f"This looks like it is about {off_topic}. This chatbot is only for study and career purpose. Please ask a valid study/career question or send a related URL."
    if not is_study_or_career_topic(message):
        return REFUSAL_MESSAGE

    if support_mode_for(message) == "roadmap" or is_career_intent(message):
        return career_roadmap_text(message)

    mode = support_mode_for(message)
    links = format_links(career_links_for(message))
    videos = format_links(video_links_for(message))
    mode_text = {
        "explain": "Explanation mode: I can explain the concept simply, give examples, and create quick revision notes.",
        "write": "Writing mode: I can draft resumes, emails, essays, study notes, project descriptions, and interview answers.",
        "brainstorm": "Brainstorm mode: I can suggest project ideas, seminar topics, study plans, and portfolio ideas.",
        "answer": "Answer mode: I can solve or answer study/career questions step by step.",
        "chat": "Study assistant: I can answer questions, explain concepts, write content, brainstorm ideas, and talk about study/career topics.",
    }[mode]
    return (
        f"{mode_text}\n\n"
        "Brief study approach: break the topic into small parts, learn basics, practice examples, revise short notes, and test yourself.\n\n"
        f"Useful links:\n{links}\n\nLearning videos:\n{videos}"
    )


def build_reply(message):
    if wants_single_resource(message):
        return best_single_resource_reply(message)

    if is_career_intent(message):
        local_text = career_roadmap_text(message)
        ai_text = ai_reply(
            message
            + "\n\nGive a student-friendly career answer with: overview, required skills, roadmap, projects, "
            "tools, job roles, salary idea, interview prep, courses, and videos. Do not greet only."
        )
        if ai_text and not is_weak_ai_reply(ai_text):
            extras = f"\n\nUseful links:\n{format_links(career_links_for(message))}\n\nLearning videos:\n{format_links(video_links_for(message))}"
            return ai_text + extras
        return local_text

    ai_text = ai_reply(message)
    if ai_text and not is_weak_ai_reply(ai_text):
        extras = f"\n\nUseful links:\n{format_links(career_links_for(message))}\n\nLearning videos:\n{format_links(video_links_for(message))}"
        return ai_text + extras
    return local_assistant_reply(message)


@app.route("/")
def home():
    if not login_required():
        return redirect("/login")
    return render_template("index.html", user=session["user"])


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        if not check_csrf():
            return "Invalid security token", 400
        username = request.form["username"].strip()
        password = request.form["password"]
        if not valid_email(username):
            return "Please use a valid email address as username."
        if len(password) < 8:
            return "Password must be at least 8 characters."

        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users(username,password,email,is_admin) VALUES(?,?,?,?)",
                (username, generate_password_hash(password), username, 1 if username == os.getenv("ADMIN_EMAIL") else 0),
            )
            conn.commit()
            return redirect("/login")
        except sqlite3.IntegrityError:
            return "User already exists"
        finally:
            conn.close()
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if not check_csrf():
            return "Invalid security token", 400
        username = request.form["username"].strip()
        password = request.form["password"]
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT password, is_admin FROM users WHERE username=?", (username,))
        user = cursor.fetchone()
        conn.close()
        if user and check_password_hash(user[0], password):
            session["user"] = username
            session["is_admin"] = bool(user[1])
            csrf_token()
            return redirect("/")
        return "Invalid Login"
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.route("/reset", methods=["GET", "POST"])
def reset_password():
    if request.method == "POST":
        username = request.form["username"].strip()
        conn = get_db()
        cursor = conn.cursor()
        token = secrets.token_urlsafe(24)
        expires = (datetime.utcnow() + timedelta(hours=1)).isoformat()
        cursor.execute("UPDATE users SET reset_token=?, reset_expires=? WHERE username=?", (token, expires, username))
        conn.commit()
        conn.close()
        return f"Demo reset token for {username}: {token}"
    return render_template("reset.html")


@app.route("/chat", methods=["POST"])
def chat():
    if not login_required():
        return jsonify({"error": "Please login first."}), 401
    if not check_csrf():
        return jsonify({"error": "Invalid security token."}), 400
    if rate_limited(session["user"]):
        return jsonify({"reply": "Too many messages. Please wait a few minutes and try again."}), 429

    payload = request.get_json(silent=True) or {}
    message = clean_text(payload.get("message", ""))
    if not message:
        return jsonify({"reply": "Please type a message first."})

    url = extract_url(message)
    save_message(session["user"], "user", message, url)
    try:
        if url:
            title, context = fetch_website_text(url)
            reply = useful_url_summary(message, title, context, url)
        else:
            reply = build_reply(message)
    except Exception as exc:
        reply = f"I could not read that website right now. Reason: {exc}"
    save_message(session["user"], "assistant", reply, url)
    return jsonify({"reply": reply, "source_url": url, "created_at": datetime.utcnow().isoformat()})


@app.route("/profile", methods=["GET", "POST"])
def profile():
    if not login_required():
        return redirect("/login")
    if request.method == "POST":
        if not check_csrf():
            return "Invalid security token", 400
        fields = {
            "interests": request.form.get("interests", ""),
            "subjects": request.form.get("subjects", ""),
            "skills": request.form.get("skills", ""),
            "marks": request.form.get("marks", ""),
            "education_level": request.form.get("education_level", ""),
            "work_style": request.form.get("work_style", ""),
            "salary_goals": request.form.get("salary_goals", ""),
        }
        suggested = recommend_career_from_profile(fields)
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            """
            INSERT INTO profiles(username, interests, subjects, skills, marks, education_level, work_style, salary_goals, suggested_career)
            VALUES(?,?,?,?,?,?,?,?,?)
            ON CONFLICT(username) DO UPDATE SET
            interests=excluded.interests, subjects=excluded.subjects, skills=excluded.skills, marks=excluded.marks,
            education_level=excluded.education_level, work_style=excluded.work_style, salary_goals=excluded.salary_goals,
            suggested_career=excluded.suggested_career, updated_at=CURRENT_TIMESTAMP
            """,
            (session["user"], *fields.values(), suggested),
        )
        conn.commit()
        conn.close()
        return redirect("/dashboard")
    return render_template("profile.html")


@app.route("/dashboard", methods=["GET", "POST"])
def dashboard():
    if not login_required():
        return redirect("/login")
    conn = get_db()
    cursor = conn.cursor()
    if request.method == "POST":
        if not check_csrf():
            return "Invalid security token", 400
        action = request.form.get("action")
        if action == "goal":
            cursor.execute("INSERT INTO goals(username,title) VALUES(?,?)", (session["user"], request.form["title"]))
        elif action == "bookmark":
            cursor.execute("INSERT INTO bookmarks(username,label,url) VALUES(?,?,?)", (session["user"], request.form["label"], request.form["url"]))
        elif action == "complete_goal":
            cursor.execute("UPDATE goals SET completed=1 WHERE id=? AND username=?", (request.form["id"], session["user"]))
        conn.commit()

    profile_row = cursor.execute("SELECT * FROM profiles WHERE username=?", (session["user"],)).fetchone()
    goals = cursor.execute("SELECT id,title,completed FROM goals WHERE username=? ORDER BY id DESC", (session["user"],)).fetchall()
    bookmarks = cursor.execute("SELECT label,url FROM bookmarks WHERE username=? ORDER BY id DESC", (session["user"],)).fetchall()
    history = cursor.execute("SELECT role,message,created_at FROM history WHERE username=? ORDER BY id DESC LIMIT 8", (session["user"],)).fetchall()
    quizzes = cursor.execute("SELECT quiz_type,result,created_at FROM quiz_results WHERE username=? ORDER BY id DESC LIMIT 5", (session["user"],)).fetchall()
    conn.close()

    suggested = profile_row[8] if profile_row else None
    roadmap = career_roadmap_text(suggested or "career") if suggested else None
    return render_template("dashboard.html", profile=profile_row, goals=goals, bookmarks=bookmarks, history=history, quizzes=quizzes, roadmap=roadmap)


@app.route("/roadmap")
def roadmap():
    if not login_required():
        return redirect("/login")
    career = request.args.get("career", "")
    return render_template("roadmap.html", roadmap=career_roadmap_text(career), career=career)


@app.route("/quiz", methods=["GET", "POST"])
def quiz():
    if not login_required():
        return redirect("/login")
    quiz_type = request.args.get("type", "career")
    quiz_data = QUIZZES.get(quiz_type, QUIZZES["career"])
    result = None
    if request.method == "POST":
        if not check_csrf():
            return "Invalid security token", 400
        answers = " ".join(request.form.getlist("answer"))
        result = recommend_career_from_profile({"answers": answers}) if quiz_type == "career" else f"{quiz_data['title']} completed. Review weak areas and practice daily."
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO quiz_results(username,quiz_type,result) VALUES(?,?,?)", (session["user"], quiz_type, result))
        conn.commit()
        conn.close()
    return render_template("quiz.html", quiz_type=quiz_type, quiz=quiz_data, result=result, quizzes=QUIZZES)


@app.route("/history")
def history():
    if not login_required():
        return redirect("/login")
    conn = get_db()
    cursor = conn.cursor()
    rows = cursor.execute(
        "SELECT role, message, source_url, created_at FROM history WHERE username=? ORDER BY id DESC",
        (session["user"],),
    ).fetchall()
    conn.close()
    return render_template("history.html", rows=rows, user=session["user"])


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if not login_required() or not admin_required():
        return "Admin access only", 403
    conn = get_db()
    cursor = conn.cursor()
    if request.method == "POST":
        if not check_csrf():
            return "Invalid security token", 400
        action = request.form.get("action")
        if action == "resource":
            cursor.execute("INSERT INTO resources(category,label,url) VALUES(?,?,?)", (request.form["category"], request.form["label"], request.form["url"]))
        elif action == "delete_history":
            cursor.execute("DELETE FROM history WHERE id=?", (request.form["id"],))
        conn.commit()
    users = cursor.execute("SELECT id,username,is_admin FROM users ORDER BY id DESC").fetchall()
    resources = cursor.execute("SELECT id,category,label,url FROM resources ORDER BY id DESC").fetchall()
    history_rows = cursor.execute("SELECT id,username,role,message FROM history ORDER BY id DESC LIMIT 30").fetchall()
    conn.close()
    return render_template("admin.html", users=users, resources=resources, history_rows=history_rows)


init_db()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
