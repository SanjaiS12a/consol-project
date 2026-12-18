import type {
  AuditLog,
  AutoBill,
  Customer,
  CustomerCreditSummary,
  FabricStock,
  Order,
  Payment,
  PendingDue,
  ProductionStage,
  StageName,
  TokenResponse,
  User,
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api/v1";
const TOKEN_KEY = "textileos_jwt";

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function makeEventId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `evt-${Date.now()}-${Math.random().toString(16).slice(2, 10)}`;
}

export function formatInr(value: string | number): string {
  const num = typeof value === "string" ? Number(value) : value;
  if (!Number.isFinite(num)) return "₹0.00";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 2,
  }).format(num);
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers = new Headers(init.headers);
  if (!headers.has("Content-Type") && init.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      }
    } catch {
      // ignore non-JSON body
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

export const api = {
  login(username: string, password: string): Promise<TokenResponse> {
    return request<TokenResponse>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
  },
  bootstrapOwner(payload: {
    username: string;
    full_name: string;
    password: string;
    preferred_language: "ta" | "en";
  }): Promise<TokenResponse> {
    return request<TokenResponse>("/auth/bootstrap-owner", {
      method: "POST",
      body: JSON.stringify({ ...payload, role: "owner" }),
    });
  },
  getMe(): Promise<User> {
    return request<User>("/auth/me");
  },
  listUsers(): Promise<User[]> {
    return request<User[]>("/auth/users");
  },
  createUser(payload: {
    username: string;
    full_name: string;
    password: string;
    role: "owner" | "manager" | "stage_lead";
    assigned_stage?: StageName | null;
    preferred_language: "ta" | "en";
  }): Promise<User> {
    return request<User>("/auth/users", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  listCustomers(): Promise<Customer[]> {
    return request<Customer[]>("/customers");
  },
  createCustomer(payload: {
    name: string;
    city: string;
    phone?: string;
    credit_limit_inr?: string;
  }): Promise<Customer> {
    return request<Customer>("/customers", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  getCreditSummary(customerId: number): Promise<CustomerCreditSummary> {
    return request<CustomerCreditSummary>(`/customers/${customerId}/credit-summary`);
  },
  listOrders(rushOnly = false): Promise<Order[]> {
    const query = rushOnly ? "?rush_only=true" : "";
    return request<Order[]>(`/orders${query}`);
  },
  createOrder(payload: {
    customer_id: number;
    quantity: number;
    due_date: string;
    style_name?: string;
    color?: string;
    fabric_gsm?: number;
    unit_price_inr?: string;
    is_rush?: boolean;
    advance_amount_inr?: string;
    client_event_id?: string;
  }): Promise<Order> {
    return request<Order>("/orders", {
      method: "POST",
      body: JSON.stringify({ ...payload, client_event_id: payload.client_event_id ?? makeEventId() }),
    });
  },
  repeatOrder(
    orderId: number,
    payload: { due_date: string; quantity?: number; is_rush?: boolean }
  ): Promise<Order> {
    return request<Order>(`/orders/${orderId}/repeat`, {
      method: "POST",
      body: JSON.stringify({ ...payload, client_event_id: makeEventId() }),
    });
  },
  tapStage(
    orderId: number,
    stageName: StageName,
    payload: { delta_qty?: number; mark_done?: boolean }
  ): Promise<ProductionStage> {
    return request<ProductionStage>(`/orders/${orderId}/stages/${stageName}/tap`, {
      method: "POST",
      body: JSON.stringify({ ...payload, client_event_id: makeEventId() }),
    });
  },
  toggleRush(orderId: number, isRush: boolean): Promise<Order> {
    return request<Order>(`/orders/${orderId}/rush`, {
      method: "PATCH",
      body: JSON.stringify({ is_rush: isRush }),
    });
  },
  attachBill(orderId: number, billNumber: string, unitPriceInr?: string): Promise<Order> {
    return request<Order>(`/orders/${orderId}/bill`, {
      method: "PATCH",
      body: JSON.stringify({
        bill_number: billNumber,
        ...(unitPriceInr ? { unit_price_inr: unitPriceInr } : {}),
      }),
    });
  },
  autoBill(orderId: number): Promise<AutoBill> {
    return request<AutoBill>(`/orders/${orderId}/auto-bill`, { method: "POST" });
  },
  listPendingDues(): Promise<PendingDue[]> {
    return request<PendingDue[]>("/payments/pending-dues");
  },
  recordPayment(payload: {
    order_id: number;
    amount_inr: string;
    payment_type: "advance" | "partial" | "final";
    payment_mode: "cash" | "upi" | "bank_transfer" | "cheque";
    reference_note?: string;
  }): Promise<Payment> {
    return request<Payment>("/payments", {
      method: "POST",
      body: JSON.stringify({ ...payload, client_event_id: makeEventId() }),
    });
  },
  listFabric(): Promise<FabricStock[]> {
    return request<FabricStock[]>("/fabric");
  },
  createFabric(payload: {
    fabric_type: string;
    color: string;
    gsm: number;
    available_kg: string;
    reorder_threshold_kg: string;
  }): Promise<FabricStock> {
    return request<FabricStock>("/fabric", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  },
  logFabricUsage(
    fabricId: number,
    payload: { added_kg?: string; consumed_kg?: string; scrap_kg?: string }
  ): Promise<FabricStock> {
    return request<FabricStock>(`/fabric/${fabricId}/usage`, {
      method: "POST",
      body: JSON.stringify({ ...payload, client_event_id: makeEventId() }),
    });
  },
  listAuditLogs(): Promise<AuditLog[]> {
    return request<AuditLog[]>("/audit-logs?limit=40");
  },
};
