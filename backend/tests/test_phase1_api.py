"""Phase 1 integration tests covering RBAC, orders, stage taps, payments, and deduplication."""

from fastapi.testclient import TestClient


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _bootstrap_and_seed_users(client: TestClient) -> dict[str, str]:
    owner_resp = client.post(
        "/api/v1/auth/bootstrap-owner",
        json={
            "username": "owner1",
            "full_name": "Factory Owner",
            "password": "ownerpassword123",
            "role": "owner",
            "preferred_language": "ta",
        },
    )
    assert owner_resp.status_code == 201
    owner_token = owner_resp.json()["access_token"]

    mgr_resp = client.post(
        "/api/v1/auth/users",
        headers=_auth_header(owner_token),
        json={
            "username": "manager1",
            "full_name": "Floor Manager",
            "password": "managerpassword123",
            "role": "manager",
            "preferred_language": "en",
        },
    )
    assert mgr_resp.status_code == 201

    lead_resp = client.post(
        "/api/v1/auth/users",
        headers=_auth_header(owner_token),
        json={
            "username": "stitch_lead",
            "full_name": "Stitching Lead",
            "password": "leadpassword123",
            "role": "stage_lead",
            "assigned_stage": "stitching",
            "preferred_language": "ta",
        },
    )
    assert lead_resp.status_code == 201

    mgr_token = client.post(
        "/api/v1/auth/login",
        json={"username": "manager1", "password": "managerpassword123"},
    ).json()["access_token"]
    lead_token = client.post(
        "/api/v1/auth/login",
        json={"username": "stitch_lead", "password": "leadpassword123"},
    ).json()["access_token"]

    return {"owner": owner_token, "manager": mgr_token, "stage_lead": lead_token}


def test_rbac_and_order_first_repeat_flow(client: TestClient) -> None:
    tokens = _bootstrap_and_seed_users(client)

    # Stage lead cannot create customers or orders
    forbidden_customer = client.post(
        "/api/v1/customers",
        headers=_auth_header(tokens["stage_lead"]),
        json={"name": "Kochi Wholesale", "city": "Kochi"},
    )
    assert forbidden_customer.status_code == 403

    cust = client.post(
        "/api/v1/customers",
        headers=_auth_header(tokens["manager"]),
        json={"name": "Kochi Apparel Hub", "city": "Kochi", "credit_limit_inr": "250000.00"},
    )
    assert cust.status_code == 201
    customer_id = cust.json()["id"]

    # Order-First: create 1,000-piece order with Rs 1,00,000 advance out of Rs 3,00,000
    order_resp = client.post(
        "/api/v1/orders",
        headers=_auth_header(tokens["manager"]),
        json={
            "customer_id": customer_id,
            "quantity": 1000,
            "due_date": "2026-12-28",
            "unit_price_inr": "300.00",
            "advance_amount_inr": "100000.00",
            "client_event_id": "evt-order-1001",
        },
    )
    assert order_resp.status_code == 201
    order_data = order_resp.json()
    assert order_data["total_amount_inr"] == "300000.00"
    assert order_data["paid_amount_inr"] == "100000.00"
    assert order_data["balance_inr"] == "200000.00"
    assert len(order_data["stages"]) == 5

    # Idempotent replay of exact client_event_id returns 200 without duplicating order
    replay_resp = client.post(
        "/api/v1/orders",
        headers=_auth_header(tokens["manager"]),
        json={
            "customer_id": customer_id,
            "quantity": 1000,
            "due_date": "2026-12-28",
            "unit_price_inr": "300.00",
            "advance_amount_inr": "100000.00",
            "client_event_id": "evt-order-1001",
        },
    )
    assert replay_resp.status_code == 200
    assert replay_resp.headers["X-Idempotent-Replay"] == "true"
    assert replay_resp.json()["id"] == order_data["id"]

    # 1-tap Repeat Order
    repeat_resp = client.post(
        f"/api/v1/orders/{order_data['id']}/repeat",
        headers=_auth_header(tokens["manager"]),
        json={"due_date": "2027-01-05", "quantity": 500, "is_rush": True},
    )
    assert repeat_resp.status_code == 201
    assert repeat_resp.json()["cloned_from_order_id"] == order_data["id"]
    assert repeat_resp.json()["total_amount_inr"] == "150000.00"


def test_stage_tap_deduplication_and_stage_lead_scope(client: TestClient) -> None:
    tokens = _bootstrap_and_seed_users(client)
    customer_id = client.post(
        "/api/v1/customers",
        headers=_auth_header(tokens["manager"]),
        json={"name": "Thrissur Traders", "city": "Thrissur"},
    ).json()["id"]
    order_id = client.post(
        "/api/v1/orders",
        headers=_auth_header(tokens["manager"]),
        json={"customer_id": customer_id, "quantity": 200, "due_date": "2026-12-30"},
    ).json()["id"]

    # Stitching lead cannot tap cutting stage
    wrong_stage = client.post(
        f"/api/v1/orders/{order_id}/stages/cutting/tap",
        headers=_auth_header(tokens["stage_lead"]),
        json={"delta_qty": 50, "client_event_id": "evt-cut-1"},
    )
    assert wrong_stage.status_code == 403

    # Stitching lead taps +50 twice with the SAME client_event_id -> completed_qty stays 50
    first_tap = client.post(
        f"/api/v1/orders/{order_id}/stages/stitching/tap",
        headers=_auth_header(tokens["stage_lead"]),
        json={"delta_qty": 50, "client_event_id": "evt-stitch-50"},
    )
    assert first_tap.status_code == 200
    assert first_tap.json()["completed_qty"] == 50

    dup_tap = client.post(
        f"/api/v1/orders/{order_id}/stages/stitching/tap",
        headers=_auth_header(tokens["stage_lead"]),
        json={"delta_qty": 50, "client_event_id": "evt-stitch-50"},
    )
    assert dup_tap.status_code == 200
    assert dup_tap.headers["X-Idempotent-Replay"] == "true"
    assert dup_tap.json()["completed_qty"] == 50


