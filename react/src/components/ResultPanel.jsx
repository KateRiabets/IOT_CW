import "./resultPanel.css";
import { FaStar } from "react-icons/fa";

export default function ResultPanel({ pred, advice, onRestart }) {
  if (!pred) return null;

  return (
    <div className="result-panel animate-in">
      <div className="result-left">
        <button className="circle-button small" onClick={onRestart}>
          Виміряти
        </button>
      </div>

      <div className="result-right">
        <div className="metrics-row">
          <div className="metric">
            <FaStar size={32} />
            <div className="metric-value">{pred.juicy.toFixed(1)}</div>
            <div className="metric-label">Соковитість</div>
          </div>

          <div className="metric">
            <FaStar size={32} />
            <div className="metric-value">{pred.crunch.toFixed(1)}</div>
            <div className="metric-label">Хрусткість</div>
          </div>

          <div className="metric">
            <FaStar size={32} />
            <div className="metric-value">{pred.sweet.toFixed(1)}</div>
            <div className="metric-label">Солодкість</div>
          </div>

          <div className="metric">
            <FaStar size={32} />
            <div className="metric-value">{pred.rating.toFixed(1)}</div>
            <div className="metric-label">Оцінка</div>
          </div>
        </div>

        <div className="chef-tip">Порада від шефа</div>

        <div className="chef-text">
          {advice?.text ?? "—"}
        </div>
      </div>
    </div>
  );
}
