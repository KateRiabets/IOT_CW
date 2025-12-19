
import React from "react";
import HistoryTable from "./HistoryTable";
import "./historyDrawer.css";

export default function HistoryDrawer({
  open,
  onToggle,
  history,
  openedId,
  onRowToggle,
  onFeedbackSaved
}) {
  return (
    <div className={`history-drawer ${open ? "open" : ""}`}>

      {}
      <div className="history-tab" onClick={onToggle}>
        Історія
      </div>

      {}
      <div className="history-content">
        <HistoryTable
          history={history}
          openedId={openedId}
          onToggle={onRowToggle}
          onFeedbackSaved={onFeedbackSaved}
        />
      </div>

    </div>
  );
}
