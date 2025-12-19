// src/utils/format.js

export function fmtNum(x) {
  if (x === null || x === undefined) return "—";
  const n = Number(x);
  if (Number.isNaN(n)) return String(x);
  return n.toFixed(2);
}

export function badgeForFeedback(entry) {
  if (!entry.feedback) return "без оцінки";
  if (entry.feedback === "agree") return "✅ згоден";
  return "❌ не згоден";
}

export function suggestUserRating(entry) {
  if (entry.feedback === "disagree" && entry.user_rating != null)
    return entry.user_rating;

  const pr = entry.prediction?.rating;
  if (pr == null) return 7;

  return Math.min(10, Math.max(1, Math.round(pr)));
}
