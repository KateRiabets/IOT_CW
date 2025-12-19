
import React, { useState } from "react";
import "./modal.css";
import { fmtNum, suggestUserRating } from "../utils/format";
import { apiFeedback } from "../api/carrotApi";

function feedbackSymbol(entry) {
  if (!entry.feedback) return "—";
  if (entry.feedback === "agree") return "✓";
  if (entry.feedback === "disagree") return "✗";
  return "—";
}

export default function HistoryRow({
  entry,
  isOpen,
  onToggle,
  onFeedbackSaved
}) {
  const p = entry.prediction || {};
  const [rating, setRating] = useState(suggestUserRating(entry));
  const [status, setStatus] = useState("");

  async function sendFeedback(agree) {
    try {
      setStatus("⏳ надсилаємо...");
      await apiFeedback({
        id: entry.id,
        agree,
        user_rating: agree ? undefined : rating
      });
      setStatus("✅ збережено");
      if (onFeedbackSaved) {
        await onFeedbackSaved();
      }
    } catch (e) {
      setStatus("❌ помилка");
    }
  }

  const handleAgree = (e) => {
    e.stopPropagation();
    sendFeedback(true);
  };

  const handleDisagree = (e) => {
    e.stopPropagation();
    sendFeedback(false);
  };

  return (
    <>
      {/* СТРОКА ТАБЛИЦЫ */}
      <div
        className={`hist-row ${isOpen ? "opened" : ""}`}
        onClick={onToggle}
      >
        <div className="col id">{entry.id}</div>
        <div className="col">{fmtNum(p.sweet)}</div>
        <div className="col">{fmtNum(p.crunch)}</div>
        <div className="col">{fmtNum(p.juicy)}</div>
        <div className="col">{fmtNum(p.rating)}</div>
        <div className="col">
          <span
            className={
              entry.feedback === "agree"
                ? "fb-ok"
                : entry.feedback === "disagree"
                ? "fb-bad"
                : "fb-none"
            }
          >
            {feedbackSymbol(entry)}
          </span>
        </div>
      </div>

      {/* АККОРДЕОН ПОД СТРОКОЙ */}
      {isOpen && (
        <div className="hist-row-details">
          <div className="details-block">
            <b>AI прогноз:</b>
            <div>
              juicy={fmtNum(p.juicy)} | crunch={fmtNum(p.crunch)} | sweet=
              {fmtNum(p.sweet)} | rating={fmtNum(p.rating)}
            </div>
          </div>

          <div className="details-block">
            <b>Твоя оцінка:</b>{" "}
            {entry.feedback ? entry.feedback : "—"}{" "}
            {entry.feedback === "disagree" && entry.user_rating != null
              ? `(rating=${entry.user_rating})`
              : ""}
          </div>

          <details className="details-block">
            <summary>Сирий імпеданс (JSON)</summary>
            <pre>{entry.impedance}</pre>
          </details>

          <div className="details-block">
            <b>Змінив думку?</b>
            <div className="edit-row">
              <button onClick={handleAgree}>✅ Згоден</button>

              <div
                onClick={(e) => e.stopPropagation()}
                style={{ display: "flex", alignItems: "center", gap: 8 }}
              >
                <span>❌ Не згоден, мій rating:</span>
                <input
                  type="number"
                  min="1"
                  max="10"
                  step="1"
                  value={rating}
                  onChange={(e) => setRating(Number(e.target.value))}
                />
                <button onClick={handleDisagree}>Відправити</button>
              </div>

              <span className="muted">{status}</span>
            </div>
          </div>
        </div>
      )}
    </>
  );
}
