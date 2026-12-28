import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestClassifier

REMEDIES = {
    "HEALTHY": {
        "title": "Normal Operating Baseline",
        "cause": "All vibration, supply voltage, current draw, and thermal readings are inside safe industrial limits.",
        "steps": [
            "1. No corrective maintenance required.",
            "2. Continue automated Edge-ML monitoring and periodic inspection."
        ]
    },
    "ROTOR_UNBALANCE": {
        "title": "Rotor Mass Unbalance / Shaft Eccentricity",
        "cause": "Asymmetric radial vibration spike at 1x/2x rotational frequency caused by an eccentric rotor load or loose coupling.",
        "steps": [
            "1. Power down the motor drive safely via the L298N enable control.",
            "2. Inspect the rotor disc and remove any off-center mass or foreign debris.",
            "3. Verify shaft alignment and tighten set-screws before restarting."
        ]
    },
    "OVERLOAD_JAM": {
        "title": "Mechanical Overload / Rotor Friction Jam",
        "cause": "High armature current draw (>1.25 A) paired with dropping shaft RPM due to excessive mechanical drag or bearing seizure.",
        "steps": [
            "1. Immediately relieve mechanical load or friction brake pressure on the motor shaft.",
            "2. Inspect bearings and shaft couplings for obstruction or binding.",
            "3. Verify L298N heatsink temperature and current draw normalize below 0.60 A."
        ]
    },
    "OVERHEAT_CRIT": {
        "title": "Critical Stator / Casing Thermal Overheat (>55 C)",
        "cause": "Sustained I2R copper losses or obstructed airflow pushed motor casing temperature past the safe thermal threshold.",
        "steps": [
            "1. Reduce PWM duty cycle or halt the motor to allow convective cooling.",
            "2. Check cooling vents and ensure ambient airflow around the motor housing.",
            "3. Confirm K-type thermocouple contact on the motor casing before resuming."
        ]
    },
    "VOLTAGE_FAULT": {
        "title": "Supply Voltage Drop / Loose Terminal Connection",
        "cause": "Motor supply voltage drifted outside the safe 9.5V-14.5V operating window due to a loose L298N screw terminal, adapter sag, or wiring fault.",
        "steps": [
            "1. Inspect the 12V DC barrel jack and L298N (+12V / GND) screw terminals for loose wires.",
            "2. Check jumper continuity across the INA219 Vin+ and Vin- terminals.",
            "3. Verify the 12V 2A power adapter output under load before restarting the motor."
        ]
    }
}

class EdgeMLPipeline:
    def __init__(self):
        rng = np.random.default_rng(42)
        n_norm = 300
        X_norm = np.column_stack([
            rng.normal(0.35, 0.08, n_norm),
            rng.normal(0.42, 0.05, n_norm),
            rng.normal(31.0, 2.0, n_norm),
            rng.normal(1460, 35, n_norm)
        ])
        X_unb = np.column_stack([
            rng.normal(3.6, 0.6, 100),
            rng.normal(0.55, 0.08, 100),
            rng.normal(34.0, 3.0, 100),
            rng.normal(1410, 45, 100)
        ])
        X_ovl = np.column_stack([
            rng.normal(1.2, 0.3, 100),
            rng.normal(1.45, 0.15, 100),
            rng.normal(44.0, 4.0, 100),
            rng.normal(920, 90, 100)
        ])
        X_hot = np.column_stack([
            rng.normal(0.7, 0.2, 100),
            rng.normal(0.85, 0.12, 100),
            rng.normal(62.0, 5.0, 100),
            rng.normal(1340, 60, 100)
        ])

        X_all = np.vstack([X_norm, X_unb, X_ovl, X_hot])
        y_all = (["HEALTHY"] * n_norm) + (["ROTOR_UNBALANCE"] * 100) + (["OVERLOAD_JAM"] * 100) + (["OVERHEAT_CRIT"] * 100)

        self.iso = IsolationForest(contamination=0.05, random_state=42)
        self.iso.fit(X_norm)

        self.rf = RandomForestClassifier(n_estimators=80, random_state=42)
        self.rf.fit(X_all, y_all)

    def predict(self, vib: float, cur: float, temp: float, rpm: float):
        sample = np.array([[vib, cur, temp, rpm]])
        score = float(self.iso.decision_function(sample)[0])
        health = int(np.clip((score + 0.18) * 280, 8, 99))

        if vib > 2.4:
            fault = "ROTOR_UNBALANCE"
        elif cur > 1.25:
            fault = "OVERLOAD_JAM"
        elif temp > 55.0:
            fault = "OVERHEAT_CRIT"
        else:
            pred = str(self.rf.predict(sample)[0])
            fault = pred if health < 65 else "HEALTHY"

        if fault == "HEALTHY":
            status = "HEALTHY"
            health = max(health, 82)
            rul = int(950 + (health * 3))
        else:
            status = "CRITICAL"
            health = min(health, 42)
            rul = max(12, int(health * 1.1))

        return health, status, fault, rul

ML_ENGINE = EdgeMLPipeline()

def evaluate_motor(vib: float, cur: float, temp: float, rpm: float):
    return ML_ENGINE.predict(vib, cur, temp, rpm)
