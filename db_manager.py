import sqlite3
import hashlib
import threading

DB_PATH = "collaborative.db"
_lock = threading.Lock()


def init_db():
    with sqlite3.connect(DB_PATH) as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                created_at    TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS document (
                id         INTEGER PRIMARY KEY,
                content    TEXT DEFAULT '',
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS edit_history (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                username   TEXT NOT NULL,
                char_count INTEGER DEFAULT 0,
                edited_at  TEXT DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS versions (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                version_number INTEGER NOT NULL,
                username       TEXT NOT NULL,
                content        TEXT NOT NULL,
                saved_at       TEXT DEFAULT (datetime('now', 'localtime'))
            );
        """)
        conn.execute("INSERT OR IGNORE INTO document (id, content) VALUES (1, '')")
        conn.commit()


def _hash(password: str) -> str:
    return hashlib.sha256(password.encode('utf-8')).hexdigest()


def register_user(username: str, password: str):
    """Returns (success: bool, message: str)"""
    with _lock:
        try:
            with sqlite3.connect(DB_PATH) as conn:
                conn.execute(
                    "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                    (username, _hash(password))
                )
                conn.commit()
            return True, "Đăng ký thành công!"
        except sqlite3.IntegrityError:
            return False, "Tên đăng nhập đã tồn tại!"


def login_user(username: str, password: str):
    """Returns (success: bool, message: str)"""
    with _lock:
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute(
                "SELECT password_hash FROM users WHERE username = ?", (username,)
            ).fetchone()
    if not row:
        return False, "Tài khoản không tồn tại!"
    if row[0] != _hash(password):
        return False, "Mật khẩu không đúng!"
    return True, "Đăng nhập thành công!"


def load_document() -> str:
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute("SELECT content FROM document WHERE id = 1").fetchone()
    return row[0] if row else ""


def save_document(content: str):
    with _lock:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "UPDATE document SET content = ?, updated_at = datetime('now', 'localtime') WHERE id = 1",
                (content,)
            )
            conn.commit()


def add_edit_history(username: str, char_count: int):
    with _lock:
        with sqlite3.connect(DB_PATH) as conn:
            conn.execute(
                "INSERT INTO edit_history (username, char_count) VALUES (?, ?)",
                (username, char_count)
            )
            conn.commit()


def get_edit_history(limit: int = 100):
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, username, char_count, edited_at "
            "FROM edit_history ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
    return [{"id": r[0], "username": r[1], "char_count": r[2], "edited_at": r[3]}
            for r in rows]


def create_version(username: str, content: str) -> int:
    """Creates a new version and returns version_number."""
    with _lock:
        with sqlite3.connect(DB_PATH) as conn:
            row = conn.execute("SELECT MAX(version_number) FROM versions").fetchone()
            next_ver = (row[0] or 0) + 1
            conn.execute(
                "INSERT INTO versions (version_number, username, content) VALUES (?, ?, ?)",
                (next_ver, username, content)
            )
            conn.commit()
    return next_ver


def get_versions():
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            "SELECT id, version_number, username, saved_at "
            "FROM versions ORDER BY version_number DESC"
        ).fetchall()
    return [{"id": r[0], "version_number": r[1], "username": r[2], "saved_at": r[3]}
            for r in rows]


def get_version_content(version_id: int):
    with sqlite3.connect(DB_PATH) as conn:
        row = conn.execute(
            "SELECT version_number, username, content, saved_at FROM versions WHERE id = ?",
            (version_id,)
        ).fetchone()
    if row:
        return {"version_number": row[0], "username": row[1],
                "content": row[2], "saved_at": row[3]}
    return None
