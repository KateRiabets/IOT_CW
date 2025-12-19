
import os
import json
import socket
import threading
import time
from datetime import datetime

import torch
from pymongo import MongoClient, ReturnDocument
from pymongo.errors import DuplicateKeyError

from fuzzy_advice import advice_from_prediction



# CONFIG

# адреса/порт TCP-сервера
Cloud_IP = "127.0.0.1"
Cloud_Port = 20222

MODEL_PATH = "model.pt"
DEFAULT_EMBEDDING = [0, 0, 0, 0, 0, 0, 0, 0] #embedding користувача

DB_PASSWORD = "X1ztYsKYWvLv4AJa"
MONGO_URI = (
    f"mongodb+srv://myAtlasDBUser:{DB_PASSWORD}"
    f"@myatlasclusteredu.h9s7bko.mongodb.net/?appName=myAtlasClusterEDU"
)
DB_NAME = "CarrotMeter"

COLL_USERS = "Users"
COLL_HISTORY = "History"
COLL_COUNTERS = "Counters"



# LOG

def log(*parts):
    ts = datetime.utcnow().isoformat(timespec="seconds")
    print(f"[{ts}]", *parts, flush=True)

def _safe_preview(obj, limit=1200):
    try:
        s = json.dumps(obj, ensure_ascii=False)
    except Exception:
        s = str(obj)
    if len(s) > limit:
        s = s[:limit] + "…"
    return s


# MODEL 36 -> 4
class CarrotMeterNet(torch.nn.Module):
    def __init__(self):
        super().__init__()
        # buffers  тензори, які потрібні для нормалізації входу
        self.register_buffer("mu", torch.zeros(36, dtype=torch.float32))
        self.register_buffer("std", torch.ones(36, dtype=torch.float32))

        # архітектура: 36 -> 64 -> 64 -> 4
        # ReLU після кожного прихованого шару
        self.mlp = torch.nn.Sequential(
            torch.nn.Linear(36, 64),
            torch.nn.ReLU(),
            torch.nn.Linear(64, 64),
            torch.nn.ReLU(),
            torch.nn.Linear(64, 4),
        )

    def forward(self, x):
        # Нормалізація
        x = (x - self.mu) / self.std
        return self.mlp(x)


def _load_model(): # завантаження моделі
    if not os.path.exists(MODEL_PATH):
        log("⚠ model.pt not found — predictions disabled")
        return None
    try:
        m = CarrotMeterNet()
        state = torch.load(MODEL_PATH, map_location=torch.device("cpu"))
        try:
            m.load_state_dict(state, strict=True)
        except TypeError:
            m.load_state_dict(state)
        except Exception:
           m.load_state_dict(state, strict=False)
        m.eval()
        log("✔ Model loaded:", MODEL_PATH)
        return m
    except Exception as e:
        log("⚠ Could not load model:", e)
        return None


MODEL = _load_model()

# Freeze model weights (train only embedding)
if MODEL is not None:
    for p in MODEL.parameters():
        p.requires_grad_(False)


def _to_float(x, default=0.0):
    try:
        return float(x)
    except Exception:
        return float(default)


def _build_vec(points, embedding8):  #формування вхідного вектору x розмірності 36
    vec = []
    pts = points if isinstance(points, list) else []

    for i in range(10): # 20 ознак імпедансу
        if i < len(pts) and isinstance(pts[i], dict):
            vec.append(_to_float(pts[i].get("real")))
            vec.append(_to_float(pts[i].get("imag")))
        else:
            vec.append(0.0)
            vec.append(0.0)

    emb = embedding8 if isinstance(embedding8, list) else DEFAULT_EMBEDDING
    emb = [float(_to_float(v)) for v in emb][:8]
    while len(emb) < 8:
        emb.append(0.0)

    vec.extend(emb + [0.0] * 8)  # 16 dims
    return vec  # 36 dims


def predict_from_impedance(payload_dict, embedding8=None):
    if MODEL is None:
        raise RuntimeError("model not loaded")

    if not isinstance(payload_dict, dict):
        raise ValueError("payload must be dict")

    points = payload_dict.get("points") # список точок імпедансу
    vec = _build_vec(points, embedding8 if embedding8 is not None else DEFAULT_EMBEDDING) #  36-вимірний вектор ознак
    x = torch.tensor([vec], dtype=torch.float32) #  список чисел у тензор

    with torch.no_grad():
        out = MODEL(x)[0].tolist()

    juicy, crunch, sweet, rating = out  # розпаковка 4 виходів моделі в імена показників
    return {"juicy": juicy, "crunch": crunch, "sweet": sweet, "rating": rating}



