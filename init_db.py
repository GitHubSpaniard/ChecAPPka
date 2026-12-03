import sqlite3
import werkzeug.security

DATABASE = "./database.db"


def init_db(database_path=DATABASE):
    """Tworzy tabele z pliku schema.sql oraz domyślne konto admina, jeśli nie istnieje."""
    db = sqlite3.connect(database_path)
    db.execute("PRAGMA foreign_keys = ON")

    with open("schema.sql", "r", encoding="utf-8") as file:
        db.executescript(file.read())

    admin_exists = db.execute(
        "SELECT id FROM users WHERE username = 'admin'"
    ).fetchone()

    if not admin_exists:
        password_hash = werkzeug.security.generate_password_hash("admin123")
        db.execute(
            "INSERT INTO users (username, password_hash, full_name, role) VALUES (?, ?, ?, ?)",
            ("admin", password_hash, "Administrator", "admin")
        )
        db.commit()

    db.close()


if __name__ == "__main__":
    init_db()
    print("Baza danych została zainicjalizowana.")