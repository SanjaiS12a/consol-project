import { useState, type FormEvent } from "react";
import { api, setStoredToken } from "../api";
import type { User } from "../types";

interface AuthGateProps {
  onAuthenticated: (user: User) => void;
}

export function AuthGate({ onAuthenticated }: AuthGateProps) {
  const [mode, setMode] = useState<"login" | "bootstrap">("login");
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [language, setLanguage] = useState<"ta" | "en">("ta");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const res =
        mode === "login"
          ? await api.login(username.trim(), password)
          : await api.bootstrapOwner({
              username: username.trim(),
              full_name: fullName.trim(),
              password,
              preferred_language: language,
            });
      setStoredToken(res.access_token);
      onAuthenticated(res.user);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", padding: 24 }}>
      <div className="card" style={{ width: "min(440px, 100%)", padding: 28 }}>
        <div className="brand" style={{ marginBottom: 18 }}>
          <div className="brand-mark">T</div>
          <div>
            <div style={{ fontSize: 19, fontWeight: 700 }}>TextileOS Manager Portal</div>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              Light-Theme Operations · Zero-OCR Fast Entry
            </div>
          </div>
        </div>

        <div className="tabs" style={{ marginBottom: 16 }}>
          <button
            type="button"
            className={`tab-btn ${mode === "login" ? "active" : ""}`}
            onClick={() => {
              setMode("login");
              setError(null);
            }}
          >
            Staff Sign In
          </button>
          <button
            type="button"
            className={`tab-btn ${mode === "bootstrap" ? "active" : ""}`}
            onClick={() => {
              setMode("bootstrap");
              setError(null);
            }}
          >
            First-Time Owner Setup
          </button>
        </div>

        {error && <div className="alert-error">{error}</div>}

        <form onSubmit={handleSubmit} style={{ display: "grid", gap: 12 }}>
          <label className="field">
            Username
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="owner1 or manager1"
              required
              minLength={2}
            />
          </label>

          {mode === "bootstrap" && (
            <>
              <label className="field">
                Full Name
                <input
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="Factory Owner"
                  required
                  minLength={2}
                />
              </label>
              <label className="field">
                Preferred Language
                <select
                  value={language}
                  onChange={(e) => setLanguage(e.target.value as "ta" | "en")}
                >
                  <option value="ta">Tamil (தமிழ்)</option>
                  <option value="en">English</option>
                </select>
              </label>
            </>
          )}

          <label className="field">
            Password
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Minimum 6 characters"
              required
              minLength={4}
            />
          </label>

          <button type="submit" className="btn btn-primary" disabled={busy} style={{ justifyContent: "center" }}>
            {busy
              ? "Connecting..."
              : mode === "login"
                ? "Sign In to TextileOS"
                : "Create Owner Account & Enter"}
          </button>
        </form>
      </div>
    </div>
  );
}
