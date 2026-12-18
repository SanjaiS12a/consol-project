import { useState, type FormEvent } from "react";
import { ShieldCheck } from "lucide-react";
import { api } from "../api";
import type { AuditLog, StageName, User } from "../types";

interface TeamAuditPanelProps {
  currentUser: User;
  users: User[];
  auditLogs: AuditLog[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
}

export function TeamAuditPanel({
  currentUser,
  users,
  auditLogs,
  onRefresh,
  onNotice,
  onError,
}: TeamAuditPanelProps) {
  const [username, setUsername] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"manager" | "stage_lead" | "owner">("stage_lead");
  const [assignedStage, setAssignedStage] = useState<StageName>("stitching");
  const [language, setLanguage] = useState<"ta" | "en">("ta");
  const [busy, setBusy] = useState(false);

  async function handleCreateUser(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.createUser({
        username: username.trim(),
        full_name: fullName.trim(),
        password,
        role,
        assigned_stage: role === "stage_lead" ? assignedStage : null,
        preferred_language: language,
      });
      setUsername("");
      setFullName("");
      setPassword("");
      onNotice("Created staff account");
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not create staff user");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <div className="card">
        <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>
          Add Manager or Stage Lead
        </div>
        <form onSubmit={handleCreateUser} style={{ display: "grid", gap: 10 }}>
          <div className="form-grid">
            <label className="field">
              Username *
              <input value={username} onChange={(e) => setUsername(e.target.value)} required />
            </label>
            <label className="field">
              Full Name *
              <input value={fullName} onChange={(e) => setFullName(e.target.value)} required />
            </label>
            <label className="field">
              Password *
              <input
                type="password"
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </label>
            <label className="field">
              Role
              <select
                value={role}
                onChange={(e) => setRole(e.target.value as "manager" | "stage_lead" | "owner")}
              >
                <option value="stage_lead">Stage Lead</option>
                <option value="manager">Manager</option>
                {currentUser.role === "owner" && <option value="owner">Owner</option>}
              </select>
            </label>
            {role === "stage_lead" && (
              <label className="field">
                Assigned Stage
                <select
                  value={assignedStage}
                  onChange={(e) => setAssignedStage(e.target.value as StageName)}
                >
                  <option value="cutting">Cutting</option>
                  <option value="printing">Printing</option>
                  <option value="stitching">Stitching</option>
                  <option value="finishing">Finishing</option>
                  <option value="packing">Packing</option>
                </select>
              </label>
            )}
            <label className="field">
              Language
              <select value={language} onChange={(e) => setLanguage(e.target.value as "ta" | "en")}>
                <option value="ta">Tamil</option>
                <option value="en">English</option>
              </select>
            </label>
          </div>
          <div>
            <button type="submit" className="btn btn-primary" disabled={busy}>
              <ShieldCheck size={15} />
              Create Staff Account
            </button>
          </div>
        </form>
      </div>

      <div className="grid-2">
        <div className="card">
          <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>
            Factory Team ({users.length})
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>User</th>
                  <th>Role</th>
                  <th>Stage</th>
                </tr>
              </thead>
              <tbody>
                {users.map((u) => (
                  <tr key={u.id}>
                    <td>
                      <strong>{u.full_name}</strong> ({u.username})
                    </td>
                    <td><span className="badge badge-indigo">{u.role}</span></td>
                    <td>{u.assigned_stage ?? "All"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>

        <div className="card">
          <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>
            Immutable Audit Trail ({auditLogs.length})
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Entity</th>
                  <th>Time</th>
                </tr>
              </thead>
              <tbody>
                {auditLogs.map((log) => (
                  <tr key={log.id}>
                    <td><strong>{log.action}</strong></td>
                    <td>{log.entity_type} #{log.entity_id ?? "-"}</td>
                    <td style={{ color: "var(--text-muted)" }}>
                      {new Date(log.created_at).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
