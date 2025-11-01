from flask import Flask, render_template, request, redirect, url_for, session
import sqlite3
import pandas as pd
import os
from werkzeug.utils import secure_filename
import PyPDF2
import docx
from fuzzywuzzy import fuzz, process

app = Flask(__name__)
app.secret_key = "secret123"

# ==============================
# Load dataset
# ==============================
CSV_PATH = r"D:\AI Career Consellor\database.csv"
df = pd.read_csv(CSV_PATH)
df.columns = [c.strip() for c in df.columns]

# Merge Skills + Interests
df["combined"] = df["Skills"].astype(str) + "," + df["Interests"].astype(str)
df['combined'] = df['combined'].apply(
    lambda x: [s.strip().lower() for s in x.split(",")] if isinstance(x, str) else []
)

# Career -> Skills mapping
career_skill_map = df.groupby("Suggested_Career")["combined"].apply(
    lambda lists: [skill for sublist in lists for skill in sublist]
).to_dict()

# ==============================
# Skill normalization
# ==============================
SKILL_SYNONYMS = {
    "debating": "debate", "debate": "debate",
    "dancing": "dance", "dance": "dance",
    "singing": "sing", "sing": "sing",
    "cooking": "cooking", "cook": "cooking",
    "math problem solving": "mathematics",
    "problem solving": "mathematics", "maths": "mathematics",
    "dsa": "dsa", "data structures": "dsa", "data structure": "dsa",
    "algorithms": "dsa", "algorithm": "dsa",
    "accounting": "finance"
}

def normalize_skill(skill):
    skill = skill.lower().strip()
    return SKILL_SYNONYMS.get(skill, skill)

ALLOWED_SKILLS = set(skill for sublist in df['Skills'] for skill in sublist)

# ==============================
# Roadmaps & Trends
# ==============================
# Added optional GFG link for each skill
skill_roadmap_map = {
    "python": ["https://roadmap.sh/python", "https://youtu.be/_uQrJ0TkZlc", "https://www.geeksforgeeks.org/python-programming-language/"],
    "java": ["https://roadmap.sh/java", "https://youtu.be/rrLJ4gqkETg", "https://www.geeksforgeeks.org/java/"],
    "c++": ["https://roadmap.sh/cpp", "https://youtu.be/vLnPwxZdW4Y", "https://www.geeksforgeeks.org/c-plus-plus/"],
    "c": ["https://www.learn-c.org/", "https://youtu.be/KJgsSFOSQv0", "https://www.geeksforgeeks.org/c-programming-language/"],
    "sql": ["https://roadmap.sh/sql", "https://youtu.be/HXV3zeQKqGY", "https://www.geeksforgeeks.org/sql-tutorial/"],
    "html": ["https://developer.mozilla.org/en-US/docs/Web/HTML", "https://youtu.be/pQN-pnXPaVg", "https://www.geeksforgeeks.org/html/"],
    "css": ["https://developer.mozilla.org/en-US/docs/Web/CSS", "https://youtu.be/1Rs2ND1ryYc", "https://www.geeksforgeeks.org/css/"],
    "javascript": ["https://roadmap.sh/javascript", "https://youtu.be/W6NZfCO5SIk", "https://www.geeksforgeeks.org/javascript/"],
    "react": ["https://roadmap.sh/react", "https://youtu.be/bMknfKXIFA8", "https://www.geeksforgeeks.org/reactjs-tutorial/"],
    "r": ["https://www.datamentor.io/r-programming/", "https://youtu.be/_V8eKsto3Ug", "https://www.geeksforgeeks.org/r-programming-language/"]
}

career_trends_global = {
    "Web Developer": {"today": "High 🌍", "future": "Very High 🌐"},
    "Frontend Developer": {"today": "High 🎨", "future": "Very High 🚀"},
    "Backend Developer": {"today": "High ⚙️", "future": "Extremely High 🔥"},
    "Data Scientist": {"today": "High 📊", "future": "Extremely High 🤖"},
    "AI Engineer": {"today": "Growing 🚀", "future": "Explosive 🌟"},
    "Full Stack Developer": {"today": "High 🖥️", "future": "Very High 🌐"},
    "Accountant": {"today": "Stable 💰", "future": "Moderate 📉"},
    "Mathematician": {"today": "Moderate 📘", "future": "High 📈"},
    "Software Engineer": {"today": "High 💻", "future": "Very High 🚀"},
    "Software Developer": {"today": "High 💻", "future": "Very High 🚀"},
}

# ==============================
# Resume Upload + Skill Extraction
# ==============================
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"pdf", "docx"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def extract_text_from_pdf(filepath):
    text = ""
    with open(filepath, "rb") as f:
        reader = PyPDF2.PdfReader(f)
        for page in reader.pages:
            text += page.extract_text() or ""
    return text

