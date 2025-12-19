import React from "react";
import HistoryItem from "./HistoryItem";

export default function HistoryList({ history, openedId, onToggle }) {
  return (
    <div className="hist-list">
      {history.map(e => (
        <HistoryItem
          key={e.id}
          entry={e}
          isOpen={openedId === e.id}
          onToggle={() => onToggle(e.id)}
        />
      ))}
    </div>
  );
}
