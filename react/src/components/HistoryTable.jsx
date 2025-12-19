

import React from "react";
import "./modal.css";
import HistoryRow from "./HistoryItem";

export default function HistoryTable({
  history,
  openedId,
  onToggle,
  onFeedbackSaved
}) {
  return (
    <div className="hist-table-wrapper">

      <div className="hist-header">
        <div className="col id">№</div>
        <div className="col">солодкість</div>
        <div className="col">хрумкість</div>
        <div className="col">соковитість</div>
        <div className="col">рейтинг</div>
        <div className="col">фідбек</div>
      </div>

      <div className="hist-body">
        {history.map(entry => (
          <HistoryRow
            key={entry.id}
            entry={entry}
            isOpen={openedId === entry.id}
            onToggle={() => onToggle(entry.id)}
            onFeedbackSaved={onFeedbackSaved}
          />
        ))}
      </div>
    </div>
  );
}
