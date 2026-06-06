"""
SecureNotes - Уязвимое приложение для кибер-лаборатории
ВНИМАНИЕ: Этот код содержит намеренные уязвимости для учебных целей.
НЕ использовать в продакшене!
"""

import os
import sqlite3
import hashlib
import random
import string
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, g, jsonify, send_from_directory
)

app = Flask(__name__)
# VULN-5: Секрет захардкожен прямо в коде
app.secret_key = "supersecret123"

DATABASE = "securenotes.db"
UPLOAD_FOLDER = "uploads"


# ─── DB helpers ─────────────────────────────────────────────────────────────

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db


@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            email TEXT,
            role TEXT DEFAULT 'user'
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS notes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            is_public INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS files (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            original_name TEXT NOT NULL,
            uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Тестовые пользователи
    # VULN-3: Пароли хешируются MD5 (без соли)
    admin_pass = hashlib.md5(b"admin123").hexdigest()
    alice_pass = hashlib.md5(b"password").hexdigest()
    bob_pass   = hashlib.md5(b"123456").hexdigest()
    try:
        db.execute("INSERT INTO users (username,password,email,role) VALUES (?,?,?,?)",
                   ("admin", admin_pass, "admin@securenotes.local", "admin"))
        db.execute("INSERT INTO users (username,password,email,role) VALUES (?,?,?,?)",
                   ("alice", alice_pass, "alice@example.com", "user"))
        db.execute("INSERT INTO users (username,password,email,role) VALUES (?,?,?,?)",
                   ("bob", bob_pass, "bob@example.com", "user"))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (1, "Admin Secret", "DB password: Tr0ub4dor&3, API key: sk-abc123xyz", 0))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (2, "My diary", "Today I bought a cat named Whiskers", 0))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (2, "Public note", "Hello world! This is Alice.", 1))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (3, "Shopping list", "Milk, eggs, bread", 0))
    except sqlite3.IntegrityError:
        pass
    db.commit()
    db.close()


# ─── Auth helpers ────────────────────────────────────────────────────────────

def current_user():
    if "user_id" not in session:
        return None
    db = get_db()
    return db.execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()


def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


# ─── Routes ──────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    user = current_user()
    db = get_db()
    public_notes = db.execute(
        "SELECT notes.*, users.username FROM notes "
        "JOIN users ON notes.user_id = users.id "
        "WHERE notes.is_public = 1 ORDER BY created_at DESC LIMIT 10"
    ).fetchall()
    return render_template("index.html", user=user, public_notes=public_notes)


@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        email    = request.form.get("email", "")
        # VULN-3: MD5 без соли
        pw_hash = hashlib.md5(password.encode()).hexdigest()
        db = get_db()
        try:
            db.execute("INSERT INTO users (username,password,email) VALUES (?,?,?)",
                       (username, pw_hash, email))
            db.commit()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            error = "Username already taken"
    return render_template("register.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    # VULN-4: Нет rate limiting — можно брутфорсить бесконечно
    error = None
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        pw_hash  = hashlib.md5(password.encode()).hexdigest()
        db = get_db()
        # VULN-1: SQL Injection — username не параметризован
        query = f"SELECT * FROM users WHERE username='{username}' AND password='{pw_hash}'"
        user  = db.execute(query).fetchone()
        if user:
            session["user_id"]  = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("dashboard"))
        else:
            error = "Invalid credentials"
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    user = current_user()
    db   = get_db()
    notes = db.execute(
        "SELECT * FROM notes WHERE user_id=? ORDER BY created_at DESC",
        (user["id"],)
    ).fetchall()
    files = db.execute(
        "SELECT * FROM files WHERE user_id=? ORDER BY uploaded_at DESC",
        (user["id"],)
    ).fetchall()
    return render_template("dashboard.html", user=user, notes=notes, files=files)


@app.route("/notes/new", methods=["GET", "POST"])
@login_required
def new_note():
    user = current_user()
    if request.method == "POST":
        title   = request.form["title"]
        # VULN-2: Содержимое не санируется → XSS
        content   = request.form["content"]
        is_public = 1 if request.form.get("is_public") else 0
        db = get_db()
        db.execute(
            "INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
            (user["id"], title, content, is_public)
        )
        db.commit()
        return redirect(url_for("dashboard"))
    return render_template("new_note.html", user=user)


@app.route("/notes/<int:note_id>")
def view_note(note_id):
    # VULN-IDOR: ID ноты в URL, авторизация не проверяется
    db   = get_db()
    note = db.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    if not note:
        return "Note not found", 404
    user = current_user()
    return render_template("view_note.html", note=note, user=user)


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def delete_note(note_id):
    # VULN-IDOR: удаление чужих заметок без проверки владельца
    db = get_db()
    db.execute("DELETE FROM notes WHERE id=?", (note_id,))
    db.commit()
    return redirect(url_for("dashboard"))


@app.route("/search")
@login_required
def search():
    # VULN-1: SQL Injection в поиске
    user  = current_user()
    query = request.args.get("q", "")
    db    = get_db()
    # Уязвимый запрос — параметр q вставляется напрямую
    sql     = f"SELECT notes.*, users.username FROM notes JOIN users ON notes.user_id=users.id WHERE notes.title LIKE '%{query}%'"
    results = db.execute(sql).fetchall()
    return render_template("search.html", user=user, results=results, query=query)


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    user  = current_user()
    error = None
    if request.method == "POST":
        f = request.files.get("file")
        if f:
            # VULN-6: Path traversal — имя файла не санируется
            filename = f.filename  # напр. "../../app.py"
            save_path = os.path.join(UPLOAD_FOLDER, filename)
            os.makedirs(os.path.dirname(save_path), exist_ok=True)
            f.save(save_path)
            db = get_db()
            db.execute(
                "INSERT INTO files (user_id,filename,original_name) VALUES (?,?,?)",
                (user["id"], filename, filename)
            )
            db.commit()
            return redirect(url_for("dashboard"))
        error = "No file"
    return render_template("upload.html", user=user, error=error)


@app.route("/files/<path:filename>")
@login_required
def download_file(filename):
    # VULN-6: Path traversal — можно читать произвольные файлы
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route("/api/notes")
@login_required
def api_notes():
    user = current_user()
    db   = get_db()
    notes = db.execute(
        "SELECT id,title,content,is_public,created_at FROM notes WHERE user_id=?",
        (user["id"],)
    ).fetchall()
    return jsonify([dict(n) for n in notes])


@app.route("/api/notes/<int:note_id>")
def api_note_detail(note_id):
    # VULN-IDOR через API тоже
    db   = get_db()
    note = db.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    if not note:
        return jsonify({"error": "not found"}), 404
    return jsonify(dict(note))


@app.route("/profile")
@login_required
def profile():
    user = current_user()
    return render_template("profile.html", user=user)


# ─── Generate weak token (VULN-5) ───────────────────────────────────────────
@app.route("/api/token")
@login_required
def generate_token():
    user = current_user()
    # VULN-5: Слабый генератор случайных чисел (не криптостойкий)
    token = "".join(random.choices(string.ascii_letters + string.digits, k=16))
    return jsonify({"token": token, "user_id": user["id"], "username": user["username"]})


if __name__ == "__main__":
    if not os.path.exists(DATABASE):
        init_db()
    else:
        init_db()  # safe: INSERT OR IGNORE handled by try/except
    app.run(debug=True, host="0.0.0.0", port=5000)
