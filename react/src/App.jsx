import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import AuthPage from "./components/AuthPage";
import CarrotApp from "./CarrotApp";

function isAuthed() {
  return Boolean(localStorage.getItem("user_id"));
}

function Protected({ children }) {
  return isAuthed() ? children : <Navigate to="/auth" replace />;
}

export default function App() {
  return (
    <Routes>

      <Route
        path="/auth"
        element={isAuthed() ? <Navigate to="/" replace /> : <AuthPage />}
      />


      <Route
        path="/"
        element={
          <Protected>
            <CarrotApp />
          </Protected>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
