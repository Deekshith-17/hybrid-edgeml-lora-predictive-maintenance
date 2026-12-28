import time
import secrets
from fastapi import Header, HTTPException, Depends
from backend.database import get_conn

def create_session(user_id: int) -> str:
    token = secrets.token_hex(24)
    conn = get_conn()
    conn.execute("INSERT INTO sessions (token, user_id, created_at) VALUES (?, ?, ?)", (token, user_id, time.time()))
    conn.commit()
    conn.close()
    return token

def require_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing authentication token")
    token = authorization.split(" ", 1)[1].strip()
    conn = get_conn()
    row = conn.execute('''
        SELECT u.id, u.username, u.full_name, u.role, u.phone
        FROM sessions s JOIN users u ON s.user_id = u.id
        WHERE s.token = ?
    ''', (token,)).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return dict(row)

def require_admin(user=Depends(require_user)):
    if user["role"] != "ADMIN":
        raise HTTPException(status_code=403, detail="Administrator privileges required")
    return user