# DB

client = MongoClient(MONGO_URI)
db = client[DB_NAME]

users = db[COLL_USERS]
history = db[COLL_HISTORY]
counters = db[COLL_COUNTERS]

# Users
users.create_index("Login", unique=True)
users.create_index("UserID", unique=True)
users.create_index("username", unique=True)

# History
history.create_index([("userID", 1), ("entryID", 1)], unique=True)
history.create_index([("userID", 1), ("json.timestamp", -1)])

# Counters
counters.create_index("name", unique=True)

log("✔ Mongo connected:", DB_NAME, "/", COLL_USERS, "+", COLL_HISTORY)



# USERS (primitive, returns UserID)

def _next_user_id_int() -> int:
    doc = counters.find_one_and_update(
        {"name": "UserID"},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc.get("seq", 1))


def _get_login_password(req: dict):
    login = (req.get("Login") or req.get("username") or "").strip()
    password = (req.get("Password") or req.get("password") or "")
    return login, password


def users_register(req: dict):
    login, password = _get_login_password(req)
    if not login:
        return {"status": "error", "message": "username is required"}
    if len(str(password)) < 1:
        return {"status": "error", "message": "password is required"}

    existing = users.find_one({"$or": [{"Login": login}, {"username": login}]}, projection={"_id": 1})
    if existing:
        return {"status": "error", "message": "User already exists"}

    doc = {
        "UserID": _next_user_id_int(),   # <-- 1,2,3...
        "Login": login,
        "Password": str(password),
        "Embadding": DEFAULT_EMBEDDING,
        "LastTrainEntryID": 0,
        "username": login,
        "password": str(password),
    }

    try:
        users.insert_one(doc)
    except DuplicateKeyError as e:
        log("❌ DuplicateKeyError on insert:", getattr(e, "details", None) or str(e))
        return {"status": "error", "message": "User already exists"}
    except Exception as e:
        log("❌ Insert error:", repr(e))
        return {"status": "error", "message": f"DB insert error: {type(e).__name__}"}

    return {"status": "ok", "username": login, "UserID": int(doc["UserID"])}


def users_auth(req: dict):
    login, password = _get_login_password(req)

    u = users.find_one({"$or": [{"Login": login}, {"username": login}]})
    if not u or str(u.get("Password") or u.get("password")) != str(password):
        return {"status": "error", "message": "Invalid username or password"}

    return {
        "status": "ok",
        "username": u.get("Login") or u.get("username"),
        "UserID": int(u.get("UserID")),
        "Embadding": u.get("Embadding"),
    }


def users_get_embedding(user_id):
    try:
        uid = int(user_id)
    except Exception:
        return None

    u = users.find_one({"UserID": uid}, projection={"Embadding": 1})
    if not u:
        return None
    emb = u.get("Embadding")
    return emb if isinstance(emb, list) else None


