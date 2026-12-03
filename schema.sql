CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin'))
);

CREATE TABLE IF NOT EXISTS classes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    start_time TEXT NOT NULL,           -- format: "YYYY-MM-DD HH:MM"
    end_time TEXT NOT NULL              -- format: "YYYY-MM-DD HH:MM"
);

CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    class_id INTEGER NOT NULL,
    task_number TEXT NOT NULL,          -- np. "2.1"
    task_description TEXT NOT NULL,     -- treść ogólna zadania
    example_label TEXT NOT NULL,        -- np. "a)", "b)"
    example_content TEXT NOT NULL,      -- treść konkretnego przykładu
    student_id INTEGER,                 -- NULL = przykład wolny, ID studenta = zajęty
    FOREIGN KEY (class_id) REFERENCES classes (id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES users (id) ON DELETE SET NULL
);