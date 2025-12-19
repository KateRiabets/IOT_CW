//// src/api/carrotApi.js
//
//const BASE_URL = "http://127.0.0.1:5000";
//
//async function handleJsonResponse(res) {
//  const data = await res.json();
//  if (!res.ok) {
//    const msg = data && data.message ? data.message : "Request error";
//    throw new Error(msg);
//  }
//  return data;
//}
//
//export async function apiConnect() {
//  const res = await fetch(`${BASE_URL}/connect`, {
//    method: "POST",
//    headers: { "Content-Type": "application/json" },
//    body: JSON.stringify({})
//  });
//  return handleJsonResponse(res);
//}
//
//export async function apiMeasure() {
//  const res = await fetch(`${BASE_URL}/measure`, {
//    method: "POST"
//  });
//  return handleJsonResponse(res);
//}
//
//export async function apiHistory() {
//  const res = await fetch(`${BASE_URL}/history`);
//  return handleJsonResponse(res);
//}
//
//export async function apiFeedback({ id, agree, user_rating }) {
//  const payload = { id, agree };
//  if (agree === false) {
//    payload.user_rating = user_rating;
//  }
//
//  const res = await fetch(`${BASE_URL}/feedback`, {
//    method: "POST",
//    headers: { "Content-Type": "application/json" },
//    body: JSON.stringify(payload)
//  });
//
//  return handleJsonResponse(res);
//}
import { jsonFetch } from "./http";

export async function apiConnect() {
  return jsonFetch("/connect", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
}

export async function apiMeasure() {
  return jsonFetch("/measure", { method: "POST" });
}

export async function apiHistory() {
  return jsonFetch("/history");
}

export async function apiFeedback({ id, agree, user_rating }) {
  const payload = { id, agree };
  if (agree === false) payload.user_rating = user_rating;

  return jsonFetch("/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
