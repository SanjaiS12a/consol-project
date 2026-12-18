import { useCallback, useEffect, useState } from "react";
import { ClipboardList, IndianRupee, Layers, LogOut, RefreshCw, Shield } from "lucide-react";
import { api, formatInr, getStoredToken, setStoredToken } from "./api";
import { AuthGate } from "./components/AuthGate";
import { FabricPanel } from "./components/FabricPanel";
import { LedgerPanel } from "./components/LedgerPanel";
import { OrdersPanel } from "./components/OrdersPanel";
import { TeamAuditPanel } from "./components/TeamAuditPanel";
import type { AuditLog, Customer, FabricStock, Order, PendingDue, User } from "./types";

type TabId = "orders" | "ledger" | "fabric" | "team";

export function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingSession, setCheckingSession] = useState(true);
  const [activeTab, setActiveTab] = useState<TabId>("orders");
  const [customers, setCustomers] = useState<Customer[]>([]);
  const [orders, setOrders] = useState<Order[]>([]);
  const [pendingDues, setPendingDues] = useState<PendingDue[]>([]);
  const [fabricLots, setFabricLots] = useState<FabricStock[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLog[]>([]);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const loadWorkspaceData = useCallback(async (currentUser: User) => {
    const canSeeFinancials = currentUser.role === "owner" || currentUser.role === "manager";
    const [custRes, orderRes, fabricRes, duesRes, usersRes, auditRes] = await Promise.all([
      api.listCustomers(),
      api.listOrders(),
      api.listFabric(),
      canSeeFinancials ? api.listPendingDues() : Promise.resolve([]),
      canSeeFinancials ? api.listUsers() : Promise.resolve([]),
      canSeeFinancials ? api.listAuditLogs() : Promise.resolve([]),
    ]);
    setCustomers(custRes);
    setOrders(orderRes);
    setFabricLots(fabricRes);
    setPendingDues(duesRes);
    setUsers(usersRes);
    setAuditLogs(auditRes);
  }, []);

  useEffect(() => {
    const token = getStoredToken();
    if (!token) {
      setCheckingSession(false);
      return;
    }
    api
      .getMe()
      .then(async (me) => {
        setUser(me);
        await loadWorkspaceData(me);
      })
      .catch(() => {
        setStoredToken(null);
        setUser(null);
      })
      .finally(() => setCheckingSession(false));
  }, [loadWorkspaceData]);

  async function handleAuthenticated(me: User) {
    setUser(me);
    setError(null);
    await loadWorkspaceData(me);
  }

  async function refreshAll() {
    if (!user) return;
    setError(null);
    await loadWorkspaceData(user);
  }

  function handleLogout() {
    setStoredToken(null);
    setUser(null);
    setOrders([]);
    setCustomers([]);
    setPendingDues([]);
    setFabricLots([]);
    setNotice(null);
    setError(null);
  }

  if (checkingSession) {
    return (
      <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", color: "var(--text-muted)" }}>
        Loading TextileOS Portal...
      </div>
    );
  }

  if (!user) {
    return <AuthGate onAuthenticated={handleAuthenticated} />;
  }

  const totalPendingInr = pendingDues.reduce((sum, item) => sum + Number(item.balance_inr), 0);
  const rushCount = orders.filter((o) => o.is_rush && o.status !== "completed" && o.status !== "dispatched").length;
  const reorderCount = fabricLots.filter((f) => f.needs_reorder).length;

  return (
    <div>
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">T</div>
          <div>
            <div style={{ fontWeight: 700, fontSize: 16 }}>TextileOS Manager Portal</div>
            <div style={{ fontSize: 12, color: "var(--text-muted)" }}>
              Signed in as <strong>{user.full_name}</strong> ·{" "}
              <span className="badge badge-teal">{user.role}</span>
            </div>
          </div>
        </div>

        <div style={{ display: "flex", gap: 8 }}>
          <button type="button" className="btn" onClick={() => refreshAll()}>
            <RefreshCw size={14} />
            Refresh
          </button>
          <button type="button" className="btn" onClick={handleLogout}>
            <LogOut size={14} />
            Sign Out
          </button>
        </div>
      </header>

      <main className="container">
        {notice && <div className="alert-info">{notice}</div>}
        {error && <div className="alert-error">{error}</div>}

        <div className="kpi-grid">
          <div className="card">
            <div className="kpi-label">Active Orders</div>
            <div className="kpi-value">{orders.length}</div>
          </div>
          <div className="card">
            <div className="kpi-label">Rush Priority</div>
            <div className="kpi-value" style={{ color: rushCount > 0 ? "var(--amber)" : "var(--text)" }}>
              {rushCount}
            </div>
          </div>
          <div className="card">
            <div className="kpi-label">Pending ₹ Balance</div>
            <div className="kpi-value" style={{ color: totalPendingInr > 0 ? "var(--rose)" : "var(--emerald)" }}>
              {formatInr(totalPendingInr)}
            </div>
          </div>
          <div className="card">
            <div className="kpi-label">Fabric Reorder Alerts</div>
            <div className="kpi-value" style={{ color: reorderCount > 0 ? "var(--amber)" : "var(--emerald)" }}>
              {reorderCount}
            </div>
          </div>
        </div>

        <nav className="tabs">
          <button
            type="button"
            className={`tab-btn ${activeTab === "orders" ? "active" : ""}`}
            onClick={() => setActiveTab("orders")}
          >
            <ClipboardList size={16} />
            Orders & Floor Stages
          </button>
          {(user.role === "owner" || user.role === "manager") && (
            <button
              type="button"
              className={`tab-btn ${activeTab === "ledger" ? "active" : ""}`}
              onClick={() => setActiveTab("ledger")}
            >
              <IndianRupee size={16} />
              Buyers & ₹ Ledger
            </button>
          )}
          <button
            type="button"
            className={`tab-btn ${activeTab === "fabric" ? "active" : ""}`}
            onClick={() => setActiveTab("fabric")}
          >
            <Layers size={16} />
            Fabric Inventory
          </button>
          {(user.role === "owner" || user.role === "manager") && (
            <button
              type="button"
              className={`tab-btn ${activeTab === "team" ? "active" : ""}`}
              onClick={() => setActiveTab("team")}
            >
              <Shield size={16} />
              Team & Audit
            </button>
          )}
        </nav>

        {activeTab === "orders" && (
          <OrdersPanel
            user={user}
            customers={customers}
            orders={orders}
            onRefresh={refreshAll}
            onNotice={(m) => {
              setError(null);
              setNotice(m);
            }}
            onError={(m) => {
              setNotice(null);
              setError(m);
            }}
          />
        )}
        {activeTab === "ledger" && (
          <LedgerPanel
            user={user}
            customers={customers}
            orders={orders}
            pendingDues={pendingDues}
            onRefresh={refreshAll}
            onNotice={(m) => {
              setError(null);
              setNotice(m);
            }}
            onError={(m) => {
              setNotice(null);
              setError(m);
            }}
          />
        )}
        {activeTab === "fabric" && (
          <FabricPanel
            user={user}
            fabricLots={fabricLots}
            onRefresh={refreshAll}
            onNotice={(m) => {
              setError(null);
              setNotice(m);
            }}
            onError={(m) => {
              setNotice(null);
              setError(m);
            }}
          />
        )}
        {activeTab === "team" && (
          <TeamAuditPanel
            currentUser={user}
            users={users}
            auditLogs={auditLogs}
            onRefresh={refreshAll}
            onNotice={(m) => {
              setError(null);
              setNotice(m);
            }}
            onError={(m) => {
              setNotice(null);
              setError(m);
            }}
          />
        )}
      </main>
    </div>
  );
}

export default App;
