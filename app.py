from flask import Flask, render_template, request, redirect, session, jsonify
import sqlite3
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

app = Flask(__name__)
app.secret_key = "secret123"

# ---------- Create DB ----------
conn = sqlite3.connect("users.db")
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE,
    password TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS history(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT,
    career TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

conn.commit()
conn.close()

# ---------- ML Model ----------
data = pd.read_csv("career_data.csv")

X = data[['coding','math','design','communication','management']]
y = data['career']

model = RandomForestClassifier()
model.fit(X, y)

# ---------- Routes ----------
@app.route("/")
def home():
    if "user" not in session:
        return redirect("/login")
    return render_template("index.html", user=session["user"])

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()

        try:
            cursor.execute(
                "INSERT INTO users(username,password) VALUES(?,?)",
                (username,password)
            )
            conn.commit()
            conn.close()
            return redirect("/login")
        except:
            conn.close()
            return "User already exists"

    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE username=? AND password=?",
            (username,password)
        )

        user = cursor.fetchone()
        conn.close()

        if user:
            session["user"] = username
            return redirect("/")
        else:
            return "Invalid Login"

    return render_template("login.html")

@app.route("/logout")
def logout():
    session.pop("user", None)
    return redirect("/login")

@app.route("/predict", methods=["POST"])
def predict():
    data = request.json

    features = [[
        data["coding"],
        data["math"],
        data["design"],
        data["communication"],
        data["management"]
    ]]

    result = model.predict(features)[0]

    # Save history
    if "user" in session:
        conn = sqlite3.connect("users.db")
        cursor = conn.cursor()

        cursor.execute(
            "INSERT INTO history(username, career) VALUES(?,?)",
            (session["user"], result)
        )

        conn.commit()
        conn.close()

    return jsonify({"career": result})

@app.route("/history")
def history():
    if "user" not in session:
        return redirect("/login")

    conn = sqlite3.connect("users.db")
    cursor = conn.cursor()

    cursor.execute(
        "SELECT career, created_at FROM history WHERE username=? ORDER BY id DESC",
        (session["user"],)
    )

    rows = cursor.fetchall()
    conn.close()

    return render_template("history.html", rows=rows, user=session["user"])

if __name__ == "__main__":
    app.run(debug=True)