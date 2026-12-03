import secrets
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import log_audit_event
from app.core.rbac import (
    CurrentUserContext,
    assert_student_access,
    require_permissions,
)
from app.db.base import utcnow
from app.db.session import get_db
from app.modules.iam.models import ParentStudentLink, Student
from app.modules.orders_inventory.models import (
    InventoryItem,
    Order,
    OrderItem,
    StockMovement,
    Warehouse,
)

router = APIRouter(prefix="/api/v1", tags=["Mod 19 & 20: Đặt hàng & Kho bất biến"])


class OrderLineCreate(BaseModel):
    inventory_item_id: uuid.UUID
    quantity: int = Field(..., ge=1, le=50)
    size_or_variant: str | None = Field(default=None, max_length=64)


class OrderCreate(BaseModel):
    student_id: uuid.UUID
    order_type: str = Field(default="uniform", pattern=r"^(uniform|books|supplies)$")
    notes: str | None = None
    items: list[OrderLineCreate] = Field(..., min_length=1)


class WarehouseCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=32)
    name: str = Field(..., min_length=2, max_length=200)
    warehouse_type: str = Field(
        default="uniform_books", pattern=r"^(kitchen|uniform_books|medical_supplies)$"
    )
    manager_staff_id: uuid.UUID | None = None


class InventoryItemCreate(BaseModel):
    warehouse_id: uuid.UUID
    sku: str = Field(..., min_length=2, max_length=48)
    name: str = Field(..., min_length=2, max_length=200)
    category: str = Field(
        default="uniform", pattern=r"^(uniform|books|supplies|food|medical)$"
    )
    unit: str = Field(default="chiếc", max_length=24)
    min_stock_level: int = Field(default=10, ge=0, le=100000)
    unit_price_vnd: int = Field(default=0, ge=0)
    is_orderable: bool = True


class StockMovementCreate(BaseModel):
    warehouse_id: uuid.UUID
    item_id: uuid.UUID
    movement_type: str = Field(..., pattern=r"^(in|out|adjust)$")
    quantity: int = Field(...)
    unit_cost_vnd: int = Field(default=0, ge=0)
    reason: str = Field(..., min_length=2, max_length=255)
    ref_menu_id: uuid.UUID | None = None


async def compute_item_balances(
    db: AsyncSession, item_ids: list[uuid.UUID] | None = None
) -> dict[uuid.UUID, int]:
    """Compute live stock balances dynamically from append-only StockMovement ledger."""
    delta_expr = case(
        (StockMovement.movement_type == "in", StockMovement.quantity),
        (StockMovement.movement_type == "out", -StockMovement.quantity),
        else_=StockMovement.quantity,  # adjust supports signed delta
    )
    q = select(
        StockMovement.item_id,
        func.coalesce(func.sum(delta_expr), 0),
    ).group_by(StockMovement.item_id)
    if item_ids is not None:
        if not item_ids:
            return {}
        q = q.where(StockMovement.item_id.in_(item_ids))
    rows = (await db.execute(q)).all()
    return {iid: int(bal) for iid, bal in rows}


def _serialize_order(
    o: Order,
    student_name: str | None = None,
    item_names: dict[uuid.UUID, tuple[str, str]] | None = None,
) -> dict:
    item_names = item_names or {}
    total_vnd = sum(i.quantity * i.unit_price_vnd for i in o.items)
    return {
        "id": str(o.id),
        "order_code": o.order_code,
        "student_id": str(o.student_id),
        "student_name": student_name,
        "placed_by_user_id": str(o.placed_by_user_id),
        "order_type": o.order_type,
        "status": o.status,
        "total_amount_vnd": total_vnd,
        "approved_by_user_id": str(o.approved_by_user_id) if o.approved_by_user_id else None,
        "approved_at": o.approved_at.isoformat() if o.approved_at else None,
        "notes": o.notes,
        "created_at": o.created_at.isoformat(),
        "items": [
            {
                "id": str(it.id),
                "inventory_item_id": str(it.inventory_item_id),
                "item_name": item_names.get(it.inventory_item_id, ("Vật phẩm", ""))[0],
                "sku": item_names.get(it.inventory_item_id, ("Vật phẩm", ""))[1],
                "quantity": it.quantity,
                "size_or_variant": it.size_or_variant,
                "unit_price_vnd": it.unit_price_vnd,
            }
            for it in o.items
        ],
    }


