import os
import datetime
import sqlite3
import flask
import werkzeug.security

from init_db import init_db
from pdf_parser import parse_pdf_tasks
from ai_parser import ai_parse_pdf_tasks

app = flask.Flask(__name__)

# CONFIG:
app.secret_key = "@Ch3ck4PPK0wY_KlUc2_T4jNy"
# Ścieżka do bazy danych
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "database.db")
# Czas trwania sesji
app.permanent_session_lifetime = datetime.timedelta(minutes=30)
# Domyślny port
PORT = 5050
# Maksymalna liczba przykładów, na jakie student może zapisać się na jednych zajęciach
MAX_TASKS_PER_CLASS = 2
DEBUG = False    
AI = True


def get_db():
    """Łączy z bazą danych o adresie wskazanym w zmiennej DATABASE"""
    db = sqlite3.connect(DATABASE, timeout=20)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def is_registration_open(start_time):
    """Zwraca True, jeżeli data rozpoczęcia zajęć jeszcze nie minęła"""
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M") < start_time


def group_tasks_by_number(task_rows):
    """Grupuje listę przykładów z bazy w słownik: { '2.1': { description, examples } }."""
    grouped = {}
    for row in task_rows:
        number = row["task_number"]
        if number not in grouped:
            grouped[number] = {
                "description": row["task_description"],
                "examples": []
            }
        grouped[number]["examples"].append(row)
    return grouped

@app.before_request
def check_session():
    flask.session.permanent = True
    if "user_id" in flask.session:
        db = get_db()
        user = db.execute(
            "SELECT id FROM users WHERE id = ?", (flask.session["user_id"],)
        ).fetchone()
        db.close()
        if not user:
            flask.session.clear()

@app.route("/")
def index():
    if "user_id" not in flask.session:
        return flask.redirect(flask.url_for("login"))

    if flask.session["role"] == "admin":
        return flask.redirect(flask.url_for("admin"))

    db = get_db()
    classes = db.execute("SELECT * FROM classes ORDER BY start_time ASC").fetchall()
    db.close()

    selected_id = flask.request.args.get("class_id", type=int)
    selected_class = None

    if classes:
        # Domyślnie wybieramy najbliższe otwarte zajęcia; jeśli wszystkie minęły, wybieramy ostatnie
        for cls in classes:
            if is_registration_open(cls["start_time"]):
                selected_class = cls
                break
        if selected_class is None:
            selected_class = classes[-1]

        # Jeśli student kliknął konkretne zajęcia w menu, nadpisujemy wybór
        if selected_id:
            for cls in classes:
                if cls["id"] == selected_id:
                    selected_class = cls
                    break

    grouped_tasks = {}
    registration_open = False
    my_count = 0

    if selected_class:
        registration_open = is_registration_open(selected_class["start_time"])

        db = get_db()
        task_rows = db.execute("""
            SELECT tasks.*, users.full_name AS student_name
            FROM tasks
            LEFT JOIN users ON tasks.student_id = users.id
            WHERE tasks.class_id = ?
            ORDER BY tasks.id ASC
        """, (selected_class["id"],)).fetchall()
        db.close()

        grouped_tasks = group_tasks_by_number(task_rows)

        for row in task_rows:
            if row["student_id"] == flask.session["user_id"]:
                my_count += 1
    

    classes_status = {cls["id"]: is_registration_open(cls["start_time"]) for cls in classes}

    return flask.render_template(
        "dashboard.html",
        classes=classes,
        classes_status=classes_status,
        selected_class=selected_class,
        grouped_tasks=grouped_tasks,
        registration_open=registration_open,
        my_count=my_count,
        max_tasks=MAX_TASKS_PER_CLASS
    )


