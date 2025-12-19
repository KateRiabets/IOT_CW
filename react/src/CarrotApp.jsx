import React, { useState, useEffect } from "react";
import { apiConnect, apiHistory, apiMeasure } from "./api/carrotApi";

import ConnectCircleButton from "./components/ConnectCircleButton";
import ResultPanel from "./components/ResultPanel";
import HistoryDrawer from "./components/HistoryDrawer";

import { FiLogOut } from "react-icons/fi";
import "./CarrotApp.css";

export default function App() {
  // --- connection ---
  const [connected, setConnected] = useState(false);
  const [connectError, setConnectError] = useState(null);
  const [connecting, setConnecting] = useState(false);
  const [statusText, setStatusText] = useState("");

  // --- measurement/result ---
  const [prediction, setPrediction] = useState(null);
  const [advice, setAdvice] = useState(null);
  const [measuring, setMeasuring] = useState(false);
  const [measureDone, setMeasureDone] = useState(false);

  // --- history ---
  const [historyOpen, setHistoryOpen] = useState(false);
  const [history, setHistory] = useState([]);
  const [openedId, setOpenedId] = useState(null);

  useEffect(() => {
    loadHistory();
  }, []);

  async function loadHistory() {
    try {
      const h = await apiHistory();
      setHistory(h);
    } catch (e) {
      console.error("Ошибка загрузки истории:", e);
    }
  }

  function handleToggleRow(id) {
    setOpenedId((prev) => (prev === id ? null : id));
  }

  async function handleConnect() {
    console.log("👉 CONNECT CLICK");

    setConnecting(true);
    setConnectError(null);
    setStatusText("Connecting...");

    try {
      console.log("👉 sending POST /connect");
      const res = await apiConnect();
      console.log("👉 response from /connect:", res);

      if (res.status === "ok") {
        setConnected(true);
        setStatusText("Connected");
      } else {
        setConnected(false);
        setConnectError("Connection failed");
        setStatusText("");
      }
    } catch (e) {
      console.error("❌ connect error:", e);
      setConnected(false);
      setConnectError(e.message || "Connection failed");
      setStatusText("");
    } finally {
      setConnecting(false);
    }
  }

  async function handleMeasure() {
    setMeasuring(true);
    setStatusText("Measuring...");
    setConnectError(null);

    try {
      const res = await apiMeasure();
      console.log("MEASURE RES:", res);
      console.log("ADVICE:", res?.entry?.advice);

      if (res.status === "ok") {
        setPrediction(res.entry.prediction);
        setAdvice(res.entry.advice);

        setStatusText("Measurement complete");
        setMeasureDone(true);

        await loadHistory();
      } else {
        setStatusText("");
        setConnectError("Measurement failed");
      }
    } catch (e) {
      setStatusText("");
      setConnectError(e.message || "Measurement error");
    } finally {
      setMeasuring(false);
    }
  }

  function handleRestartFromResult() {
    setPrediction(null);
    setAdvice(null);
    setMeasureDone(false);
  }

  const statusLine = connectError
    ? `❌ ${connectError}`
    : measuring
    ? "⏳ Measuring..."
    : connecting
    ? "⏳ Connecting..."
    : measureDone
    ? "Measurement complete"
    : connected
    ? "Connected"
    : "";

  function handleLogout() {
    localStorage.removeItem("user_id");
    window.location.href = "/auth";
  }

  return (
    <div className="center-wrapper">
      {/* ИКОНКА ВЫХОДА */}
      <button
        className="logout-icon"
        title="Вийти"
        aria-label="Вийти"
        onClick={handleLogout}
      >
        <FiLogOut size={22} />
      </button>

      <div style={{ textAlign: "center", color: "white" }}>
        {/* STATUS */}
        {statusLine && (
          <div style={{ marginTop: -10, marginBottom: 20, fontSize: "20px" }}>
            {statusLine}
          </div>
        )}


        {!prediction && (
          <ConnectCircleButton
            text={connected ? "Виміряти" : "Підключитися"}
            onClick={connected ? handleMeasure : handleConnect}
            loading={connected ? measuring : connecting}
          />
        )}


        <ResultPanel
          pred={prediction}
          advice={advice}
          onRestart={handleRestartFromResult}
        />


        {historyOpen && (
          <div
            className="history-backdrop"
            onClick={() => setHistoryOpen(false)}
          />
        )}


        <HistoryDrawer
          open={historyOpen}
          onToggle={() => setHistoryOpen((o) => !o)}
          history={history}
          openedId={openedId}
          onRowToggle={handleToggleRow}
          onFeedbackSaved={loadHistory}
        />
      </div>
    </div>
  );
}