# ---------------------------------------------------------------------------
# Module 19: Đặt đồng phục, SGK, học cụ (không phát sinh công nợ Mod 17)
# ---------------------------------------------------------------------------
@router.get("/orders/catalog")
async def get_order_catalog(
    _: CurrentUserContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(InventoryItem, Warehouse)
            .join(Warehouse, Warehouse.id == InventoryItem.warehouse_id)
            .where(InventoryItem.is_orderable.is_(True))
            .order_by(InventoryItem.category.asc(), InventoryItem.name.asc())
        )
    ).all()
    balances = await compute_item_balances(db, [it.id for it, _ in rows])
    return {
        "items": [
            {
                "id": str(it.id),
                "warehouse_id": str(it.warehouse_id),
                "warehouse_name": wh.name,
                "sku": it.sku,
                "name": it.name,
                "category": it.category,
                "unit": it.unit,
                "unit_price_vnd": it.unit_price_vnd,
                "current_stock": balances.get(it.id, 0),
                "min_stock_level": it.min_stock_level,
            }
            for it, wh in rows
        ]
    }


@router.get("/orders")
async def list_orders(
    order_status: str | None = Query(default=None, alias="status"),
    student_id: uuid.UUID | None = Query(default=None),
    current_user: CurrentUserContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    q = select(Order).order_by(Order.created_at.desc())
    if not current_user.has_any_role(
        "admin_bgh", "administration", "kitchen_warehouse", "academic_affairs"
    ):
        if current_user.parent_id is not None:
            linked_ids = (
                await db.execute(
                    select(ParentStudentLink.student_id).where(
                        ParentStudentLink.parent_id == current_user.parent_id
                    )
                )
            ).scalars().all()
            if linked_ids:
                q = q.where(
                    (Order.placed_by_user_id == current_user.user_id)
                    | (Order.student_id.in_(linked_ids))
                )
            else:
                q = q.where(Order.placed_by_user_id == current_user.user_id)
        else:
            q = q.where(Order.placed_by_user_id == current_user.user_id)

    if order_status:
        q = q.where(Order.status == order_status)
    if student_id:
        q = q.where(Order.student_id == student_id)

    orders = (await db.execute(q.limit(200))).scalars().all()
    if not orders:
        return {"items": []}

    st_rows = (
        await db.execute(select(Student).where(Student.id.in_({o.student_id for o in orders})))
    ).scalars().all()
    st_names = {s.id: s.full_name for s in st_rows}

    inv_ids = {it.inventory_item_id for o in orders for it in o.items}
    inv_rows = (
        (await db.execute(select(InventoryItem).where(InventoryItem.id.in_(inv_ids)))).scalars().all()
        if inv_ids
        else []
    )
    inv_map = {inv.id: (inv.name, inv.sku) for inv in inv_rows}

    return {
        "items": [
            _serialize_order(o, st_names.get(o.student_id), inv_map) for o in orders
        ]
    }


@router.post("/orders", status_code=status.HTTP_201_CREATED)
async def create_order(
    payload: OrderCreate,
    current_user: CurrentUserContext = Depends(require_permissions("orders:create")),
    db: AsyncSession = Depends(get_db),
):
    await assert_student_access(db, current_user, payload.student_id)
    student = await db.get(Student, payload.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh.")

    req_item_ids = [line.inventory_item_id for line in payload.items]
    inv_items = (
        await db.execute(select(InventoryItem).where(InventoryItem.id.in_(req_item_ids)))
    ).scalars().all()
    inv_by_id = {it.id: it for it in inv_items}

    order_code = f"ORD-{secrets.token_hex(4).upper()}"
    order = Order(
        order_code=order_code,
        student_id=payload.student_id,
        placed_by_user_id=current_user.user_id,
        order_type=payload.order_type,
        status="pending",
        notes=payload.notes,
    )
    db.add(order)
    await db.flush()

    inv_names: dict[uuid.UUID, tuple[str, str]] = {}
    for line in payload.items:
        inv = inv_by_id.get(line.inventory_item_id)
        if not inv or not inv.is_orderable:
            raise HTTPException(
                status_code=400, detail="Sản phẩm không tồn tại hoặc chưa mở đặt hàng."
            )
        inv_names[inv.id] = (inv.name, inv.sku)
        db.add(
            OrderItem(
                order_id=order.id,
                inventory_item_id=inv.id,
                quantity=line.quantity,
                size_or_variant=line.size_or_variant,
                unit_price_vnd=inv.unit_price_vnd,
            )
        )

    await db.commit()
    await db.refresh(order)
    # Explicitly NO Mod 17 student invoice created in Đợt 3.
    return _serialize_order(order, student.full_name, inv_names)


@router.post("/orders/{order_id}/approve")
async def approve_order(
    order_id: uuid.UUID,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("orders:approve")),
    db: AsyncSession = Depends(get_db),
):
    """Duyệt đơn đặt hàng & tạo bút toán xuất kho bất biến (StockMovement out)."""
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")
    if order.status != "pending":
        raise HTTPException(status_code=400, detail="Chỉ có thể duyệt đơn đang chờ (pending).")

    item_ids = [it.inventory_item_id for it in order.items]
    inv_rows = (
        await db.execute(select(InventoryItem).where(InventoryItem.id.in_(item_ids)))
    ).scalars().all()
    inv_map = {inv.id: inv for inv in inv_rows}
    balances = await compute_item_balances(db, item_ids)

    # Aggregate total quantity requested per SKU in case multiple variant lines point to same SKU
    needed_by_item: dict[uuid.UUID, int] = {}
    for line in order.items:
        needed_by_item[line.inventory_item_id] = (
            needed_by_item.get(line.inventory_item_id, 0) + line.quantity
        )

    for iid, req_qty in needed_by_item.items():
        avail = balances.get(iid, 0)
        inv = inv_map.get(iid)
        if not inv:
            raise HTTPException(status_code=404, detail="Không tìm thấy vật tư kho của đơn.")
        if avail < req_qty:
            raise HTTPException(
                status_code=400,
                detail=f"Tồn kho '{inv.name}' không đủ (còn {avail}, cần {req_qty}).",
            )

    for line in order.items:
        inv = inv_map[line.inventory_item_id]
        db.add(
            StockMovement(
                warehouse_id=inv.warehouse_id,
                item_id=inv.id,
                movement_type="out",
                quantity=line.quantity,
                unit_cost_vnd=inv.unit_price_vnd,
                ref_order_id=order.id,
                reason=f"Xuất kho đơn {order.order_code}",
                created_by_user_id=actor.user_id,
            )
        )

    order.status = "approved"
    order.approved_by_user_id = actor.user_id
    order.approved_at = utcnow()

    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="orders.approve",
        entity_type="order",
        entity_id=order.id,
        after_data={"order_code": order.order_code, "status": "approved"},
        request=request,
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(
        order, None, {iid: (inv.name, inv.sku) for iid, inv in inv_map.items()}
    )


@router.post("/orders/{order_id}/fulfill")
async def fulfill_order(
    order_id: uuid.UUID,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("orders:approve")),
    db: AsyncSession = Depends(get_db),
):
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")
    if order.status != "approved":
        raise HTTPException(status_code=400, detail="Chỉ hoàn tất đơn đã được duyệt (approved).")

    order.status = "fulfilled"
    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="orders.fulfill",
        entity_type="order",
        entity_id=order.id,
        after_data={"order_code": order.order_code, "status": "fulfilled"},
        request=request,
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


