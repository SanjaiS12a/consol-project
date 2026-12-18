import { useState, type FormEvent } from "react";
import { Copy, FileText, Flame, Plus, Zap } from "lucide-react";
import { api, formatInr } from "../api";
import type { AutoBill, Customer, Order, StageName, User } from "../types";

interface OrdersPanelProps {
  user: User;
  customers: Customer[];
  orders: Order[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
}

const STAGE_LABELS: Record<StageName, string> = {
  cutting: "Cutting",
  printing: "Printing",
  stitching: "Stitching",
  finishing: "Finishing",
  packing: "Packing",
};

export function OrdersPanel({
  user,
  customers,
  orders,
  onRefresh,
  onNotice,
  onError,
}: OrdersPanelProps) {
  const canManageOrders = user.role === "owner" || user.role === "manager";
  const [showQuickForm, setShowQuickForm] = useState(true);
  const [rushOnly, setRushOnly] = useState(false);

  // Order-First (3 core fields + optional specs)
  const [customerId, setCustomerId] = useState<string>(customers[0]?.id ? String(customers[0].id) : "");
  const [quantity, setQuantity] = useState("500");
  const [dueDate, setDueDate] = useState(() => {
    const d = new Date();
    d.setDate(d.getDate() + 7);
    return d.toISOString().slice(0, 10);
  });
  const [styleName, setStyleName] = useState("Round-Neck T-Shirt");
  const [color, setColor] = useState("Black");
  const [fabricGsm, setFabricGsm] = useState("180");
  const [unitPrice, setUnitPrice] = useState("250");
  const [advanceInr, setAdvanceInr] = useState("");
  const [isRush, setIsRush] = useState(false);
  const [busyKey, setBusyKey] = useState<string | null>(null);
  const [autoBill, setAutoBill] = useState<AutoBill | null>(null);

  const visibleOrders = rushOnly ? orders.filter((o) => o.is_rush) : orders;

  async function handleCreateOrder(e: FormEvent) {
    e.preventDefault();
    const resolvedCustomerId = Number(customerId || customers[0]?.id);
    if (!resolvedCustomerId) {
      onError("Create a buyer in the Buyers & ₹ Ledger tab first.");
      return;
    }
    setBusyKey("create-order");
    try {
      const created = await api.createOrder({
        customer_id: resolvedCustomerId,
        quantity: Number(quantity),
        due_date: dueDate,
        style_name: styleName.trim() || "Round-Neck T-Shirt",
        color: color.trim() || "Black",
        fabric_gsm: Number(fabricGsm) || 180,
        unit_price_inr: unitPrice || "0",
        is_rush: isRush,
        ...(Number(advanceInr) > 0 ? { advance_amount_inr: advanceInr } : {}),
      });
      setAdvanceInr("");
      setIsRush(false);
      onNotice(`Created ${created.order_code} (${created.quantity} pcs)`);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not create order");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleRepeatOrder(order: Order) {
    const nextWeek = new Date();
    nextWeek.setDate(nextWeek.getDate() + 7);
    setBusyKey(`repeat-${order.id}`);
    try {
      const cloned = await api.repeatOrder(order.id, {
        due_date: nextWeek.toISOString().slice(0, 10),
        quantity: order.quantity,
      });
      onNotice(`Cloned ${order.order_code} → ${cloned.order_code} in 1 tap`);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Repeat order failed");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleStageTap(
    orderId: number,
    stageName: StageName,
    payload: { delta_qty?: number; mark_done?: boolean }
  ) {
    setBusyKey(`tap-${orderId}-${stageName}`);
    try {
      await api.tapStage(orderId, stageName, payload);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Stage update failed");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleToggleRush(order: Order) {
    setBusyKey(`rush-${order.id}`);
    try {
      await api.toggleRush(order.id, !order.is_rush);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not toggle rush flag");
    } finally {
      setBusyKey(null);
    }
  }

  async function handleAutoBill(order: Order) {
    setBusyKey(`bill-${order.id}`);
    try {
      const bill = await api.autoBill(order.id);
      setAutoBill(bill);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not generate final bill");
    } finally {
      setBusyKey(null);
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      {canManageOrders && (
        <div className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 12 }}>
            <div>
              <div style={{ fontWeight: 700, fontSize: 16 }}>
                Order-First Entry (3 Required Fields, Zero OCR)
              </div>
              <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
                Log Buyer + Quantity + Due Date in seconds; attach or auto-generate the final bill later.
              </div>
            </div>
            <button
              type="button"
              className="btn"
              onClick={() => setShowQuickForm((v) => !v)}
            >
              <Plus size={15} />
              {showQuickForm ? "Hide Form" : "Quick Order"}
            </button>
          </div>

          {showQuickForm && (
            <form onSubmit={handleCreateOrder} style={{ marginTop: 14, display: "grid", gap: 12 }}>
              <div className="form-grid">
                <label className="field">
                  1. Buyer *
                  <select
                    value={customerId || customers[0]?.id || ""}
                    onChange={(e) => setCustomerId(e.target.value)}
                    required
                  >
                    {customers.length === 0 && <option value="">Add a buyer first...</option>}
                    {customers.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name} ({c.city})
                      </option>
                    ))}
                  </select>
                </label>

                <label className="field">
                  2. Quantity (pcs) *
                  <input
                    type="number"
                    min={1}
                    value={quantity}
                    onChange={(e) => setQuantity(e.target.value)}
                    required
                  />
                </label>

                <label className="field">
                  3. Due Date *
                  <input
                    type="date"
                    value={dueDate}
                    onChange={(e) => setDueDate(e.target.value)}
                    required
                  />
                </label>

                <label className="field">
                  Unit Rate (₹)
                  <input
                    type="number"
                    min={0}
                    step="0.01"
                    value={unitPrice}
                    onChange={(e) => setUnitPrice(e.target.value)}
                  />
                </label>

                <label className="field">
                  Advance Paid (₹)
                  <input
                    type="number"
                    min={0}
                    step="0.01"
                    placeholder="Optional"
                    value={advanceInr}
                    onChange={(e) => setAdvanceInr(e.target.value)}
                  />
                </label>

                <label className="field">
                  Style / Color / GSM
                  <div style={{ display: "flex", gap: 6 }}>
                    <input
                      aria-label="Style"
                      value={styleName}
                      onChange={(e) => setStyleName(e.target.value)}
                    />
                    <input
                      aria-label="Color"
                      style={{ width: 95 }}
                      value={color}
                      onChange={(e) => setColor(e.target.value)}
                    />
                    <input
                      aria-label="GSM"
                      type="number"
                      style={{ width: 70 }}
                      value={fabricGsm}
                      onChange={(e) => setFabricGsm(e.target.value)}
                    />
                  </div>
                </label>
              </div>

              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
                <label style={{ display: "inline-flex", alignItems: "center", gap: 7, fontSize: 13, fontWeight: 600 }}>
                  <input
                    type="checkbox"
                    style={{ width: 16, height: 16 }}
                    checked={isRush}
                    onChange={(e) => setIsRush(e.target.checked)}
                  />
                  Flag as Rush / Priority Export Order
                </label>

                <button
                  type="submit"
                  className="btn btn-primary"
                  disabled={busyKey === "create-order" || customers.length === 0}
                >
                  <Zap size={15} />
                  {busyKey === "create-order" ? "Saving..." : "+ Create Quick Order"}
                </button>
              </div>
            </form>
          )}
        </div>
      )}

      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 10 }}>
        <div style={{ fontWeight: 700, fontSize: 16 }}>
          Active Floor Orders ({visibleOrders.length})
        </div>
        <button
          type="button"
          className={`btn ${rushOnly ? "btn-amber" : ""}`}
          onClick={() => setRushOnly((v) => !v)}
        >
          <Flame size={15} />
          {rushOnly ? "Showing Rush Only" : "Filter Rush Orders"}
        </button>
      </div>

      {visibleOrders.length === 0 && (
        <div className="card" style={{ color: "var(--text-muted)" }}>
          No orders yet. Add a buyer and create your first 3-field order above.
        </div>
      )}

      {visibleOrders.map((order) => (
        <div key={order.id} className="card">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: 12 }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
                <span style={{ fontWeight: 700, fontSize: 17 }}>{order.order_code}</span>
                <span style={{ fontWeight: 600 }}>{order.customer_name}</span>
                <span className="badge badge-indigo">{order.status.replace("_", " ")}</span>
                {order.is_rush && <span className="badge badge-amber">RUSH</span>}
                {order.bill_number && <span className="badge badge-emerald">{order.bill_number}</span>}
              </div>
              <div style={{ marginTop: 4, fontSize: 13, color: "var(--text-muted)" }}>
                {order.quantity.toLocaleString("en-IN")} pcs · {order.style_name} ({order.color}, {order.fabric_gsm} GSM) · Due{" "}
                <strong>{order.due_date}</strong>
              </div>
            </div>

            <div style={{ textAlign: "right" }}>
              <div style={{ fontSize: 13, fontWeight: 700 }}>
                Total {formatInr(order.total_amount_inr)} · Paid {formatInr(order.paid_amount_inr)}
              </div>
              <div
                style={{
                  fontSize: 13,
                  fontWeight: 700,
                  color: Number(order.balance_inr) > 0 ? "var(--rose)" : "var(--emerald)",
                }}
              >
                Balance Due: {formatInr(order.balance_inr)}
              </div>
            </div>
          </div>

          <div className="stage-strip">
            {order.stages.map((stage) => {
              const pct = Math.min(100, Math.round((stage.completed_qty / stage.target_qty) * 100));
              const canTapStage =
                canManageOrders ||
                (user.role === "stage_lead" && (!user.assigned_stage || user.assigned_stage === stage.stage_name));
              const tapping = busyKey === `tap-${order.id}-${stage.stage_name}`;
              return (
                <div key={stage.id} className="stage-box">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <strong style={{ fontSize: 13 }}>{STAGE_LABELS[stage.stage_name]}</strong>
                    <span className={`badge ${stage.status === "done" ? "badge-emerald" : "badge-slate"}`}>
                      {stage.completed_qty}/{stage.target_qty}
                    </span>
                  </div>
                  <div className="progress-track">
                    <div className="progress-fill" style={{ width: `${pct}%` }} />
                  </div>
                  {canTapStage && stage.status !== "done" && (
                    <div style={{ display: "flex", gap: 6, marginTop: 6 }}>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={tapping}
                        onClick={() => handleStageTap(order.id, stage.stage_name, { delta_qty: 50 })}
                      >
                        +50
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm"
                        disabled={tapping}
                        onClick={() => handleStageTap(order.id, stage.stage_name, { delta_qty: 100 })}
                      >
                        +100
                      </button>
                      <button
                        type="button"
                        className="btn btn-sm btn-primary"
                        disabled={tapping}
                        onClick={() => handleStageTap(order.id, stage.stage_name, { mark_done: true })}
                      >
                        Done
                      </button>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {canManageOrders && (
            <div style={{ display: "flex", flexWrap: "wrap", gap: 8, marginTop: 12 }}>
              <button
                type="button"
                className="btn btn-sm"
                disabled={busyKey === `repeat-${order.id}`}
                onClick={() => handleRepeatOrder(order)}
              >
                <Copy size={13} />
                Repeat Last Order
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={busyKey === `rush-${order.id}`}
                onClick={() => handleToggleRush(order)}
              >
                <Flame size={13} />
                {order.is_rush ? "Clear Rush" : "Mark Rush"}
              </button>
              <button
                type="button"
                className="btn btn-sm"
                disabled={busyKey === `bill-${order.id}`}
                onClick={() => handleAutoBill(order)}
              >
                <FileText size={13} />
                Auto-Generate Bill
              </button>
            </div>
          )}
        </div>
      ))}

      {autoBill && (
        <div className="modal-backdrop" role="dialog" aria-modal="true">
          <div className="modal-card">
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
              <h3 style={{ margin: 0 }}>Auto-Generated Bill · {autoBill.bill_number}</h3>
              <span className="badge badge-teal">{autoBill.order_code}</span>
            </div>
            <p style={{ color: "var(--text-muted)", fontSize: 13, marginTop: 6 }}>
              Buyer: <strong>{autoBill.customer_name}</strong> ({autoBill.customer_city})
            </p>
            <div className="card" style={{ background: "var(--bg)", marginTop: 12 }}>
              <div>
                {autoBill.quantity} pcs × {autoBill.style_name} ({autoBill.color}, {autoBill.fabric_gsm} GSM)
              </div>
              <div style={{ marginTop: 8, display: "grid", gap: 4, fontSize: 14 }}>
                <div>Unit Rate: {formatInr(autoBill.unit_price_inr)}</div>
                <div>Total Billed: <strong>{formatInr(autoBill.total_amount_inr)}</strong></div>
                <div>Advance / Paid: {formatInr(autoBill.paid_amount_inr)}</div>
                <div style={{ color: "var(--rose)", fontWeight: 700 }}>
                  Balance Due: {formatInr(autoBill.balance_inr)}
                </div>
              </div>
            </div>
            <div style={{ display: "flex", justifyContent: "flex-end", gap: 8, marginTop: 16 }}>
              <button type="button" className="btn" onClick={() => window.print()}>
                Print Summary
              </button>
              <button type="button" className="btn btn-primary" onClick={() => setAutoBill(null)}>
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