def test_offline_sync_batch_and_pending_dues(client: TestClient) -> None:
    tokens = _bootstrap_and_seed_users(client)
    customer_id = client.post(
        "/api/v1/customers",
        headers=_auth_header(tokens["manager"]),
        json={"name": "Ernakulam Exports", "city": "Ernakulam"},
    ).json()["id"]
    order_id = client.post(
        "/api/v1/orders",
        headers=_auth_header(tokens["manager"]),
        json={
            "customer_id": customer_id,
            "quantity": 100,
            "due_date": "2026-12-25",
            "unit_price_inr": "250.00",
        },
    ).json()["id"]

    sync_resp = client.post(
        "/api/v1/sync/events",
        headers=_auth_header(tokens["manager"]),
        json={
            "events": [
                {
                    "client_event_id": "sync-stage-100",
                    "event_type": "stage_tap",
                    "payload": {"order_id": order_id, "stage_name": "cutting", "delta_qty": 50},
                },
                {
                    "client_event_id": "sync-stage-100",
                    "event_type": "stage_tap",
                    "payload": {"order_id": order_id, "stage_name": "cutting", "delta_qty": 50},
                },
                {
                    "client_event_id": "sync-pay-100",
                    "event_type": "record_payment",
                    "payload": {"order_id": order_id, "amount_inr": "10000.00", "payment_type": "advance"},
                },
            ]
        },
    )
    assert sync_resp.status_code == 200
    body = sync_resp.json()
    assert body["applied"] == 2
    assert body["duplicates"] == 1
    assert body["failed"] == 0

    dues = client.get("/api/v1/payments/pending-dues", headers=_auth_header(tokens["owner"])).json()
    assert len(dues) == 1
    assert dues[0]["balance_inr"] == "15000.00"

    bill = client.post(
        f"/api/v1/orders/{order_id}/auto-bill",
        headers=_auth_header(tokens["manager"]),
    )
    assert bill.status_code == 200
    assert bill.json()["balance_inr"] == "15000.00"

    audits = client.get("/api/v1/audit-logs", headers=_auth_header(tokens["owner"])).json()
    assert len(audits) >= 4


def test_fabric_stock_credit_summary_and_health(client: TestClient) -> None:
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    tokens = _bootstrap_and_seed_users(client)

    # Create fabric lot & log consumption + scrap idempotently
    lot = client.post(
        "/api/v1/fabric",
        headers=_auth_header(tokens["manager"]),
        json={
            "fabric_type": "Combed Cotton",
            "color": "Black",
            "gsm": 180,
            "available_kg": "100.00",
            "reorder_threshold_kg": "50.00",
        },
    )
    assert lot.status_code == 201
    fabric_id = lot.json()["id"]

    usage_1 = client.post(
        f"/api/v1/fabric/{fabric_id}/usage",
        headers=_auth_header(tokens["manager"]),
        json={"consumed_kg": "50.00", "scrap_kg": "5.00", "client_event_id": "evt-fab-1"},
    )
    assert usage_1.status_code == 200
    assert usage_1.json()["available_kg"] == "45.00"
    assert usage_1.json()["needs_reorder"] is True

    # Replay same client_event_id -> available_kg stays 45.00
    usage_replay = client.post(
        f"/api/v1/fabric/{fabric_id}/usage",
        headers=_auth_header(tokens["manager"]),
        json={"consumed_kg": "50.00", "scrap_kg": "5.00", "client_event_id": "evt-fab-1"},
    )
    assert usage_replay.status_code == 200
    assert usage_replay.headers["X-Idempotent-Replay"] == "true"
    assert usage_replay.json()["available_kg"] == "45.00"

    # Customer credit summary over_credit_limit check
    cust_id = client.post(
        "/api/v1/customers",
        headers=_auth_header(tokens["manager"]),
        json={"name": "Calicut Garments", "city": "Kozhikode", "credit_limit_inr": "50000.00"},
    ).json()["id"]
    order_id = client.post(
        "/api/v1/orders",
        headers=_auth_header(tokens["manager"]),
        json={
            "customer_id": cust_id,
            "quantity": 500,
            "due_date": "2026-12-29",
            "unit_price_inr": "200.00",
            "advance_amount_inr": "20000.00",
        },
    ).json()["id"]

    summary = client.get(
        f"/api/v1/customers/{cust_id}/credit-summary",
        headers=_auth_header(tokens["owner"]),
    )
    assert summary.status_code == 200
    assert summary.json()["total_billed_inr"] == "100000.00"
    assert summary.json()["total_paid_inr"] == "20000.00"
    assert summary.json()["pending_balance_inr"] == "80000.00"
    assert summary.json()["over_credit_limit"] is True

    # Attach final bill number & toggle rush
    bill_resp = client.patch(
        f"/api/v1/orders/{order_id}/bill",
        headers=_auth_header(tokens["manager"]),
        json={"bill_number": "INV-2026-88"},
    )
    assert bill_resp.status_code == 200
    assert bill_resp.json()["bill_number"] == "INV-2026-88"

    rush_resp = client.patch(
        f"/api/v1/orders/{order_id}/rush",
        headers=_auth_header(tokens["owner"]),
        json={"is_rush": True},
    )
    assert rush_resp.status_code == 200
    assert rush_resp.json()["is_rush"] is True
