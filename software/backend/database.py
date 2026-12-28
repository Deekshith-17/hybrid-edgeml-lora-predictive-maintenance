import sqlite3
import hashlib
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "fleet_telemetry.db"

def hash_pw(pw: str) -> str:
    return hashlib.sha256(pw.encode("utf-8")).hexdigest()

def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_conn()
    cur = conn.cursor()
    cur.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'ENGINEER',
        phone TEXT DEFAULT ''
    )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS sessions (
        token TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL,
        created_at REAL NOT NULL
    )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS alerts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        timestamp TEXT NOT NULL,
        asset TEXT NOT NULL,
        fault TEXT NOT NULL,
        source TEXT NOT NULL,
        snapshot TEXT NOT NULL
    )''')
    cur.execute('''CREATE TABLE IF NOT EXISTS config (
        key TEXT PRIMARY KEY,
        value TEXT NOT NULL
    )''')

    default_users = [
        ("Deekshith Kumar", "deekshith", hash_pw("admin123"), "ADMIN", ""),
        ("Swapnil Shivaji Vanarase", "swapnil", hash_pw("team123"), "ENGINEER", ""),
        ("Manjunath", "manjunath", hash_pw("team123"), "ENGINEER", ""),
        ("Rohit S", "rohit", hash_pw("team123"), "ENGINEER", ""),
        ("Akshat Mehta", "akshat", hash_pw("team123"), "ENGINEER", ""),
        ("Faculty / Judge", "judge", hash_pw("view123"), "VIEWER", "")
    ]
    for u in default_users:
        cur.execute("INSERT OR IGNORE INTO users (full_name, username, password_hash, role, phone) VALUES (?, ?, ?, ?, ?)", u)

    default_cfg = [
        ("admin_phones", ""),
        ("ntfy_topic", "amity_motor_guard_deekshith"),
        ("fast2sms_key", "")
    ]
    for k, v in default_cfg:
        cur.execute("INSERT OR IGNORE INTO config (key, value) VALUES (?, ?)", (k, v))

    conn.commit()
    conn.close()