def train_user_embedding_batch(user_id: int, k: int = 5, lr: float = 0.03, steps: int = 40, reg: float = 1e-4):
    if MODEL is None:
        return {"status": "error", "message": "model not loaded"}
    uid = int(user_id) # приведення user_id до int
    cur = history.find( # останні k прикладів
        {
            "userID": uid,
            "json.feedback": "disagree",
            "json.user_rating": {"$ne": None},
            "json.impedance": {"$type": "string"},
        },# тільки потрібні поля
        projection={"json.impedance": 1, "json.user_rating": 1, "json.feedback_ts": 1, "json.timestamp": 1}
    ).sort( #найсвіжіший фідбек зверху
        [("json.feedback_ts", -1), ("json.timestamp", -1)]
    ).limit(int(k))
    imp20_list = [] #20 ознак імпедансу для кожного прикладу
    tgt_list = [] #цільові значення
    for d in cur: #вибрані записи
        j = d.get("json") or {}
        imp_line = j.get("impedance")
        tgt = j.get("user_rating")

        try:
            tgt = float(tgt)
        except Exception:
            continue

        try:#JSON-рядок impedance у dict
            payload = json.loads(imp_line)
        except Exception:
            continue

        pts = payload.get("points") # масив точок
        pts = pts if isinstance(pts, list) else []

        v20 = [] # 20 чисел
        for i in range(10): # фіксовано беремо перші 10 точок
            if i < len(pts) and isinstance(pts[i], dict): # якщо точка існує і є dict
                v20.append(_to_float(pts[i].get("real")))# додавання real
                v20.append(_to_float(pts[i].get("imag"))) # додавання imag
            else:
                v20.append(0.0)
                v20.append(0.0)

        imp20_list.append(v20)  # додавання сформованого вектору імпедансу до списку прикладів
        tgt_list.append(tgt)  # додавання цільового значення

    n = len(tgt_list)
    if n == 0:
        return {"status": "skip", "message": "no rated samples to train"}
    # поточний embedding користувача з БД (або дефолтний)
    emb0 = users_get_embedding(uid) or DEFAULT_EMBEDDING
    emb0 = [float(_to_float(x)) for x in emb0][:8]  # перетворення його в список float і обрізка до 8 значень
    while len(emb0) < 8:
        emb0.append(0.0)

    emb = torch.tensor(emb0, dtype=torch.float32, requires_grad=True)  #  trainable тензор embedding
    # перетворення списків в тензори
    imp20 = torch.tensor(imp20_list, dtype=torch.float32)   # (n, 20)
    tgt = torch.tensor(tgt_list, dtype=torch.float32)       # (n,)

    zeros8 = torch.zeros(8, dtype=torch.float32)

    for _ in range(int(steps)):# кілька кроків градієнтного спуску
        emb16 = torch.cat([emb, zeros8], dim=0).view(1, 16).repeat(n, 1)  # (n, 16)
        x = torch.cat([imp20, emb16], dim=1)  # (n, 36)

        out = MODEL(x)           # (n, 4) прогін через модель
        pred = out[:, 3]         # rating

        loss = ((pred - tgt) ** 2).mean()
        if reg and reg > 0: # штраф за великі значення emb
            loss = loss + float(reg) * (emb ** 2).mean()

        loss.backward() # обчислення градієнту
        with torch.no_grad(): # оновлення embedding вручну
            emb -= float(lr) * emb.grad # крок градієнтного спуску
            emb.grad.zero_() # обнулення градієнту перед наступною ітерацією

    # Перетворення embedding назад у  list
    new_emb = emb.detach().cpu().tolist()
    users.update_one({"UserID": uid}, {"$set": {"Embadding": new_emb}})
    return {"status": "ok", "Embadding": new_emb, "samples": n}



# HISTORY (userID as int)

def _next_entry_id(user_id: int) -> int:
    doc = history.find_one({"userID": int(user_id)}, sort=[("entryID", -1)], projection={"entryID": 1})
    return int(doc["entryID"] + 1) if doc and "entryID" in doc else 1


def history_add(user_id: int, json_payload: dict):
    entry_id = _next_entry_id(int(user_id))
    history.insert_one({"userID": int(user_id), "entryID": entry_id, "json": json_payload})
    return {"status": "ok", "entryID": entry_id}


def history_feedback(user_id: int, entry_id: int, feedback: str, user_rating, feedback_ts: float):
    sets = {"json.feedback": feedback, "json.user_rating": user_rating, "json.feedback_ts": feedback_ts}
    res = history.update_one(
        {"userID": int(user_id), "entryID": int(entry_id)},
        {"$set": sets}
    )
    if res.matched_count == 0:
        return {"status": "error", "message": "History entry not found"}
    return {"status": "ok"}


def history_list(user_id: int, limit: int = 200):
    cur = history.find({"userID": int(user_id)}).sort("json.timestamp", -1).limit(int(limit))
    items = []
    for d in cur:
        j = d.get("json", {}) if isinstance(d.get("json"), dict) else {}
        items.append({"id": int(d.get("entryID", 0)), **j})
    return {"status": "ok", "items": items}



# COMMAND HANDLERS

def handle_register(req): return users_register(req)
def handle_auth(req): return users_auth(req)


