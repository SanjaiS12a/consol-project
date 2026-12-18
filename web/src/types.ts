export type UserRole = "owner" | "manager" | "stage_lead";
export type StageName = "cutting" | "printing" | "stitching" | "finishing" | "packing";

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: UserRole;
  assigned_stage: StageName | null;
  preferred_language: "ta" | "en";
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Customer {
  id: number;
  name: string;
  city: string;
  phone: string | null;
  gst_number: string | null;
  credit_limit_inr: string;
  notes: string | null;
  created_at: string;
}

export interface CustomerCreditSummary {
  customer_id: number;
  customer_name: string;
  total_orders: number;
  total_billed_inr: string;
  total_paid_inr: string;
  pending_balance_inr: string;
  credit_limit_inr: string;
  over_credit_limit: boolean;
}

export interface ProductionStage {
  id: number;
  order_id: number;
  stage_name: StageName;
  stage_order: number;
  target_qty: number;
  completed_qty: number;
  status: "pending" | "in_progress" | "done";
  updated_by: number | null;
  updated_at: string;
}

export interface Order {
  id: number;
  order_code: string;
  customer_id: number;
  customer_name: string;
  style_name: string;
  color: string;
  fabric_gsm: number;
  size_breakdown: Record<string, number>;
  quantity: number;
  unit_price_inr: string;
  total_amount_inr: string;
  paid_amount_inr: string;
  balance_inr: string;
  due_date: string;
  status: "pending" | "in_production" | "completed" | "dispatched" | "cancelled";
  is_rush: boolean;
  bill_number: string | null;
  cloned_from_order_id: number | null;
  created_at: string;
  updated_at: string;
  stages: ProductionStage[];
}

export interface AutoBill {
  order_id: number;
  order_code: string;
  bill_number: string;
  customer_name: string;
  customer_city: string;
  style_name: string;
  color: string;
  fabric_gsm: number;
  quantity: number;
  unit_price_inr: string;
  total_amount_inr: string;
  paid_amount_inr: string;
  balance_inr: string;
  generated_at: string;
}

export interface FabricStock {
  id: number;
  fabric_type: string;
  color: string;
  gsm: number;
  available_kg: string;
  consumed_kg: string;
  scrap_kg: string;
  reorder_threshold_kg: string;
  needs_reorder: boolean;
  updated_at: string;
}

export interface Payment {
  id: number;
  order_id: number;
  customer_id: number;
  amount_inr: string;
  payment_type: "advance" | "partial" | "final";
  payment_mode: "cash" | "upi" | "bank_transfer" | "cheque";
  reference_note: string | null;
  paid_at: string;
  client_event_id: string | null;
  recorded_by: number;
}

export interface PendingDue {
  order_id: number;
  order_code: string;
  customer_id: number;
  customer_name: string;
  due_date: string;
  days_past_due: number;
  total_amount_inr: string;
  paid_amount_inr: string;
  balance_inr: string;
}

export interface AuditLog {
  id: number;
  user_id: number;
  action: string;
  entity_type: string;
  entity_id: number | null;
  client_event_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
}