@router.post("/orders/{order_id}/cancel")
async def cancel_order(
    order_id: uuid.UUID,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("orders:read")),
    db: AsyncSession = Depends(get_db),
):
    """Hủy đơn. Nếu đơn đã xuất kho (approved), ghi nhận bút toán hoàn kho ('in') thay vì xóa sổ."""
    order = await db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn hàng.")

    is_approver = actor.has_permission("orders:approve")
    if not is_approver:
        await assert_student_access(db, actor, order.student_id)
        if order.status != "pending":
            raise HTTPException(
                status_code=403, detail="Chỉ thủ kho/admin mới có thể hủy đơn đã duyệt."
            )

    if order.status == "fulfilled":
        raise HTTPException(status_code=400, detail="Không thể hủy đơn đã giao xong (fulfilled).")
    if order.status == "cancelled":
        return _serialize_order(order)

    prev_status = order.status
    compensated = 0
    if prev_status == "approved":
        item_ids = [it.inventory_item_id for it in order.items]
        inv_rows = (
            await db.execute(select(InventoryItem).where(InventoryItem.id.in_(item_ids)))
        ).scalars().all()
        inv_map = {inv.id: inv for inv in inv_rows}
        for line in order.items:
            inv = inv_map[line.inventory_item_id]
            db.add(
                StockMovement(
                    warehouse_id=inv.warehouse_id,
                    item_id=inv.id,
                    movement_type="in",
                    quantity=line.quantity,
                    unit_cost_vnd=inv.unit_price_vnd,
                    ref_order_id=order.id,
                    reason=f"Hoàn kho hủy đơn {order.order_code}",
                    created_by_user_id=actor.user_id,
                )
            )
            compensated += 1

    order.status = "cancelled"
    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="orders.cancel",
        entity_type="order",
        entity_id=order.id,
        before_data={"status": prev_status},
        after_data={"status": "cancelled", "compensated_movements": compensated},
        request=request,
    )
    await db.commit()
    await db.refresh(order)
    return _serialize_order(order)


