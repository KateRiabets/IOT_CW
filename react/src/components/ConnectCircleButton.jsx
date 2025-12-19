// src/components/ConnectCircleButton.jsx
// import React from "react";
// import "./circle.css"; // стили создадим ниже
//
// export default function ConnectCircleButton({ text, onClick, disabled }) {
//   return (
//     <div className="circle-wrapper">
//       <button className="circle-button" onClick={onClick} disabled={disabled}>
//         {text}
//       </button>
//     </div>
//   );
// }
import "./circle.css";

export default function ConnectCircleButton({ text, onClick, loading }) {
  return (
    <div className="wave-container">

      {}
      {loading && (
        <>
          <div className="wave"></div>
          <div className="wave wave2"></div>
        </>
      )}

      <button
        className={
          "circle-button" + (loading ? " pulsing" : "")
        }
        onClick={onClick}
        disabled={loading}
      >
        {text}
      </button>
    </div>
  );
}
