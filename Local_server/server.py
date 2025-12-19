
from flask import Flask, request, jsonify, render_template
from flask_cors import CORS
import json
import socket

import serial
import serial.tools.list_ports
import time

Cloud_IP = "127.0.0.1"
Cloud_Port = 20222

app = Flask(__name__)
CORS(app)

ser = None
CURRENT_USER_ID = None  # 1 локалка = 1 юзер


def cloud_call(payload: dict, timeout_s: float = 8.0) -> dict: #виклик Cloud сервера по TCP
    msg = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    try:#  TCP з’єднання з Cloud
        with socket.create_connection((Cloud_IP, Cloud_Port), timeout=timeout_s) as s:
            s.sendall(msg) #  один рядок JSON
            f = s.makefile("r", encoding="utf-8", newline="\n") #  відповідь  одним рядком
            line = f.readline()
            if not line: # якщо нічого не прийшло — помилка
                return {"status": "error", "message": "empty response from cloud"}
            return json.loads(line) # парсинг відповіді у dict
    except Exception as e:
        return {"status": "error", "message": f"cloud unavailable: {e}"}


def require_user_id(): #перевірка авторизації
    if CURRENT_USER_ID is None:
        return None, (jsonify({"status": "error", "message": "Not authenticated"}), 401)
    return int(CURRENT_USER_ID), None


# ------------------ AUTOCONNECT (PING/PONG) ------------------

def try_handshake(port: str, baud: int = 9600, timeout_s: float = 3.0):
    try:
        s = serial.Serial(port, baud, timeout=0.2) # відкрити COM-порт
        time.sleep(0.2)

        try:
            s.reset_input_buffer()  # очистка вхідного буферу
        except Exception:
            pass

        deadline = time.time() + timeout_s  # обмеження часу пошуку
        while time.time() < deadline:
            s.write(b"PING_SYN\n") #  ping-команда девайсу
            s.flush()

            line = s.readline().decode(errors="ignore").strip()  #одна строка відповіді
            if line and "PONG_ACK" in line: # якщо  "PONG_ACK" — це наш девайс
                return s

        s.close()
        return None
    except Exception:
        try:
            s.close()
        except Exception:
            pass
        return None


def autoconnect(baud: int = 9600, per_port_timeout: float = 3.0):
    ports = [p.device for p in serial.tools.list_ports.comports()]  # список всіх портів в системі
    for p in ports: # перебір кожного порту
        s = try_handshake(p, baud=baud, timeout_s=per_port_timeout)
        if s is not None:
            return p, s
    return None, None


# ---------------- ROUTES ----------------

@app.route("/")
def index():
    return render_template("index.html")


@app.route("/connect", methods=["POST"])
def connect():
    global ser   #  JSON з запиту (або порожній dict)
    data = request.get_json(force=True, silent=True) or {}
    baud = int(data.get("baud", 9600))
    per_port_timeout = float(data.get("timeout", 3.0))

    if ser is not None and getattr(ser, "is_open", False): # якщо вже підключено — нічого
        return jsonify({"status": "ok", "message": "Already connected"})

    port, s = autoconnect(baud=baud, per_port_timeout=per_port_timeout) # спроба знайти девайс
    if s is None:
        return jsonify({"status": "error", "message": "Device not found (no PONG_ACK)"}), 404

    ser = s # якщо знадено зберігаємо serial у глобальну змінн
    return jsonify({"status": "ok", "message": f"Connected to {port} @ {baud}", "port": port})


# ---------- AUTH ----------

@app.route("/auth/register", methods=["POST", "OPTIONS"])
def auth_register():
    if request.method == "OPTIONS":
        return ("", 204)

    global CURRENT_USER_ID

    # дані користувача
    data = request.get_json(force=True, silent=True) or {}
    resp = cloud_call({"cmd": "register", **data}) #  команда register в Cloud

    if resp.get("status") != "ok": # якщо Cloud повернув помилку
        return jsonify(resp), 502

    if "UserID" in resp: # якщо сервер повернув UserID — запам’ятати його як “поточний юзер”
        try:
            CURRENT_USER_ID = int(resp["UserID"])
        except Exception:
            CURRENT_USER_ID = None

    return jsonify(resp)