def extract_text_from_docx(filepath):
    doc = docx.Document(filepath)
    return "\n".join([para.text for para in doc.paragraphs])

def extract_skills_from_text(text):
    text_words = [w.strip().lower() for w in text.replace(",", " ").split()]
    found_skills = set()
    for word in text_words:
        normalized_word = normalize_skill(word)
        if normalized_word in ALLOWED_SKILLS:
            found_skills.add(normalized_word)
        else:
            match = process.extractOne(normalized_word, ALLOWED_SKILLS)
            if match and match[1] >= 80:
                found_skills.add(match[0])
    return list(found_skills)

# ==============================
# Career Suggestion Logic
# ==============================
def suggest_careers(user_skills_set):
    career_matches = []
    for career, required_skills in career_skill_map.items():
        normalized_required = set(normalize_skill(s) for s in required_skills)
        matched = user_skills_set & normalized_required
        missing = normalized_required - user_skills_set
        match_percent = round((len(matched) / len(normalized_required)) * 100, 2) if normalized_required else 0

        if match_percent > 0:
            roadmap_links = {skill: skill_roadmap_map.get(skill, ["#", "#"]) for skill in missing}
            trend_info = career_trends_global.get(career, {"today": "Moderate 🌍", "future": "High 🚀"})
            career_matches.append({
                "career": career,
                "match_percent": match_percent,
                "required": list(normalized_required),
                "matched": list(matched),
                "missing": list(missing),
                "roadmap": roadmap_links,
                "current_demand": trend_info["today"],
                "future_demand": trend_info["future"]
            })

    if not career_matches:
        for career, required_skills in career_skill_map.items():
            normalized_required = set(normalize_skill(s) for s in required_skills)
            score = fuzz.token_sort_ratio(" ".join(user_skills_set), " ".join(normalized_required))
            if score >= 50:
                trend_info = career_trends_global.get(career, {"today": "Moderate 🌍", "future": "High 🚀"})
                career_matches.append({
                    "career": career,
                    "match_percent": score,
                    "required": list(normalized_required),
                    "matched": [],
                    "missing": list(normalized_required),
                    "roadmap": {},
                    "current_demand": trend_info["today"],
                    "future_demand": trend_info["future"]
                })
    return sorted(career_matches, key=lambda x: x["match_percent"], reverse=True)[:5]

# ==============================
# Database + Routes
# ==============================
def init_db():
    conn = sqlite3.connect("users.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                 username TEXT UNIQUE,
                 password TEXT)''')
    conn.commit()
    conn.close()
init_db()

@app.route("/")
def home():
    return redirect(url_for("form") if "username" in session else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")

        conn = sqlite3.connect("users.db")
        c = conn.cursor()

        try:
            # Insert new user into database
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)", (username, password))
            conn.commit()
            conn.close()

            # ✅ Automatically log the user in
            session["username"] = username

            # ✅ Redirect directly to the Career Guidance page
            return redirect(url_for("form"))  # 'form' is your career page route name

        except sqlite3.IntegrityError:
            return render_template("register.html", error="Username already exists")

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username")
        password = request.form.get("password")
        conn = sqlite3.connect("users.db")
        c = conn.cursor()
        c.execute("SELECT * FROM users WHERE username=? AND password=?", (username, password))
        user = c.fetchone()
        conn.close()
        if user:
            session["username"] = username
            return redirect(url_for("form"))
        else:
            return render_template("login.html", error="Invalid username or password")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("username", None)
    return redirect(url_for("login"))

@app.route("/form", methods=["GET", "POST"])
def form():
    if "username" not in session:
        return redirect(url_for("login"))

    if request.method == "POST":
        name = request.form.get("name")
        input_type = request.form.get("input_type")

        if input_type == "manual":
            skills = request.form.get("skills", "")
        elif input_type == "resume":
            file = request.files.get("resume")
            if file and allowed_file(file.filename):
                filename = file.filename
                filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                file.save(filepath)
                text = extract_text_from_pdf(filepath) if filename.endswith(".pdf") else extract_text_from_docx(filepath)
                extracted_skills = extract_skills_from_text(text)
                skills = ",".join(extracted_skills)
            else:
                return render_template("form.html", error="Please upload a valid PDF or DOCX resume")
        else:
            return render_template("form.html", error="Invalid input type selected")

        user_skills_set = set(normalize_skill(s) for s in skills.split(",") if s.strip())
        career_matches = suggest_careers(user_skills_set)

        return render_template(
            "result.html",
            name=name,
            skills=list(user_skills_set),
            career_matches=career_matches
        )

    return render_template("form.html")

if __name__ == "__main__":
    app.run(debug=True) 