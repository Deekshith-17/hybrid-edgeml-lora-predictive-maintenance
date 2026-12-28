import requests
from backend.database import get_conn

def dispatch_mobile_alerts(asset: str, fault: str, snapshot: str):
    conn = get_conn()
    rows = conn.execute("SELECT key, value FROM config").fetchall()
    conn.close()
    cfg = {r["key"]: r["value"] for r in rows}

    topic = cfg.get("ntfy_topic", "").strip()
    phones = cfg.get("admin_phones", "").strip()
    sms_key = cfg.get("fast2sms_key", "").strip()

    alert_text = f"[EMERGENCY - {asset}] {fault}: {snapshot}. Immediate inspection required!"

    if topic:
        try:
            requests.post(
                f"https://ntfy.sh/{topic}",
                data=alert_text.encode("utf-8"),
                headers={
                    "Title": f"CRITICAL MOTOR ALERT: {asset}",
                    "Priority": "urgent",
                    "Tags": "rotating_light,warning"
                },
                timeout=4
            )
        except Exception:
            pass

    if phones and sms_key:
        clean_nums = [p.replace("+91", "").replace(" ", "").strip() for p in phones.split(",") if p.strip()]
        if clean_nums:
            try:
                requests.post(
                    "https://www.fast2sms.com/dev/bulkV2",
                    headers={"authorization": sms_key, "Content-Type": "application/json"},
                    json={
                        "route": "q",
                        "message": alert_text,
                        "language": "english",
                        "flash": 0,
                        "numbers": ",".join(clean_nums)
                    },
                    timeout=5
                )
            except Exception:
                pass
