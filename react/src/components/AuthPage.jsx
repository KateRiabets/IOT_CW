import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import "./auth.css";
import { apiLogin, apiRegister } from "../api/authApi";
import { getBaseUrl, setBaseUrl } from "../api/http";

export default function AuthPage() {
  const nav = useNavigate();

  const [tab, setTab] = useState("login");
  const [baseUrlInput, setBaseUrlInput] = useState(getBaseUrl());
  const [msg, setMsg] = useState(null); // {text, ok}
  const [loading, setLoading] = useState(false);

  const [loginUsername, setLoginUsername] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  const [regUsername, setRegUsername] = useState("");
  const [regPassword, setRegPassword] = useState("");
  const [regPassword2, setRegPassword2] = useState("");

  function showMessage(text, ok = true) {
    setMsg({ text, ok });
  }
  function clearMessage() {
    setMsg(null);
  }

  function handleSaveBase() {
    const norm = setBaseUrl(baseUrlInput);
    showMessage("BASE_URL збережено: " + norm, true);
  }

  async function onLogin(e) {
    e.preventDefault();
    clearMessage();
    setLoading(true);
    try {
      const data = await apiLogin({
        username: loginUsername.trim(),
        password: loginPassword,
      });


      const userId = data?.UserID ?? data?.userID;
      if (userId != null) localStorage.setItem("user_id", String(userId));
      else localStorage.setItem("user_id", "1"); // на всякий случай

      showMessage(data?.message || "Успішний вхід ✅", true);
      nav("/", { replace: true });
    } catch (err) {
      showMessage("Помилка входу: " + err.message, false);
    } finally {
      setLoading(false);
    }
  }

  async function onRegister(e) {
    e.preventDefault();
    clearMessage();

    if (regPassword !== regPassword2) {
      showMessage("Паролі не співпадають", false);
      return;
    }

    setLoading(true);
    try {
      const data = await apiRegister({
        username: regUsername.trim(),
        password: regPassword,
      });

      showMessage(data?.message || "Реєстрація успішна ✅ Тепер увійдіть.", true);
      setTab("login");
      setLoginUsername(regUsername.trim());
      setLoginPassword("");
    } catch (err) {
      showMessage("Помилка реєстрації: " + err.message, false);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-body">
      <div className="wrap">
        <div className="card">
          <div className="title">Вхід / Реєстрація</div>

          <div className="server">
            <input
              value={baseUrlInput}
              onChange={(e) => setBaseUrlInput(e.target.value)}
            />
            <button type="button" onClick={handleSaveBase}>
              Зберегти
            </button>
          </div>

          <div className="tabs" role="tablist" aria-label="Auth tabs">
            <button
              className={"tab " + (tab === "login" ? "active" : "")}
              type="button"
              onClick={() => { clearMessage(); setTab("login"); }}
            >
              Вхід
            </button>
            <button
              className={"tab " + (tab === "register" ? "active" : "")}
              type="button"
              onClick={() => { clearMessage(); setTab("register"); }}
            >
              Реєстрація
            </button>
          </div>

          {tab === "login" && (
            <form className="active" onSubmit={onLogin} autoComplete="on">
              <label>Логін</label>
              <input
                value={loginUsername}
                onChange={(e) => setLoginUsername(e.target.value)}
                required
                minLength={3}
              />

              <label>Пароль</label>
              <input
                type="password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                required
                minLength={6}
              />

              <button className="btn" type="submit" disabled={loading}>
                {loading ? "..." : "Увійти"}
              </button>

              <div className="small">
                <span>Немає акаунта?</span>
                <a
                  href="#"
                  onClick={(e) => { e.preventDefault(); clearMessage(); setTab("register"); }}
                >
                  Зареєструватися
                </a>
              </div>
            </form>
          )}

          {tab === "register" && (
            <form className="active" onSubmit={onRegister} autoComplete="on">
              <label>Логін</label>
              <input
                value={regUsername}
                onChange={(e) => setRegUsername(e.target.value)}
                required
                minLength={3}
              />

              <label>Пароль</label>
              <input
                type="password"
                value={regPassword}
                onChange={(e) => setRegPassword(e.target.value)}
                required
                minLength={6}
              />

              <label>Повтор пароля</label>
              <input
                type="password"
                value={regPassword2}
                onChange={(e) => setRegPassword2(e.target.value)}
                required
                minLength={6}
              />

              <button className="btn" type="submit" disabled={loading}>
                {loading ? "..." : "Створити акаунт"}
              </button>

              <div className="small">
                <span>Вже є акаунт?</span>
                <a
                  href="#"
                  onClick={(e) => { e.preventDefault(); clearMessage(); setTab("login"); }}
                >
                  Увійти
                </a>
              </div>
            </form>
          )}

          {msg && (
            <div className={"msg " + (msg.ok ? "ok" : "err")}>
              {msg.text}
            </div>
          )}


        </div>
      </div>
    </div>
  );
}