@app.route("/auth/login", methods=["POST", "OPTIONS"])
def auth_login():
    if request.method == "OPTIONS":
        return ("", 204)

    global CURRENT_USER_ID
    data = request.get_json(force=True, silent=True) or {}
    resp = cloud_call({"cmd": "auth", **data})  # Cloud auth повертає UserID і Embadding

    if resp.get("status") != "ok":
        return jsonify(resp), 502

    if "UserID" in resp:
        try:
            CURRENT_USER_ID = int(resp["UserID"])
        except Exception:
            CURRENT_USER_ID = None

    return jsonify(resp)


# ---------- MEASURE  ----------

@app.route("/measure", methods=["POST"])
def measure():
    global ser

    if ser is None or not getattr(ser, "is_open", False): # перевірка, що девайс підключено
        return jsonify({"status": "error", "message": "Not connected"}), 400

    user_id, err = require_user_id()
    if err:
        return err

    try:
        # команда на девайс, щоб він зробив вимір
        ser.write(b"MEASURE\n")
        ser.flush()

        # JSON-строка від девайсу
        json_line = None
        for _ in range(80):
            line = ser.readline().decode(errors="ignore").strip()
            if line.startswith("{"):
                json_line = line
                break

        if json_line is None:
            return jsonify({"status": "error", "message": "No JSON received"}), 500

        # розпарсити JSON в dict
        try:
            impedance_payload = json.loads(json_line)
        except Exception:
            return jsonify({"status": "error", "message": "Bad JSON from device"}), 500

        # отримати  prediction і fuzzy advice з хмари
        pred_resp = cloud_call({"cmd": "predict", "userID": user_id, "payload": impedance_payload})
        print("PRED_RESP_FROM_CLOUD =", pred_resp)
        if pred_resp.get("status") != "ok":
            return jsonify(pred_resp), 502
        prediction = pred_resp.get("prediction")
        advice = pred_resp.get("advice")

        #запис в історії
        entry_json = {
            "timestamp": time.time(),
            "impedance": json_line,     # как раньше строкой
            "prediction": prediction,
            "feedback": None,
            "user_rating": None
        }
        #  Cloud команда history_add
        add_resp = cloud_call({"cmd": "history_add", "userID": user_id, "json": entry_json})
        if add_resp.get("status") != "ok":
            return jsonify(add_resp), 502
        #  відповідь для UI: entryID + дані виміру + advice
        entry = {"id": int(add_resp["entryID"]), **entry_json, "advice": advice}
        return jsonify({"status": "ok", "entry": entry})

    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# ---------- FEEDBACK / HISTORY ----------

@app.route("/feedback", methods=["POST"])
def feedback():
    user_id, err = require_user_id() # перевірка логіну
    if err:
        return err

    data = request.get_json(force=True, silent=True) or {}

    entry_id = int(data.get("id", 0))  # id запису в історії
    agree = data.get("agree", None)# чи згоден користувач з прогнозом
    user_rating = data.get("user_rating", None) # якщо disagree, користувач вводить "правильний рейтинг"

    if agree is None:
        return jsonify({"status": "error", "message": "agree is required (true/false)"}), 400

    feedback_value = "agree" if bool(agree) else "disagree"

    if feedback_value == "disagree":  # якщо користувач НЕ згоден — він має дати свою оцінку
        if user_rating is None:
            return jsonify({"status": "error", "message": "user_rating is required when agree=false"}), 400
        try:
            user_rating = float(user_rating)
        except Exception:
            return jsonify({"status": "error", "message": "user_rating must be a number"}), 400
    else:
        user_rating = None

    r = cloud_call({ #Cloud команда history_feedback
        "cmd": "history_feedback",
        "userID": user_id,
        "id": entry_id,
        "feedback": feedback_value,
        "user_rating": user_rating,
        "feedback_ts": time.time(),
    })
    if r.get("status") != "ok":
        return jsonify(r), 502

    return jsonify({"status": "ok"})


@app.route("/history")
def get_history(): # перевірка логіну
    user_id, err = require_user_id()
    if err:
        return err

    r = cloud_call({"cmd": "history_list", "userID": user_id, "limit": 200}) # запит до  Cloud на останні 200 записів історії
    if r.get("status") != "ok":
        return jsonify(r), 502

    return jsonify(r.get("items", []))


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)
