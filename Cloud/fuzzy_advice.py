def _clamp(x, a=0.0, b=1.0):
    try:
        x = float(x)
    except Exception:
        x = a
    return max(a, min(b, x))

def _tri(x, a, b, c): #трикутна функція належності
    if x <= a or x >= c:  # якщо x за межами [a, c] — належність 0
        return 0.0
    if x == b:
        return 1.0
    if x < b:  # у вершині трикутника (b) належність 1
        return (x - a) / (b - a) # ліва частина трикутника зростає від 0 до 1
    return (c - x) / (c - b)

def _trap(x, a, b, c, d): #трапецієподібна функція належності
    if x <= a or x >= d: # якщо x за межами [a, d] — належність 0
        return 0.0
    if b <= x <= c: # всередині  [b, c] належність 1
        return 1.0
    if x < b: #від a до b належність росте 0 -> 1
        return (x - a) / (b - a)
    return (d - x) / (d - c) #від c до d належність падає 1 -> 0

def _normalize_01(v): #нормалізація в 0..1

    try:
        v = float(v)
    except Exception:
        return 0.0

    # значення схоже на 0..1
    if v <= 1.5:
        return _clamp(v, 0.0, 1.0)

    # значення схоже на  0..5
    if v <= 5.0:
        return _clamp(v / 5.0, 0.0, 1.0)

    # значення схоже на  0..10
    if v <= 10.0:
        return _clamp(v / 10.0, 0.0, 1.0)

    # якщо значення дуже велике
    import math
    return _clamp(1.0 / (1.0 + math.exp(-(v - 5.0))), 0.0, 1.0)

def advice_from_prediction(pred: dict) -> dict:
    # НОРМАЛІЗАЦІЯ
    juicy  = _normalize_01(pred.get("juicy", 0.0))
    crunch = _normalize_01(pred.get("crunch", 0.0))
    sweet  = _normalize_01(pred.get("sweet", 0.0))
    rating = _normalize_01(pred.get("rating", 0.0))

    # НЕЧІТКІ МНОЖИНИ

    # Quality (rating)
    q_bad  = _trap(rating, 0.00, 0.00, 0.25, 0.40)
    q_ok   = _tri (rating, 0.28, 0.52, 0.78)
    q_good = _trap(rating, 0.62, 0.74, 1.00, 1.00)

    # Sweetness
    sw_low  = _trap(sweet,  0.00, 0.00, 0.25, 0.45)
    sw_med  = _tri (sweet,  0.28, 0.52, 0.80)
    sw_high = _trap(sweet,  0.62, 0.74, 1.00, 1.00)  # lowered

    # Crunch
    cr_low  = _trap(crunch, 0.00, 0.00, 0.25, 0.45)
    cr_med  = _tri (crunch, 0.28, 0.52, 0.80)
    cr_high = _trap(crunch, 0.62, 0.74, 1.00, 1.00)  # lowered

    # Juicy
    ju_low  = _trap(juicy,  0.00, 0.00, 0.25, 0.45)
    ju_med  = _tri (juicy,  0.28, 0.52, 0.80)
    ju_high = _trap(juicy,  0.70, 0.82, 1.00, 1.00)


    # ПРАВИЛА

    # НЕ ЇСТИ
    # Якщо якість погана
    R_dont = q_bad

    # ЇСТИ СИРИМ
    R_raw1 = min(q_good, cr_high, sw_high)  # good AND crunchy_high AND sweet_high
    R_raw2 = min(q_good, cr_high, sw_med, ju_med) # good AND crunchy_high AND sweet_med AND juicy_med
    R_raw3 = min(q_good, cr_med,  sw_high, ju_med) # good AND crunchy_med AND sweet_high AND juicy_med
    R_raw4 = min(q_good, max(cr_med, cr_high), sw_med, max(ju_med, ju_high)) # good AND (crunch >= medium) AND sweet_medium AND (juicy >= medium)
    R_raw5 = min(q_good, max(cr_med, cr_high), max(sw_med, sw_low), ju_med) # good AND (crunch >= medium) AND (sweet >= low/med) AND juicy_medium

    R_raw = max(R_raw1, R_raw2, R_raw3, R_raw4, R_raw5)  # загальна сила "eat_raw" — максимальна з усіх raw-правил (OR = max)

    # ПРИГОТУВАТИ

    R_cook1 = min(q_ok,   max(sw_low, cr_low))  # ok AND (sweet_low OR crunch_low)
    R_cook2 = min(q_good, max(sw_low, cr_low)) # good AND (sweet_low OR crunch_low)
    R_cook3 = min(max(q_ok, q_good), ju_high, max(cr_low, cr_med)) # (ok OR good) AND juicy_high AND (crunch_low OR crunch_med)
    R_cook4 = min(max(q_ok, q_good), ju_high, sw_low)  # (ok OR good) AND juicy_high AND sweet_low
    R_cook  = max(R_cook1, R_cook2, R_cook3, R_cook4) # загальна сила "cook" — максимум серед cook-правил


    # ВИБІР РІШЕННЯ

    scores = {"eat_raw": float(R_raw), "cook": float(R_cook), "dont_eat": float(R_dont)}
    label = max(scores, key=lambda k: scores[k]) #  клас з найбільшою силою

    if label == "eat_raw":
        text = "Краще з’їсти сирим ✅"
    elif label == "cook":
        text = "Краще приготувати 🍳"
    else:
        text = "Краще не їсти ❌"


    debug = {
        "n": {"juicy": juicy, "crunch": crunch, "sweet": sweet, "rating": rating},
        "scores": scores
    }

    return {"label": label, "text": text, "debug": debug}
