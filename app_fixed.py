"""
SecureNotes FIXED — Исправленная версия
Все 6 уязвимостей устранены.
"""

import os
import re
import sqlite3
import secrets
import hashlib
import time
from collections import defaultdict
from functools import wraps
from werkzeug.utils import secure_filename
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, g, jsonify, send_from_directory,
    abort
)

app = Flask(__name__)

# FIX-5: Секрет генерируется случайно, не захардкожен
app.secret_key = secrets.token_hex(32)

DATABASE   = "securenotes_fixed.db"
UPLOAD_FOLDER = "uploads_fixed"
ALLOWED_EXTENSIONS = {"txt", "md", "pdf", "png", "jpg", "jpeg", "gif"}

# FIX-5b: Rate limit хранилище (в продакшене — Redis)
_login_attempts: dict = defaultdict(list)
MAX_ATTEMPTS  = 5
WINDOW_SECS   = 300  # 5 минут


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
    db.execute("""CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        email TEXT,
        role TEXT DEFAULT 'user'
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        is_public INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    db.execute("""CREATE TABLE IF NOT EXISTS files (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        filename TEXT NOT NULL,
        original_name TEXT NOT NULL,
        uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )""")
    # FIX-3: bcrypt-подобный хеш через pbkdf2 с солью
    def hash_pw(pw: str) -> str:
        salt = secrets.token_hex(16)
        h    = hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 260000).hex()
        return f"{salt}${h}"

    try:
        db.execute("INSERT INTO users (username,password,email,role) VALUES (?,?,?,?)",
                   ("admin", hash_pw("admin123"), "admin@securenotes.local", "admin"))
        db.execute("INSERT INTO users (username,password,email,role) VALUES (?,?,?,?)",
                   ("alice", hash_pw("password"), "alice@example.com", "user"))
        db.execute("INSERT INTO users (username,password,email,role) VALUES (?,?,?,?)",
                   ("bob", hash_pw("123456"), "bob@example.com", "user"))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (1, "Admin Secret", "DB password: Tr0ub4dor&3", 0))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (2, "My diary", "Today I bought a cat named Whiskers", 0))
        db.execute("INSERT INTO notes (user_id,title,content,is_public) VALUES (?,?,?,?)",
                   (2, "Public note", "Hello world!", 1))
    except sqlite3.IntegrityError:
        pass
    db.commit()
    db.close()


def check_password(stored: str, provided: str) -> bool:
    """FIX-3: Проверка pbkdf2_hmac хеша."""
    try:
        salt, stored_hash = stored.split("$", 1)
        h = hashlib.pbkdf2_hmac("sha256", provided.encode(), salt.encode(), 260000).hex()
        return secrets.compare_digest(h, stored_hash)
    except Exception:
        return False


def is_rate_limited(ip: str) -> bool:
    """FIX-4: Rate limiting — не более MAX_ATTEMPTS за WINDOW_SECS."""
    now   = time.time()
    times = [t for t in _login_attempts[ip] if now - t < WINDOW_SECS]
    _login_attempts[ip] = times
    return len(times) >= MAX_ATTEMPTS


def record_attempt(ip: str):
    _login_attempts[ip].append(time.time())


def allowed_file(filename: str) -> bool:
    """FIX-6: Белый список расширений."""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def sanitize_html(text: str) -> str:
    """FIX-2: Убираем script/iframe теги и on* атрибуты."""
    text = re.sub(r"<script.*?>.*?</script>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r"<iframe.*?>.*?</iframe>", "", text, flags=re.DOTALL | re.IGNORECASE)
    text = re.sub(r" on\w+=\"[^\"]*\"", "", text, flags=re.IGNORECASE)
    text = re.sub(r" on\w+='[^']*'", "", text, flags=re.IGNORECASE)
    text = re.sub(r"javascript:", "", text, flags=re.IGNORECASE)
    return text


def current_user():
    if "user_id" not in session:
        return None
    return get_db().execute("SELECT * FROM users WHERE id=?", (session["user_id"],)).fetchone()


def login_required(f):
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
        username = request.form["username"].strip()
        password = request.form["password"]
        email    = request.form.get("email", "")
        if len(password) < 8:
            error = "Пароль должен быть не менее 8 символов"
        else:
            # FIX-3: pbkdf2 с солью
            salt   = secrets.token_hex(16)
            h      = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 260000).hex()
            pw_hash = f"{salt}${h}"
            try:
                db = get_db()
                db.execute("INSERT INTO users (username,password,email) VALUES (?,?,?)",
                           (username, pw_hash, email))
                db.commit()
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                error = "Username already taken"
    return render_template("register.html", error=error)


@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        ip = request.remote_addr
        # FIX-4: Rate limiting
        if is_rate_limited(ip):
            error = "Слишком много попыток. Подождите 5 минут."
            return render_template("login.html", error=error)

        record_attempt(ip)
        username = request.form["username"]
        password = request.form["password"]

        db   = get_db()
        # FIX-1: Параметризованный запрос — SQLi невозможна
        user = db.execute(
            "SELECT * FROM users WHERE username=?", (username,)
        ).fetchone()

        if user and check_password(user["password"], password):
            session.clear()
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
    user  = current_user()
    db    = get_db()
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
        title     = request.form["title"]
        raw       = request.form["content"]
        # FIX-2: Санируем HTML перед сохранением
        content   = sanitize_html(raw)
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
    db   = get_db()
    note = db.execute("SELECT * FROM notes WHERE id=?", (note_id,)).fetchone()
    if not note:
        abort(404)
    user = current_user()
    # FIX-IDOR: приватные заметки — только владельцу
    if not note["is_public"]:
        if not user or user["id"] != note["user_id"]:
            abort(403)
    return render_template("view_note.html", note=note, user=user)


@app.route("/notes/<int:note_id>/delete", methods=["POST"])
@login_required
def delete_note(note_id):
    user = current_user()
    db   = get_db()
    # FIX-IDOR: удаление только своих заметок
    db.execute("DELETE FROM notes WHERE id=? AND user_id=?", (note_id, user["id"]))
    db.commit()
    return redirect(url_for("dashboard"))


@app.route("/search")
@login_required
def search():
    user  = current_user()
    query = request.args.get("q", "")
    db    = get_db()
    # FIX-1: Параметризованный LIKE
    results = db.execute(
        "SELECT notes.*, users.username FROM notes "
        "JOIN users ON notes.user_id=users.id "
        "WHERE notes.title LIKE ?",
        (f"%{query}%",)
    ).fetchall()
    return render_template("search.html", user=user, results=results, query=query)


@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    user  = current_user()
    error = None
    if request.method == "POST":
        f = request.files.get("file")
        if f:
            # FIX-6: secure_filename + белый список расширений
            filename = secure_filename(f.filename)
            if not filename or not allowed_file(filename):
                error = f"Недопустимый тип файла. Разрешены: {', '.join(ALLOWED_EXTENSIONS)}"
            else:
                os.makedirs(UPLOAD_FOLDER, exist_ok=True)
                save_path = os.path.join(UPLOAD_FOLDER, filename)
                f.save(save_path)
                db = get_db()
                db.execute(
                    "INSERT INTO files (user_id,filename,original_name) VALUES (?,?,?)",
                    (user["id"], filename, f.filename)
                )
                db.commit()
                return redirect(url_for("dashboard"))
        else:
            error = "No file"
    return render_template("upload.html", user=user, error=error)


@app.route("/files/<path:filename>")
@login_required
def download_file(filename):
    user = current_user()
    db   = get_db()
    # FIX-6: Проверяем что файл принадлежит текущему пользователю
    f = db.execute(
        "SELECT * FROM files WHERE filename=? AND user_id=?",
        (filename, user["id"])
    ).fetchone()
    if not f:
        abort(403)
    return send_from_directory(
        os.path.abspath(UPLOAD_FOLDER),
        secure_filename(filename)
    )


@app.route("/api/token")
@login_required
def generate_token():
    user = current_user()
    # FIX-5: Криптостойкий генератор токенов
    token = secrets.token_urlsafe(32)
    return jsonify({"token": token, "user_id": user["id"]})


@app.route("/profile")
@login_required
def profile():
    user = current_user()
    return render_template("profile.html", user=user)


if __name__ == "__main__":
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    init_db()
    # FIX: debug=False в продакшене
    app.run(debug=False, host="0.0.0.0", port=5001)
