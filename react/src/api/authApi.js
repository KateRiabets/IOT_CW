import { jsonFetch } from "./http";

export function apiLogin({ username, password }) {
  return jsonFetch("/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}

export function apiRegister({ username, password }) {
  return jsonFetch("/auth/register", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
}
