import { useState, type FormEvent } from "react";
import { IndianRupee, UserPlus } from "lucide-react";
import { api, formatInr } from "../api";
import type { Customer, CustomerCreditSummary, Order, PendingDue, User } from "../types";

interface LedgerPanelProps {
  user: User;
  customers: Customer[];
  orders: Order[];
  pendingDues: PendingDue[];
  onRefresh: () => Promise<void>;
  onNotice: (msg: string) => void;
  onError: (msg: string) => void;
}

export function LedgerPanel({
  user,
  customers,
  orders,
  pendingDues,
  onRefresh,
  onNotice,
  onError,
}: LedgerPanelProps) {
  const canEdit = user.role === "owner" || user.role === "manager";
  const [name, setName] = useState("");
  const [city, setCity] = useState("Kerala");
  const [phone, setPhone] = useState("");
  const [creditLimit, setCreditLimit] = useState("250000");

  const [payOrderId, setPayOrderId] = useState<string>(orders[0]?.id ? String(orders[0].id) : "");
  const [payAmount, setPayAmount] = useState("");
  const [payType, setPayType] = useState<"advance" | "partial" | "final">("partial");
  const [payMode, setPayMode] = useState<"cash" | "upi" | "bank_transfer" | "cheque">("upi");
  const [creditSummary, setCreditSummary] = useState<CustomerCreditSummary | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleCreateCustomer(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const created = await api.createCustomer({
        name: name.trim(),
        city: city.trim() || "Kerala",
        ...(phone.trim() ? { phone: phone.trim() } : {}),
        credit_limit_inr: creditLimit || "0",
      });
      setName("");
      setPhone("");
      onNotice(`Added buyer ${created.name}`);
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not add buyer");
    } finally {
      setBusy(false);
    }
  }

  async function handleRecordPayment(e: FormEvent) {
    e.preventDefault();
    const resolvedOrderId = Number(payOrderId || orders[0]?.id);
    if (!resolvedOrderId) {
      onError("Select an order first.");
      return;
    }
    setBusy(true);
    try {
      await api.recordPayment({
        order_id: resolvedOrderId,
        amount_inr: payAmount,
        payment_type: payType,
        payment_mode: payMode,
      });
      setPayAmount("");
      onNotice("Recorded ₹ payment into verified ledger");
      await onRefresh();
    } catch (err) {
      onError(err instanceof Error ? err.message : "Payment failed");
    } finally {
      setBusy(false);
    }
  }

  async function handleInspectCredit(customerId: number) {
    try {
      const summary = await api.getCreditSummary(customerId);
      setCreditSummary(summary);
    } catch (err) {
      onError(err instanceof Error ? err.message : "Could not load credit summary");
    }
  }

  return (
    <div style={{ display: "grid", gap: 16 }}>
      {canEdit && (
        <div className="grid-2">
          <div className="card">
            <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>
              Add Wholesale Buyer
            </div>
            <form onSubmit={handleCreateCustomer} style={{ display: "grid", gap: 10 }}>
              <div className="form-grid">
                <label className="field">
                  Buyer Name *
                  <input
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Kochi Apparel Hub"
                    required
                  />
                </label>
                <label className="field">
                  City
                  <input value={city} onChange={(e) => setCity(e.target.value)} />
                </label>
                <label className="field">
                  Phone
                  <input value={phone} onChange={(e) => setPhone(e.target.value)} placeholder="+91..." />
                </label>
                <label className="field">
                  Credit Limit (₹)
                  <input
                    type="number"
                    min={0}
                    value={creditLimit}
                    onChange={(e) => setCreditLimit(e.target.value)}
                  />
                </label>
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy}>
                <UserPlus size={15} />
                Add Buyer
              </button>
            </form>
          </div>

          <div className="card">
            <div style={{ fontWeight: 700, fontSize: 15, marginBottom: 10 }}>
              Record ₹ Payment
            </div>
            <form onSubmit={handleRecordPayment} style={{ display: "grid", gap: 10 }}>
              <div className="form-grid">
                <label className="field">
                  Order *
                  <select
                    value={payOrderId || orders[0]?.id || ""}
                    onChange={(e) => setPayOrderId(e.target.value)}
                  >
                    {orders.length === 0 && <option value="">No orders available</option>}
                    {orders.map((o) => (
                      <option key={o.id} value={o.id}>
                        {o.order_code} — {o.customer_name} (Bal {formatInr(o.balance_inr)})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="field">
                  Amount (₹) *
                  <input
                    type="number"
                    min="1"
                    step="0.01"
                    value={payAmount}
                    onChange={(e) => setPayAmount(e.target.value)}
                    placeholder="50000"
                    required
                  />
                </label>
                <label className="field">
                  Payment Type
                  <select value={payType} onChange={(e) => setPayType(e.target.value as "advance" | "partial" | "final")}>
                    <option value="advance">Advance</option>
                    <option value="partial">Partial</option>
                    <option value="final">Final</option>
                  </select>
                </label>
                <label className="field">
                  Mode
                  <select value={payMode} onChange={(e) => setPayMode(e.target.value as "cash" | "upi" | "bank_transfer" | "cheque")}>
                    <option value="upi">UPI</option>
                    <option value="bank_transfer">Bank Transfer</option>
                    <option value="cash">Cash</option>
                    <option value="cheque">Cheque</option>
                  </select>
                </label>
              </div>
              <button type="submit" className="btn btn-primary" disabled={busy || orders.length === 0}>
                <IndianRupee size={15} />
                Record Payment
              </button>
            </form>
          </div>
        </div>
      )}

      <div className="card">
        <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 10 }}>
          Pending ₹ Balances & Overdue Tracking ({pendingDues.length})
        </div>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Order</th>
                <th>Buyer</th>
                <th>Due Date</th>
                <th>Overdue</th>
                <th>Total</th>
                <th>Paid</th>
                <th>Balance Due</th>
              </tr>
            </thead>
            <tbody>
              {pendingDues.length === 0 && (
                <tr>
                  <td colSpan={7} style={{ color: "var(--text-muted)" }}>
                    No pending balances right now.
                  </td>
                </tr>
              )}
              {pendingDues.map((due) => (
                <tr key={due.order_id}>
                  <td><strong>{due.order_code}</strong></td>
                  <td>{due.customer_name}</td>
                  <td>{due.due_date}</td>
                  <td>
                    {due.days_past_due > 0 ? (
                      <span className="badge badge-rose">{due.days_past_due}d overdue</span>
                    ) : (
                      <span className="badge badge-emerald">On schedule</span>
                    )}
                  </td>
                  <td>{formatInr(due.total_amount_inr)}</td>
                  <td>{formatInr(due.paid_amount_inr)}</td>
                  <td style={{ color: "var(--rose)", fontWeight: 700 }}>
                    {formatInr(due.balance_inr)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="card">
        <div style={{ fontWeight: 700, fontSize: 16, marginBottom: 10 }}>
          Registered Buyers ({customers.length})
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
          {customers.map((c) => (
            <button
              key={c.id}
              type="button"
              className="btn"
              onClick={() => handleInspectCredit(c.id)}
            >
              {c.name} · {c.city}
            </button>
          ))}
        </div>

        {creditSummary && (
          <div className="card" style={{ marginTop: 12, background: "var(--bg)" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
              <strong>{creditSummary.customer_name} ({creditSummary.total_orders} orders)</strong>
              {creditSummary.over_credit_limit ? (
                <span className="badge badge-rose">Over Credit Limit</span>
              ) : (
                <span className="badge badge-emerald">Within Credit Limit</span>
              )}
            </div>
            <div style={{ marginTop: 8, fontSize: 13 }}>
              Billed: <strong>{formatInr(creditSummary.total_billed_inr)}</strong> · Paid:{" "}
              <strong>{formatInr(creditSummary.total_paid_inr)}</strong> · Pending:{" "}
              <strong style={{ color: "var(--rose)" }}>{formatInr(creditSummary.pending_balance_inr)}</strong>{" "}
              (Limit: {formatInr(creditSummary.credit_limit_inr)})
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