def handle_predict(req):
    payload = req.get("payload") if isinstance(req, dict) else None
    if payload is None:
        payload = req

    user_id = req.get("userID")
    emb = users_get_embedding(user_id) or DEFAULT_EMBEDDING

    try:
        pred = predict_from_impedance(payload, embedding8=emb)
        advice = advice_from_prediction(pred)
    except Exception as e:
        return {"status": "error", "message": str(e)}

    return {"status": "ok", "prediction": pred, "advice": advice}


def handle_history_add(req):
    user_id = req.get("userID") #userID з запиту
    payload = req.get("json") if isinstance(req.get("json"), dict) else {}

    r = history_add(user_id, payload) # запис  виміру в колекцію History
    if r.get("status") != "ok":
        return r

    uid = int(user_id)
    entry_id = int(r.get("entryID", 0)) #порядковий номер запису у історії

    # --- ТРИГЕР ДО-НАВЧАННЯ ---
    if entry_id > 0 and (entry_id % 5 == 0): # якщо entry_id кратний 5
        u = users.find_one({"UserID": uid}, projection={"LastTrainEntryID": 1})
        last_train = int((u or {}).get("LastTrainEntryID", 0)) # якщо поля немає —  ще не тренували (0)

        if last_train != entry_id:  # якщо  ще не тренували  на цьому entry_id —  тренуємо
            tr = train_user_embedding_batch(uid, k=5, lr=0.03, steps=40, reg=1e-4)
            log("🧠 train trigger on entryID", entry_id, "->", tr.get("status"),
                tr.get("message", ""), "samples=", tr.get("samples"))
            if tr.get("status") == "ok": #якщо тренування успішне — останній тренований entryID = цей
                users.update_one({"UserID": uid}, {"$set": {"LastTrainEntryID": entry_id}})

    return r


def handle_history_feedback(req):
    user_id = req.get("userID")
    entry_id = int(req.get("id") or 0)
    feedback = req.get("feedback")
    user_rating = req.get("user_rating")
    feedback_ts = float(req.get("feedback_ts") or time.time())
    return history_feedback(user_id, entry_id, feedback, user_rating, feedback_ts)


def handle_history_list(req):
    user_id = req.get("userID")
    limit = int(req.get("limit") or 200)
    return history_list(user_id, limit=limit)


HANDLERS = {
    "register": handle_register,
    "auth": handle_auth,
    "predict": handle_predict,
    "history_add": handle_history_add,
    "history_feedback": handle_history_feedback,
    "history_list": handle_history_list,
}


# =======================
# TCP JSON-LINE SERVER
# =======================
def _send_json_line(conn, obj):
    conn.sendall((json.dumps(obj, ensure_ascii=False) + "\n").encode("utf-8"))


def _handle_client(conn, addr):
    log("➡ connection from", addr)
    try:
        f = conn.makefile("r", encoding="utf-8", newline="\n")
        for line in f: # читання вхідних повідомлення
            raw = line.strip() #видалення пробілів та символів нового рядка
            if not raw:
                continue

            log("⬅ recv", _safe_preview(raw))

            try: #парсинг JSON
                req = json.loads(raw)
            except Exception:
                resp = {"status": "error", "message": "invalid json"}
                log("➡ send", _safe_preview(resp))
                _send_json_line(conn, resp) #  відповідь
                continue

            cmd = (req.get("cmd") or "").strip()  # команда (cmd) із запиту
            log("   cmd =", cmd)

            h = HANDLERS.get(cmd) # пошук відповідної handler-функцію по імені команди
            if h is None: # якщо  команди нема   "unknown cmd"
                resp = {"status": "error", "message": "unknown cmd", "cmd": cmd}
                log("➡ send", _safe_preview(resp))
                _send_json_line(conn, resp)
                continue
            # викликаємо handler
            try:
                resp = h(req)
            except Exception as e:
                resp = {"status": "error", "message": str(e), "cmd": cmd}

            log("➡ send", _safe_preview(resp))
            _send_json_line(conn, resp) # відповідь
    finally:
        try:
            conn.close()  #з’єднання закрито
        except Exception:
            pass
        log("⬅ closed", addr)


def server():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((Cloud_IP, Cloud_Port))
        s.listen(50)
        log(f"✔ Listening on {Cloud_IP}:{Cloud_Port}")
        while True:
            conn, addr = s.accept()
            threading.Thread(target=_handle_client, args=(conn, addr), daemon=True).start()


if __name__ == "__main__":
    server()
