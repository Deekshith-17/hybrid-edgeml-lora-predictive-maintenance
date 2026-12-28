import time
import threading
import uvicorn
from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from pathlib import Path

from backend.database import init_db, get_conn, hash_pw
from backend.security import require_user, require_admin, create_session
from backend.ml_engine import evaluate_motor, REMEDIES
from backend.notifications import dispatch_mobile_alerts

app = FastAPI(title="Hybrid Edge-ML Industrial Fleet Telemetry")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")

STATE = {
    "hardware_connected": False,
    "last_packet_time": 0.0,
    "connection_event_id": 0,
    "lora_status": "STANDBY (Waiting for Hardware)",
    "motors": {
        "MTR-01": {
            "id": "MTR-01", "name": "MTR-01 (Primary Unit)",
            "connected": False, "health": None, "status": "OFFLINE",
            "fault": "NO_HARDWARE", "vib": None, "fft": None,
            "cur": None, "volt": None, "temp": None, "rpm": None, "rul": None,
            "history": []
        },
        "MTR-02": {
            "id": "MTR-02", "name": "MTR-02 (Secondary Unit)",
            "connected": False, "health": None, "status": "OFFLINE",
            "fault": "NO_HARDWARE", "vib": None, "fft": None,
            "cur": None, "volt": None, "temp": None, "rpm": None, "rul": None,
            "history": []
        }
    }
}
LAST_ALERT_TIME = {"MTR-01": 0, "MTR-02": 0}

def reset_to_offline():
    STATE["hardware_connected"] = False
    STATE["lora_status"] = "STANDBY (Waiting for Hardware)"
    for m_id in ("MTR-01", "MTR-02"):
        STATE["motors"][m_id].update({
            "connected": False, "health": None, "status": "OFFLINE",
            "fault": "NO_HARDWARE", "vib": None, "fft": None,
            "cur": None, "volt": None, "temp": None, "rpm": None, "rul": None,
            "history": []
        })

def watchdog_loop():
    while True:
        time.sleep(1.0)
        if STATE["hardware_connected"] and (time.time() - STATE["last_packet_time"] > 6.0):
            reset_to_offline()

class LoginReq(BaseModel):
    username: str
    password: str

class RegisterReq(BaseModel):
    full_name: str
    username: str
    password: str
    role: str = "ENGINEER"
    phone: str = ""

class ConfigReq(BaseModel):
    admin_phones: str
    ntfy_topic: str
    fast2sms_key: str

class HardwareTelemetryReq(BaseModel):
    v1: float
    v2: float
    dv: float = 0.0
    c1: float
    c2: float
    volt1: float = 12.0
    volt2: float = 12.0
    t1: float
    t2: float
    rpm1: int
    rpm2: int = 1450

class LoraAlertReq(BaseModel):
    asset: str
    flt: str
    dv: float = 0.0
    t: float = 0.0
    rssi: int = -65

@app.on_event("startup")
def on_startup():
    init_db()
    threading.Thread(target=watchdog_loop, daemon=True).start()

@app.get("/")
def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")

@app.get("/healthz")
def healthz():
    return {"status": "ok"}

@app.post("/api/login")
def login(req: LoginReq):
    conn = get_conn()
    row = conn.execute(
        "SELECT id, username, full_name, role FROM users WHERE username=? AND password_hash=?",
        (req.username.strip().lower(), hash_pw(req.password))
    ).fetchone()
    conn.close()
    if not row:
        raise HTTPException(status_code=401, detail="Invalid username or password")
    token = create_session(row["id"])
    return {"token": token, "user": dict(row)}

@app.get("/api/state")
def get_state(user=Depends(require_user)):
    return {
        "hardware_connected": STATE["hardware_connected"],
        "connection_event_id": STATE["connection_event_id"],
        "lora_status": STATE["lora_status"],
        "motors": STATE["motors"],
        "remedies": REMEDIES
    }

