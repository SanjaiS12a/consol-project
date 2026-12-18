"""Typed, parameterized MCP tools backed strictly by verified PostgreSQL queries."""

import uuid
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    STAGE_SEQUENCE,
    AgentDraft,
    Customer,
    FabricStock,
    Order,
    ProductionStage,
    User,
)
from app.schemas import OrderCreate, PaymentCreate, StageTapUpdate
from app.services.audit import record_audit_log
from app.services.operations import (
    apply_stage_tap_op,
    create_order_op,
    load_order_or_404,
    record_payment_op,
    serialize_fabric,
    serialize_order,
)

MCP_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "query_today_production",
        "description": "Get live order counts and stage-by-stage completed pieces strictly from PostgreSQL.",
        "read_only": True,
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "query_delayed_orders",
        "description": "List overdue or at-risk active orders from PostgreSQL.",
        "read_only": True,
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "query_pending_dues",
        "description": "Get verified INR pending balances across all buyers and orders.",
        "read_only": True,
        "inputSchema": {
            "type": "object",
            "properties": {
                "overdue_only": {"type": "boolean", "default": False},
            },
        },
    },
    {
        "name": "query_fabric_stock",
        "description": "Check fabric stock weights, consumption, scrap, and low-stock reorder alerts.",
        "read_only": True,
        "inputSchema": {"type": "object", "properties": {}},
    },
    {
        "name": "draft_create_order",
        "description": "Prepare a 1-tap confirmed Order-First draft (Buyer + Quantity + Due Date).",
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "properties": {
                "customer_name": {"type": "string"},
                "quantity": {"type": "integer", "minimum": 1},
                "due_date": {"type": "string"},
                "color": {"type": "string"},
                "advance_amount_inr": {"type": "string"},
            },
            "required": ["quantity"],
        },
    },
    {
        "name": "draft_stage_tap",
        "description": "Prepare a 1-tap confirmed stage count update (+50, +100, Done).",
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_ref": {"type": "string"},
                "stage_name": {"type": "string", "enum": list(STAGE_SEQUENCE)},
                "delta_qty": {"type": "integer", "minimum": 0},
                "mark_done": {"type": "boolean"},
            },
            "required": ["stage_name"],
        },
    },
    {
        "name": "draft_record_payment",
        "description": "Prepare a 1-tap confirmed INR payment entry against an order.",
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_ref": {"type": "string"},
                "amount_inr": {"type": "string"},
                "payment_type": {"type": "string", "enum": ["advance", "partial", "final"]},
            },
            "required": ["amount_inr"],
        },
    },
    {
        "name": "draft_toggle_rush",
        "description": "Prepare a 1-tap confirmed rush-order priority flag update.",
        "read_only": False,
        "inputSchema": {
            "type": "object",
            "properties": {
                "order_ref": {"type": "string"},
                "is_rush": {"type": "boolean", "default": True},
            },
            "required": ["order_ref"],
        },
    },
]


def _resolve_order(db: Session, order_ref: str | None) -> Order:
    if order_ref:
        ref = order_ref.strip().upper().lstrip("#")
        if ref.isdigit():
            order = db.get(Order, int(ref))
            if order is not None:
                return load_order_or_404(db, order.id)
        code = ref if ref.startswith("ORD-") else f"ORD-{int(ref):04d}" if ref.isdigit() else ref
        order = db.scalar(select(Order).where(Order.order_code == code))
        if order is not None:
            return load_order_or_404(db, order.id)

    latest = db.scalar(
        select(Order).where(Order.status.in_(["pending", "in_production"])).order_by(Order.id.desc())
    )
    if latest is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No matching active order found.")
    return load_order_or_404(db, latest.id)


def _resolve_customer(db: Session, customer_name: str | None) -> Customer:
    if customer_name:
        needle = customer_name.strip().lower()
        all_custs = db.scalars(select(Customer).order_by(Customer.id)).all()
        for cust in all_custs:
            if needle in cust.name.lower() or needle in cust.city.lower():
                return cust
    first = db.scalar(select(Customer).order_by(Customer.id))
    if first is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No customers registered yet. Add a buyer first.",
        )
    return first


def query_today_production(db: Session) -> dict[str, Any]:
    orders = db.scalars(
        select(Order).options(selectinload(Order.stages)).where(Order.status != "cancelled")
    ).all()
    stage_totals: dict[str, int] = {stage: 0 for stage in STAGE_SEQUENCE}
    completed_orders = 0
    in_production = 0
    pending_orders = 0
    for order in orders:
        if order.status == "completed" or order.status == "dispatched":
            completed_orders += 1
        elif order.status == "in_production":
            in_production += 1
        else:
            pending_orders += 1
        for s in order.stages:
            stage_totals[s.stage_name] = stage_totals.get(s.stage_name, 0) + s.completed_qty

    return {
        "total_orders": len(orders),
        "completed_orders": completed_orders,
        "in_production_orders": in_production,
        "pending_orders": pending_orders,
        "stage_completed_pieces": stage_totals,
    }


