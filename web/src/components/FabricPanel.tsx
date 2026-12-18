import { useState, type FormEvent } from "react";
import { Layers } from "lucide-react";
import { api } from "../api";
import type { FabricStock, User } from "../types";

interface FabricPanelProps {
  user: User;
  fabricLots: FabricStock[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
}

export function FabricPanel({ user, fabricLots, onRefresh, onNotice, onError }: FabricPanelProps) {
  const canManage = user.role === "owner" || user.role === "manager";
  const [fabricType, setFabricType] = useState("Combed Cotton");
  const [color, setColor] = useState("Black");
  const [gsm, setGsm] = useState("180");
  const [availableKg, setAvailableKg] = useState("250");
  const [thresholdKg, setThresholdKg] = useState("50");
  const [busy, setBusy] = useState(false);

  async function handleAddLot(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      await api.createFabric({
        fabric_type: fabricType.trim(),
        color: color.trim(),
        gsm: Number(gsm),
        available_kg: availableKg,
        reorder_threshold_kg: thresholdKg,
      });
      onNotice("Added fabric stock lot");
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not add fabric lot");
    } finally {
      setBusy(false);
    }
  }

  async function handleQuickUsage(lotId: number, payload: { consumed_kg?: string; scrap_kg?: string }) {
    setBusy(true);
    try {
      await api.logFabricUsage(lotId, payload);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not update fabric usage");
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      {canManage && (
        <div className="card">
          <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>
            Add Fabric Stock Lot
          </div>
          <form onSubmit={handleAddLot} style={{ display: "grid", gap: 10 }}>
            <div className="form-grid">
              <label className="field">
                Fabric Type *
                <input value={fabricType} onChange={(e) => setFabricType(e.target.value)} required />
              </label>
              <label className="field">
                Color *
                <input value={color} onChange={(e) => setColor(e.target.value)} required />
              </label>
              <label className="field">
                GSM *
                <input type="number" min={50} value={gsm} onChange={(e) => setGsm(e.target.value)} required />
              </label>
              <label className="field">
                Available (kg) *
                <input
                  type="number"
                  min={0}
                  step="0.01"
                  value={availableKg}
                  onChange={(e) => setAvailableKg(e.target.value)}
                  required
                />
              </label>
              <label className="field">
                Reorder Threshold (kg)
                <input
                  type="number"
                  min={0}
                  step="0.01"
                  value={thresholdKg}
                  onChange={(e) => setThresholdKg(e.target.value)}
                />
              </label>
            </div>
            <div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                <Layers size={15} />
                Save Fabric Lot
              </button>
            </div>
          </form>
        </div>
      )}

      <div className="card">
        <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 10 }}>
          Fabric Inventory & Wastage ({fabricLots.length})
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Fabric</th>
                <th>Color / GSM</th>
                <th>Available</th>
                <th>Consumed</th>
                <th>Scrap</th>
                <th>Status</th>
                <th>Quick Log</th>
              </tr>
            </thead>
            <tbody>
              {fabricLots.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ color: "var(--text-muted)" }}>
                    No fabric lots added yet.
                  </td>
                </tr>
              )}
              {fabricLots.map((lot) => (
                <tr key={lot.id}>
                  <td><strong>{lot.fabric_type}</strong></td>
                  <td>{lot.color} · {lot.gsm} GSM</td>
                  <td><strong>{lot.available_kg} kg</strong></td>
                  <td>{lot.consumed_kg} kg</td>
                  <td>{lot.scrap_kg} kg</td>
                  <td>
                    {lot.needs_reorder ? (
                      <span className="badge badge-amber">Reorder Needed</span>
                    ) : (
                      <span className="badge badge-emerald">Healthy</span>
                    )}
                  </td>
                  <td>
                    <div style={{ display: "flex", gap: 6 }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={busy}
                        onClick={() => handleQuickUsage(lot.id, { consumed_kg: "10.00" })}
                      >
                        -10kg Used
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={busy}
                        onClick={() => handleQuickUsage(lot.id, { scrap_kg: "2.00" })}
                      >
                        +2kg Scrap
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