@app.post("/api/telemetry")
def ingest_hardware_telemetry(pkt: HardwareTelemetryReq):
    was_offline = not STATE["hardware_connected"]
    STATE["hardware_connected"] = True
    STATE["last_packet_time"] = time.time()
    STATE["lora_status"] = "ONLINE (868 MHz | Hardware Active)"

    if was_offline:
        STATE["connection_event_id"] += 1

    readings = {
        "MTR-01": {"vib": pkt.v1, "cur": pkt.c1, "volt": pkt.volt1, "temp": pkt.t1, "rpm": pkt.rpm1},
        "MTR-02": {"vib": pkt.v2, "cur": pkt.c2, "volt": pkt.volt2, "temp": pkt.t2, "rpm": pkt.rpm2}
    }

    for m_id, r in readings.items():
        m = STATE["motors"][m_id]
        if r["volt"] < 9.5 or r["volt"] > 14.5:
            health, status, fault, rul = 22, "CRITICAL", "VOLTAGE_FAULT", 15
        else:
            health, status, fault, rul = evaluate_motor(r["vib"], r["cur"], r["temp"], r["rpm"])

        fft_peak = round((r["rpm"] / 60.0) * (2.0 if fault == "ROTOR_UNBALANCE" else 1.0), 1)
        m.update({
            "connected": True, "health": health, "status": status, "fault": fault,
            "vib": round(r["vib"], 2), "fft": fft_peak, "cur": round(r["cur"], 2),
            "volt": round(r["volt"], 1), "temp": round(r["temp"], 1),
            "rpm": int(r["rpm"]), "rul": rul
        })
        m["history"].append(round(r["vib"], 2))
        if len(m["history"]) > 40:
            m["history"].pop(0)

        if status == "CRITICAL" and (time.time() - LAST_ALERT_TIME[m_id] > 12):
            LAST_ALERT_TIME[m_id] = time.time()
            msg = f"Vib={r['vib']:.2f}g, Volt={r['volt']:.1f}V, Cur={r['cur']:.2f}A, Temp={r['temp']:.1f}C"
            conn = get_conn()
            conn.execute(
                "INSERT INTO alerts (timestamp, asset, fault, source, snapshot) VALUES (?, ?, ?, ?, ?)",
                (time.strftime("%Y-%m-%d %H:%M:%S"), m_id, fault, "Hardware Sensor + Edge-ML", msg)
            )
            conn.commit()
            conn.close()
            dispatch_mobile_alerts(m_id, fault, msg)

    return {"ok": True}

@app.post("/api/lora_alert")
def ingest_lora_alert(pkt: LoraAlertReq):
    STATE["lora_status"] = f"ALERT RECEIVED (RSSI {pkt.rssi} dBm)"
    msg = f"Off-Grid LoRa Packet | dVib={pkt.dv}g, Temp={pkt.t}C, RSSI={pkt.rssi}dBm"
    conn = get_conn()
    conn.execute(
        "INSERT INTO alerts (timestamp, asset, fault, source, snapshot) VALUES (?, ?, ?, ?, ?)",
        (time.strftime("%Y-%m-%d %H:%M:%S"), pkt.asset, pkt.flt, "Out-of-Band LoRa (No-Internet)", msg)
    )
    conn.commit()
    conn.close()
    dispatch_mobile_alerts(pkt.asset, pkt.flt, msg)
    return {"ok": True}

@app.get("/api/alerts")
def get_alerts(user=Depends(require_user)):
    conn = get_conn()
    rows = conn.execute("SELECT * FROM alerts ORDER BY id DESC LIMIT 25").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.get("/api/admin/users")
def list_users(admin=Depends(require_admin)):
    conn = get_conn()
    rows = conn.execute("SELECT id, full_name, username, role, phone FROM users").fetchall()
    conn.close()
    return [dict(r) for r in rows]

@app.post("/api/admin/register")
def register_user(req: RegisterReq, admin=Depends(require_admin)):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO users (full_name, username, password_hash, role, phone) VALUES (?, ?, ?, ?, ?)",
            (req.full_name, req.username.strip().lower(), hash_pw(req.password), req.role.upper(), req.phone)
        )
        conn.commit()
    except Exception:
        conn.close()
        raise HTTPException(status_code=400, detail="Username already exists")
    conn.close()
    return {"ok": True}

@app.get("/api/admin/config")
def get_config(admin=Depends(require_admin)):
    conn = get_conn()
    rows = conn.execute("SELECT key, value FROM config").fetchall()
    conn.close()
    return {r["key"]: r["value"] for r in rows}

@app.post("/api/admin/config")
def save_config(req: ConfigReq, admin=Depends(require_admin)):
    conn = get_conn()
    for k, v in [("admin_phones", req.admin_phones), ("ntfy_topic", req.ntfy_topic), ("fast2sms_key", req.fast2sms_key)]:
        conn.execute("INSERT OR REPLACE INTO config (key, value) VALUES (?, ?)", (k, v))
    conn.commit()
    conn.close()
    return {"ok": True}

@app.post("/api/admin/test_alert")
def test_mobile_alert(admin=Depends(require_admin)):
    dispatch_mobile_alerts("MTR-02", "TEST_EMERGENCY_ALERT", "Live test alert from Administrator Portal")
    return {"ok": True}

if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000)