def query_delayed_orders(db: Session) -> dict[str, Any]:
    today = date.today()
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.stages))
        .where(Order.status.in_(["pending", "in_production"]))
        .order_by(Order.due_date.asc())
    ).all()

    delayed: list[dict[str, Any]] = []
    upcoming_risk: list[dict[str, Any]] = []
    for order in orders:
        days_left = (order.due_date - today).days
        packing = next((s for s in order.stages if s.stage_name == "packing"), None)
        remaining_pcs = (packing.target_qty - packing.completed_qty) if packing else order.quantity
        item = {
            "order_id": order.id,
            "order_code": order.order_code,
            "customer_name": order.customer.name,
            "due_date": order.due_date.isoformat(),
            "days_left": days_left,
            "remaining_pcs": remaining_pcs,
            "is_rush": order.is_rush,
        }
        if days_left < 0:
            delayed.append(item)
        elif days_left <= 2 and remaining_pcs > 0:
            upcoming_risk.append(item)

    return {"overdue_orders": delayed, "due_soon_at_risk": upcoming_risk}


def query_pending_dues_mcp(db: Session, *, overdue_only: bool = False) -> dict[str, Any]:
    today = date.today()
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.customer), selectinload(Order.stages))
        .where(Order.status != "cancelled")
        .order_by(Order.due_date.asc())
    ).all()

    items: list[dict[str, Any]] = []
    total_balance = Decimal("0.00")
    for order in orders:
        s = serialize_order(db, order)
        if s.balance_inr <= Decimal("0.00"):
            continue
        days_past_due = max(0, (today - order.due_date).days)
        if overdue_only and days_past_due == 0:
            continue
        total_balance += s.balance_inr
        items.append(
            {
                "order_id": order.id,
                "order_code": order.order_code,
                "customer_name": order.customer.name,
                "due_date": order.due_date.isoformat(),
                "days_past_due": days_past_due,
                "balance_inr": str(s.balance_inr),
            }
        )
    return {
        "total_pending_inr": str(total_balance.quantize(Decimal("0.01"))),
        "pending_orders_count": len(items),
        "items": items,
    }


def query_fabric_stock_mcp(db: Session) -> dict[str, Any]:
    lots = db.scalars(select(FabricStock).order_by(FabricStock.id)).all()
    serialized = [serialize_fabric(lot).model_dump(mode="json") for lot in lots]
    low_stock = [x for x in serialized if x["needs_reorder"]]
    return {
        "total_lots": len(serialized),
        "reorder_alerts": len(low_stock),
        "lots": serialized,
    }


def create_write_draft(
    db: Session,
    *,
    actor: User,
    tool_name: str,
    arguments: dict[str, Any],
) -> AgentDraft:
    if tool_name in ("draft_create_order", "draft_record_payment", "draft_toggle_rush") and actor.role not in (
        "owner",
        "manager",
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Role '{actor.role}' cannot execute '{tool_name}'.",
        )

    draft_id = str(uuid.uuid4())
    payload: dict[str, Any]
    summary_en: str
    summary_ta: str

    if tool_name == "draft_create_order":
        customer = _resolve_customer(db, arguments.get("customer_name"))
        qty = int(arguments["quantity"])
        due = arguments.get("due_date") or (date.today() + timedelta(days=7)).isoformat()
        color = str(arguments.get("color") or "Black")
        adv = arguments.get("advance_amount_inr")
        payload = {
            "customer_id": customer.id,
            "quantity": qty,
            "due_date": due,
            "color": color,
            "unit_price_inr": str(arguments.get("unit_price_inr") or "250.00"),
            **({"advance_amount_inr": str(adv)} if adv else {}),
        }
        summary_en = f"Create order for {customer.name}: {qty} pcs ({color}), due {due}"
        summary_ta = f"{customer.name} நிறுவனத்திற்கு {qty} துணிகள் ({color}) ஆர்டர் உருவாக்கவா? (கெடு: {due})"

    elif tool_name == "draft_stage_tap":
        order = _resolve_order(db, arguments.get("order_ref"))
        stage_name = str(arguments["stage_name"])
        delta_qty = int(arguments.get("delta_qty") or 0)
        mark_done = bool(arguments.get("mark_done", False))
        if delta_qty == 0 and not mark_done:
            delta_qty = 50
        payload = {
            "order_id": order.id,
            "order_code": order.order_code,
            "stage_name": stage_name,
            "delta_qty": delta_qty,
            "mark_done": mark_done,
        }
        action_txt = "mark Done" if mark_done else f"add +{delta_qty} pcs"
        summary_en = f"Update {order.order_code} ({stage_name}): {action_txt}"
        summary_ta = f"{order.order_code} ({stage_name}) நிலையில் {action_txt} சேர்க்கவா?"

    elif tool_name == "draft_record_payment":
        order = _resolve_order(db, arguments.get("order_ref"))
        amount = Decimal(str(arguments["amount_inr"])).quantize(Decimal("0.01"))
        pay_type = str(arguments.get("payment_type") or "partial")
        payload = {
            "order_id": order.id,
            "order_code": order.order_code,
            "amount_inr": str(amount),
            "payment_type": pay_type,
        }
        summary_en = f"Record ₹{amount} ({pay_type}) payment for {order.order_code}"
        summary_ta = f"{order.order_code} ஆர்டருக்கு ₹{amount} ({pay_type}) கட்டணம் பதிவு செய்யவா?"

    elif tool_name == "draft_toggle_rush":
        order = _resolve_order(db, arguments.get("order_ref"))
        is_rush = bool(arguments.get("is_rush", True))
        payload = {"order_id": order.id, "order_code": order.order_code, "is_rush": is_rush}
        summary_en = f"{'Mark' if is_rush else 'Clear'} rush priority on {order.order_code}"
        summary_ta = f"{order.order_code} ஆர்டரை அவசர ஆர்டராக ({'ஆம்' if is_rush else 'இல்லை'}) மாற்றவா?"

    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"Unknown write tool '{tool_name}'.")

    draft = AgentDraft(
        draft_id=draft_id,
        user_id=actor.id,
        tool_name=tool_name,
        payload=payload,
        summary_en=summary_en,
        summary_ta=summary_ta,
        status="pending",
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)
    return draft


