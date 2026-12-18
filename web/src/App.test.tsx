import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, expect, it, vi, beforeEach } from "vitest";
import App from "./App";
import { setStoredToken } from "./api";

describe("TextileOS Light Manager Portal", () => {
  beforeEach(() => {
    setStoredToken(null);
    vi.restoreAllMocks();
  });

  it("renders light-theme login and owner setup gate when unauthenticated", () => {
    render(<App />);
    expect(screen.getByText("TextileOS Manager Portal")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Staff Sign In" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "First-Time Owner Setup" })).toBeInTheDocument();
  });

  it("renders Order-First 3-field entry, +50/+100/Done stage taps, and INR balance for signed-in manager", async () => {
    setStoredToken("fake-jwt");
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
      const url = String(input);
      const jsonResponse = (data: unknown) =>
        new Response(JSON.stringify(data), {
          status: 200,
          headers: { "Content-Type": "application/json" },
        });

      if (url.endsWith("/auth/me")) {
        return jsonResponse({
          id: 2,
          username: "manager1",
          full_name: "Floor Manager",
          role: "manager",
          assigned_stage: null,
          preferred_language: "en",
          is_active: true,
          created_at: "2026-12-18T00:00:00Z",
        });
      }
      if (url.endsWith("/customers")) {
        return jsonResponse([
          {
            id: 1,
            name: "Kochi Apparel Hub",
            city: "Kochi",
            phone: null,
            gst_number: null,
            credit_limit_inr: "250000.00",
            notes: null,
            created_at: "2026-12-18T00:00:00Z",
          },
        ]);
      }
      if (url.endsWith("/orders")) {
        return jsonResponse([
          {
            id: 104,
            order_code: "ORD-0104",
            customer_id: 1,
            customer_name: "Kochi Apparel Hub",
            style_name: "Round-Neck T-Shirt",
            color: "Black",
            fabric_gsm: 180,
            size_breakdown: {},
            quantity: 1000,
            unit_price_inr: "300.00",
            total_amount_inr: "300000.00",
            paid_amount_inr: "100000.00",
            balance_inr: "200000.00",
            due_date: "2026-12-28",
            status: "in_production",
            is_rush: true,
            bill_number: null,
            cloned_from_order_id: null,
            created_at: "2026-12-18T00:00:00Z",
            updated_at: "2026-12-18T00:00:00Z",
            stages: [
              {
                id: 1,
                order_id: 104,
                stage_name: "cutting",
                stage_order: 1,
                target_qty: 1000,
                completed_qty: 400,
                status: "in_progress",
                updated_by: 2,
                updated_at: "2026-12-18T00:00:00Z",
              },
            ],
          },
        ]);
      }
      if (url.endsWith("/payments/pending-dues")) {
        return jsonResponse([
          {
            order_id: 104,
            order_code: "ORD-0104",
            customer_id: 1,
            customer_name: "Kochi Apparel Hub",
            due_date: "2026-12-28",
            days_past_due: 0,
            total_amount_inr: "300000.00",
            paid_amount_inr: "100000.00",
            balance_inr: "200000.00",
          },
        ]);
      }
      return jsonResponse([]);
    });

    render(<App />);

    await waitFor(() => {
      expect(screen.getByText("ORD-0104")).toBeInTheDocument();
    });

    expect(screen.getByText("Order-First Entry (3 Required Fields, Zero OCR)")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "+50" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "+100" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Done" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Repeat Last Order/i })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: /Buyers & ₹ Ledger/i }));
    expect(screen.getByText(/Pending ₹ Balances/i)).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalled();
  });
});