@app.route("/toggle_task", methods=["POST"])
def toggle_task():
    if "user_id" not in flask.session or flask.session["role"] != "student":
        return flask.redirect(flask.url_for("login"))

    task_id = flask.request.form.get("task_id", type=int)
    user_id = flask.session["user_id"]

    db = get_db()
    task = db.execute("""
        SELECT tasks.*, classes.start_time
        FROM tasks
        JOIN classes ON tasks.class_id = classes.id
        WHERE tasks.id = ?
    """, (task_id,)).fetchone()

    if not task:
        db.close()
        flask.flash("Nie znaleziono takiego przykładu.")
        return flask.redirect(flask.url_for("index"))

    class_id = task["class_id"]

    if not is_registration_open(task["start_time"]):
        db.close()
        flask.flash("Zapisy na te zajęcia są już zamknięte!")
        return flask.redirect(flask.url_for("index", class_id=class_id))

    if task["student_id"] == user_id:
        db.execute("UPDATE tasks SET student_id = NULL WHERE id = ? AND student_id = ?", (task_id, user_id))
        db.commit()

    elif task["student_id"] is None:
        current_count = db.execute(
            "SELECT COUNT(*) FROM tasks WHERE class_id = ? AND student_id = ?",
            (class_id, user_id)
        ).fetchone()[0]

        if current_count >= MAX_TASKS_PER_CLASS:
            flask.flash(f"Limit osiągnięty ({MAX_TASKS_PER_CLASS}/{MAX_TASKS_PER_CLASS}).")
        else:
            cursor = db.execute(
                "UPDATE tasks SET student_id = ? WHERE id = ? AND student_id IS NULL",
                (user_id, task_id)
            )
            db.commit()
            if cursor.rowcount == 0:
                flask.flash("Ktoś właśnie zajął ten przykład!")
    
    else:
        flask.flash("Ten przykład jest już zajęty przez innego studenta.")

    db.close()
    return flask.redirect(flask.url_for("index", class_id=class_id))


@app.route("/admin", methods=["GET", "POST"])
def admin():
    if "user_id" not in flask.session or flask.session["role"] != "admin":
        return flask.redirect(flask.url_for("login"))

    if flask.request.method == "POST":
        name = flask.request.form["class-name"].strip()
        start_time = flask.request.form["start-time"].replace("T", " ")
        end_time = flask.request.form["end-time"].replace("T", " ")
        pdf_file = flask.request.files.get("pdf-file")

        if end_time <= start_time:
            flask.flash("Godzina zakończenia musi być późniejsza niż godzina rozpoczęcia!")
            return flask.redirect(flask.url_for("admin"))

        if not pdf_file or not pdf_file.filename.lower().endswith(".pdf"):
            flask.flash("Wybierz poprawny plik PDF z zadaniami.")
            return flask.redirect(flask.url_for("admin"))

        try:
            if AI:
                parsed_tasks = ai_parse_pdf_tasks(pdf_file)
            else:
                parsed_tasks = parse_pdf_tasks(pdf_file)
        except Exception as e:
            code = getattr(e, "code", "brak")
            message = getattr(e, "message", None) or str(e)
            print(f"\n[BŁĄD PARSERA PDF] {code} | {message}\n", flush=True)
            flask.flash(f"Nie udało się odczytać pliku PDF.")
            return flask.redirect(flask.url_for("admin"))

        if not parsed_tasks:
            flask.flash("Nie udało się znaleźć zadań w pliku PDF. Upewnij się, że zadania mają numerację np. '2.1', zawierają podpunkty a), b), c) i że plik nie jest skanem.")
            return flask.redirect(flask.url_for("admin"))

        db = get_db()

        cursor = db.execute(
            "INSERT INTO classes (name, start_time, end_time) VALUES (?, ?, ?)",
            (name, start_time, end_time)
        )
        new_class_id = cursor.lastrowid

        for item in parsed_tasks:
            db.execute(
                """INSERT INTO tasks (class_id, task_number, task_description, example_label, example_content)
                   VALUES (?, ?, ?, ?, ?)""",
                (new_class_id, item["task_number"], item["task_description"], item["example_label"], item["example_content"])
            )

        db.commit()
        db.close()
        flask.flash(f"Utworzono zajęcia '{name}' i dodano {len(parsed_tasks)} przykładów!")
        return flask.redirect(flask.url_for("admin", class_id=new_class_id))

    db = get_db()

    classes = db.execute("SELECT * FROM classes ORDER BY start_time DESC").fetchall()
    selected_id = flask.request.args.get("class_id", type=int)
    selected_class = None

    if classes:
        selected_class = classes[0]
        if selected_id:
            for cls in classes:
                if cls["id"] == selected_id:
                    selected_class = cls
                    break

    grouped_tasks = {}
    registration_open = False

    if selected_class:
        task_rows = db.execute("""
            SELECT tasks.*, users.full_name AS student_name, users.username AS student_index
            FROM tasks
            LEFT JOIN users ON tasks.student_id = users.id
            WHERE tasks.class_id = ?
            ORDER BY tasks.id ASC
        """, (selected_class["id"],)).fetchall()
        grouped_tasks = group_tasks_by_number(task_rows)

        registration_open = is_registration_open(selected_class["start_time"])

    db.close()

    return flask.render_template(
        "admin.html",
        classes=classes,
        selected_class=selected_class,
        grouped_tasks=grouped_tasks,
        registration_open=registration_open,
        ai_mode=AI
    )