def confirm_write_draft(db: Session, *, draft_id: str, actor: User, approve: bool) -> dict[str, Any]:
    draft = db.get(AgentDraft, draft_id)
    if draft is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Confirmation draft not found.")
    if draft.user_id != actor.id and actor.role != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot confirm another user's draft.")
    if draft.status != "pending":
        return {"draft_id": draft.draft_id, "status": draft.status, "result": None}

    if not approve:
        draft.status = "cancelled"
        record_audit_log(
            db,
            user_id=actor.id,
            action="agent_draft_cancelled",
            entity_type="agent_draft",
            details={"draft_id": draft.draft_id, "tool_name": draft.tool_name},
        )
        db.commit()
        return {"draft_id": draft.draft_id, "status": "cancelled", "result": None}

    data = dict(draft.payload)
    if draft.tool_name == "draft_create_order":
        out, _ = create_order_op(
            db,
            payload=OrderCreate.model_validate({**data, "client_event_id": draft.draft_id}),
            actor=actor,
        )
        result = out.model_dump(mode="json")
    elif draft.tool_name == "draft_stage_tap":
        out, _ = apply_stage_tap_op(
            db,
            order_id=int(data["order_id"]),
            stage_name=str(data["stage_name"]),
            payload=StageTapUpdate(
                delta_qty=int(data.get("delta_qty", 0)),
                mark_done=bool(data.get("mark_done", False)),
                client_event_id=draft.draft_id,
            ),
            actor=actor,
        )
        result = out.model_dump(mode="json")
    elif draft.tool_name == "draft_record_payment":
        out, _ = record_payment_op(
            db,
            payload=PaymentCreate(
                order_id=int(data["order_id"]),
                amount_inr=Decimal(str(data["amount_inr"])),
                payment_type=str(data.get("payment_type", "partial")),
                client_event_id=draft.draft_id,
            ),
            actor=actor,
        )
        result = out.model_dump(mode="json")
    elif draft.tool_name == "draft_toggle_rush":
        order = load_order_or_404(db, int(data["order_id"]))
        order.is_rush = bool(data["is_rush"])
        record_audit_log(
            db,
            user_id=actor.id,
            action="order_rush_updated_via_agent",
            entity_type="order",
            entity_id=order.id,
            client_event_id=draft.draft_id,
            details={"is_rush": order.is_rush},
        )
        db.commit()
        result = serialize_order(db, load_order_or_404(db, order.id)).model_dump(mode="json")
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsupported draft tool.")

    draft.status = "confirmed"
    db.commit()
    return {"draft_id": draft.draft_id, "status": "confirmed", "result": result}


def call_mcp_tool(
    db: Session,
    *,
    tool_name: str,
    arguments: dict[str, Any],
    actor: User,
) -> dict[str, Any]:
    """Execute a registered MCP read tool or return a confirmation-gated write draft."""
    if tool_name == "query_today_production":
        return {"requires_confirmation": False, "data": query_today_production(db)}
    if tool_name == "query_delayed_orders":
        return {"requires_confirmation": False, "data": query_delayed_orders(db)}
    if tool_name == "query_pending_dues":
        return {
            "requires_confirmation": False,
            "data": query_pending_dues_mcp(db, overdue_only=bool(arguments.get("overdue_only", False))),
        }
    if tool_name == "query_fabric_stock":
        return {"requires_confirmation": False, "data": query_fabric_stock_mcp(db)}

    draft = create_write_draft(db, actor=actor, tool_name=tool_name, arguments=arguments)
    return {
        "requires_confirmation": True,
        "draft_id": draft.draft_id,
        "tool_name": draft.tool_name,
        "summary_en": draft.summary_en,
        "summary_ta": draft.summary_ta,
        "payload": draft.payload,
    }