# ---------------------------------------------------------------------------
# Module 20: Quản lý Đa kho (Bếp, Đồng phục/SGK, Y tế) - Sổ cái bất biến
# ---------------------------------------------------------------------------
@router.get("/inventory/warehouses")
async def list_warehouses(
    _: CurrentUserContext = Depends(require_permissions("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(Warehouse).order_by(Warehouse.code.asc()))).scalars().all()
    return {
        "items": [
            {
                "id": str(w.id),
                "code": w.code,
                "name": w.name,
                "warehouse_type": w.warehouse_type,
                "manager_staff_id": str(w.manager_staff_id) if w.manager_staff_id else None,
            }
            for w in rows
        ]
    }


@router.post("/inventory/warehouses", status_code=status.HTTP_201_CREATED)
async def create_warehouse(
    payload: WarehouseCreate,
    _: CurrentUserContext = Depends(require_permissions("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    wh = Warehouse(
        code=payload.code.strip().upper(),
        name=payload.name.strip(),
        warehouse_type=payload.warehouse_type,
        manager_staff_id=payload.manager_staff_id,
    )
    db.add(wh)
    await db.commit()
    await db.refresh(wh)
    return {
        "id": str(wh.id),
        "code": wh.code,
        "name": wh.name,
        "warehouse_type": wh.warehouse_type,
    }


@router.get("/inventory/items")
async def list_inventory_items(
    warehouse_id: uuid.UUID | None = Query(default=None),
    _: CurrentUserContext = Depends(require_permissions("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    q = (
        select(InventoryItem, Warehouse)
        .join(Warehouse, Warehouse.id == InventoryItem.warehouse_id)
        .order_by(Warehouse.code.asc(), InventoryItem.sku.asc())
    )
    if warehouse_id:
        q = q.where(InventoryItem.warehouse_id == warehouse_id)
    rows = (await db.execute(q)).all()
    balances = await compute_item_balances(db, [it.id for it, _ in rows])
    return {
        "items": [
            {
                "id": str(it.id),
                "warehouse_id": str(it.warehouse_id),
                "warehouse_code": wh.code,
                "warehouse_name": wh.name,
                "sku": it.sku,
                "name": it.name,
                "category": it.category,
                "unit": it.unit,
                "min_stock_level": it.min_stock_level,
                "unit_price_vnd": it.unit_price_vnd,
                "is_orderable": it.is_orderable,
                "current_stock": balances.get(it.id, 0),
                "is_low_stock": balances.get(it.id, 0) <= it.min_stock_level,
            }
            for it, wh in rows
        ]
    }


@router.post("/inventory/items", status_code=status.HTTP_201_CREATED)
async def create_inventory_item(
    payload: InventoryItemCreate,
    _: CurrentUserContext = Depends(require_permissions("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    wh = await db.get(Warehouse, payload.warehouse_id)
    if not wh:
        raise HTTPException(status_code=404, detail="Không tìm thấy kho hàng.")
    it = InventoryItem(
        warehouse_id=payload.warehouse_id,
        sku=payload.sku.strip().upper(),
        name=payload.name.strip(),
        category=payload.category,
        unit=payload.unit.strip(),
        min_stock_level=payload.min_stock_level,
        unit_price_vnd=payload.unit_price_vnd,
        is_orderable=payload.is_orderable,
    )
    db.add(it)
    await db.commit()
    await db.refresh(it)
    return {
        "id": str(it.id),
        "warehouse_id": str(it.warehouse_id),
        "sku": it.sku,
        "name": it.name,
        "category": it.category,
        "unit": it.unit,
        "min_stock_level": it.min_stock_level,
        "unit_price_vnd": it.unit_price_vnd,
        "is_orderable": it.is_orderable,
    }


@router.get("/inventory/movements")
async def list_stock_movements(
    item_id: uuid.UUID | None = Query(default=None),
    warehouse_id: uuid.UUID | None = Query(default=None),
    _: CurrentUserContext = Depends(require_permissions("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    q = (
        select(StockMovement, InventoryItem, Warehouse)
        .join(InventoryItem, InventoryItem.id == StockMovement.item_id)
        .join(Warehouse, Warehouse.id == StockMovement.warehouse_id)
        .order_by(StockMovement.created_at.desc())
    )
    if item_id:
        q = q.where(StockMovement.item_id == item_id)
    if warehouse_id:
        q = q.where(StockMovement.warehouse_id == warehouse_id)
    rows = (await db.execute(q.limit(300))).all()
    return {
        "items": [
            {
                "id": str(m.id),
                "warehouse_id": str(m.warehouse_id),
                "warehouse_name": wh.name,
                "item_id": str(m.item_id),
                "sku": it.sku,
                "item_name": it.name,
                "movement_type": m.movement_type,
                "quantity": m.quantity,
                "unit_cost_vnd": m.unit_cost_vnd,
                "ref_order_id": str(m.ref_order_id) if m.ref_order_id else None,
                "reason": m.reason,
                "created_at": m.created_at.isoformat(),
            }
            for m, it, wh in rows
        ]
    }


@router.post("/inventory/movements", status_code=status.HTTP_201_CREATED)
async def append_stock_movement(
    payload: StockMovementCreate,
    request: Request,
    actor: CurrentUserContext = Depends(require_permissions("inventory:write")),
    db: AsyncSession = Depends(get_db),
):
    """Chỉ cho phép GHI THÊM (append-only) vào sổ cái kho — không UPDATE/DELETE."""
    item = await db.get(InventoryItem, payload.item_id)
    if not item or item.warehouse_id != payload.warehouse_id:
        raise HTTPException(status_code=404, detail="Vật tư không thuộc kho này.")

    if payload.movement_type in ("in", "out") and payload.quantity <= 0:
        raise HTTPException(status_code=400, detail="Số lượng nhập/xuất phải lớn hơn 0.")
    if payload.movement_type == "adjust" and payload.quantity == 0:
        raise HTTPException(status_code=400, detail="Số lượng điều chỉnh phải khác 0.")

    balances = await compute_item_balances(db, [item.id])
    current_bal = balances.get(item.id, 0)
    delta = payload.quantity if payload.movement_type != "out" else -payload.quantity
    new_bal = current_bal + delta
    if new_bal < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Không đủ tồn kho cho '{item.name}' (hiện còn {current_bal}).",
        )

    mov = StockMovement(
        warehouse_id=payload.warehouse_id,
        item_id=payload.item_id,
        movement_type=payload.movement_type,
        quantity=payload.quantity,
        unit_cost_vnd=payload.unit_cost_vnd,
        ref_menu_id=payload.ref_menu_id,
        reason=payload.reason.strip(),
        created_by_user_id=actor.user_id,
    )
    db.add(mov)
    await db.flush()
    await log_audit_event(
        db,
        actor_user_id=actor.user_id,
        actor_role=",".join(actor.roles),
        action="inventory.movement_append",
        entity_type="stock_movement",
        entity_id=mov.id,
        before_data={"stock_balance": current_bal},
        after_data={
            "sku": item.sku,
            "movement_type": mov.movement_type,
            "quantity": mov.quantity,
            "new_balance": new_bal,
        },
        request=request,
    )
    await db.commit()
    await db.refresh(mov)
    return {
        "id": str(mov.id),
        "item_id": str(mov.item_id),
        "movement_type": mov.movement_type,
        "quantity": mov.quantity,
        "new_balance": new_bal,
        "reason": mov.reason,
        "created_at": mov.created_at.isoformat(),
    }


@router.get("/inventory/balances")
async def get_inventory_balances(
    _: CurrentUserContext = Depends(require_permissions("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(InventoryItem, Warehouse)
            .join(Warehouse, Warehouse.id == InventoryItem.warehouse_id)
            .order_by(Warehouse.code.asc(), InventoryItem.sku.asc())
        )
    ).all()
    balances = await compute_item_balances(db, [it.id for it, _ in rows])
    return {
        "items": [
            {
                "item_id": str(it.id),
                "warehouse_id": str(wh.id),
                "warehouse_code": wh.code,
                "warehouse_name": wh.name,
                "sku": it.sku,
                "name": it.name,
                "unit": it.unit,
                "current_stock": balances.get(it.id, 0),
                "min_stock_level": it.min_stock_level,
                "is_low_stock": balances.get(it.id, 0) <= it.min_stock_level,
            }
            for it, wh in rows
        ]
    }


@router.get("/inventory/low-stock-alerts")
async def get_low_stock_alerts(
    _: CurrentUserContext = Depends(require_permissions("inventory:read")),
    db: AsyncSession = Depends(get_db),
):
    rows = (
        await db.execute(
            select(InventoryItem, Warehouse)
            .join(Warehouse, Warehouse.id == InventoryItem.warehouse_id)
            .order_by(InventoryItem.sku.asc())
        )
    ).all()
    balances = await compute_item_balances(db, [it.id for it, _ in rows])
    alerts = []
    for it, wh in rows:
        bal = balances.get(it.id, 0)
        if bal <= it.min_stock_level:
            alerts.append(
                {
                    "item_id": str(it.id),
                    "warehouse_name": wh.name,
                    "sku": it.sku,
                    "name": it.name,
                    "unit": it.unit,
                    "current_stock": bal,
                    "min_stock_level": it.min_stock_level,
                    "deficit": max(0, it.min_stock_level - bal),
                }
            )
    return {"items": alerts}