@app.route("/admin/toggle_ai", methods=["POST"])
def toggle_ai():
    if "user_id" not in flask.session or flask.session["role"] != "admin":
        return flask.redirect(flask.url_for("login"))

    global AI
    AI = not AI
    mode_name = "AI" if AI else "Offline"
    flask.flash(f"Zmieniono tryb parsera PDF na: {mode_name}.")
    return flask.redirect(flask.url_for("admin"))


@app.route("/admin/delete/<int:class_id>", methods=["POST"])
def delete_class(class_id):
    if "user_id" not in flask.session or flask.session["role"] != "admin":
        return flask.redirect(flask.url_for("login"))

    db = get_db()
    db.execute("DELETE FROM classes WHERE id = ?", (class_id,))
    db.commit()
    db.close()
    flask.flash("Usunięto zajęcia wraz z listą zadań.")
    return flask.redirect(flask.url_for("admin"))


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in flask.session:
        return flask.redirect(flask.url_for("index"))

    if flask.request.method == "POST":
        username = flask.request.form["login-username"].strip()
        password = flask.request.form["login-password"]

        db = get_db()
        user_db = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        db.close()

        if user_db and werkzeug.security.check_password_hash(user_db["password_hash"], password):
            flask.session["user_id"] = user_db["id"]
            flask.session["username"] = user_db["username"]
            flask.session["full_name"] = user_db["full_name"]
            flask.session["role"] = user_db["role"]
            return flask.redirect(flask.url_for("index"))
        else:
            flask.flash("Nieprawidłowy login lub hasło")
            return flask.redirect(flask.url_for("login"))

    return flask.render_template("login.html")


@app.route("/register", methods=["POST"])
def register():
    index = flask.request.form["register-index"].strip()
    full_name = flask.request.form["register-fullname"].strip()
    password = flask.request.form["register-password"]
    repeat_password = flask.request.form["register-repeat-password"]

    if password != repeat_password:
        flask.flash("Podane hasła nie są takie same!")
        return flask.redirect(flask.url_for("login"))

    password_hash = werkzeug.security.generate_password_hash(password)
    db = get_db()
    try:
        db.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, 'student')",
            (index, password_hash, full_name)
        )
        db.commit()
        flask.flash("Zarejestrowano w systemie! Możesz się zalogować.")
    except sqlite3.IntegrityError:
        flask.flash("Student z tym numerem indeksu jest już zarejestrowany.")
    finally:
        db.close()

    return flask.redirect(flask.url_for("login"))


@app.route("/logout")
def logout():
    flask.session.clear()
    return flask.redirect(flask.url_for("login"))


init_db(DATABASE)
if __name__ == "__main__":
    app.run(port=PORT, debug=DEBUG)