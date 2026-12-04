"""订单服务：交易流程状态机与并发控制。

订单状态机：
    created ──卖家确认──> confirmed ──买家确认收货──> completed
       │                      │
       └──买家取消──> cancelled └──买家取消──> cancelled
       └──卖家拒绝──> rejected

并发要点：
1. 下单在 BEGIN IMMEDIATE 事务内用条件更新抢占商品（on_sale -> locked），
   只有 rowcount == 1 的请求才创建订单，天然防止两人同时买到同一件。
2. 所有状态变更都带原状态作为条件，重复点击不会产生二次流转。
"""
import random
from datetime import datetime

from flask import current_app

from ..db import transaction
from ..models.item import ItemRepository
from ..models.order import OrderRepository
from ..models.user import UserRepository
from ..utils.errors import BusinessError
from ..utils.timeutil import hours_before
from ..utils.validators import optional_text
from . import item_service, notify_service

ORDER_TRANSITIONS: dict[str, set[str]] = {
    "created": {"confirmed", "cancelled", "rejected"},
    "confirmed": {"completed", "cancelled"},
    "completed": set(),
    "cancelled": set(),
    "rejected": set(),
}

MIN_CREDIT_TO_ORDER = 60


def can_transit(from_status: str, to_status: str) -> bool:
    return to_status in ORDER_TRANSITIONS.get(from_status, set())


def _gen_order_no() -> str:
    stamp = datetime.now().strftime("%Y%m%d")
    return f"SH{stamp}{random.randint(100000, 999999)}"


def create_order(buyer, item_id: int, remark: str = "") -> tuple[int, str]:
    """买家下单：锁定商品并创建订单，同一商品只能有一个有效订单。"""
    item = ItemRepository.get(item_id)
    if item is None:
        raise BusinessError("商品不存在或已下架")
    if item["status"] != "on_sale":
        raise BusinessError("该商品当前不可购买")
    if item["seller_id"] == buyer["id"]:
        raise BusinessError("不能购买自己发布的商品")
    if int(buyer["credit_score"] if "credit_score" in buyer.keys() else 100) < MIN_CREDIT_TO_ORDER:
        raise BusinessError(f"信用分低于 {MIN_CREDIT_TO_ORDER}，暂时无法下单")

    active = OrderRepository.find_active_by_item(item_id)
    if active is not None:
        raise BusinessError("该商品已有人下单，请选择其他商品")

    remark = optional_text(remark, "交易备注", 200)
    order_no = _gen_order_no()

    with transaction():
        if not item_service.lock_for_order(item_id):
            raise BusinessError("手慢了，该商品刚被他人下单")
        order_id = OrderRepository.create(
            order_no=order_no,
            item_id=item_id,
            buyer_id=buyer["id"],
            seller_id=item["seller_id"],
            amount=item["price"],
            buyer_remark=remark,
        )

    notify_service.order_created(
        item["seller_id"], order_no, item["title"], buyer["nickname"]
    )
    return order_id, order_no


def confirm_order(user, order_id: int) -> None:
    """卖家确认订单：created -> confirmed。"""
    order = OrderRepository.get(order_id)
    if order is None:
        raise BusinessError("订单不存在")
    if order["seller_id"] != user["id"]:
        raise BusinessError("只有卖家可以确认订单")
    if order["status"] != "created":
        raise BusinessError("当前订单状态不能确认")
    if not OrderRepository.confirm(order_id):
        raise BusinessError("订单状态已变化，请刷新后重试")

    notify_service.order_confirmed(
        order["buyer_id"], order["order_no"], order["item_title"], order["seller_nickname"]
    )


def complete_order(user, order_id: int) -> None:
    """买家确认收货：confirmed -> completed，商品置为已售出。"""
    order = OrderRepository.get(order_id)
    if order is None:
        raise BusinessError("订单不存在")
    if order["buyer_id"] != user["id"]:
        raise BusinessError("只有买家可以确认收货")
    if order["status"] != "confirmed":
        raise BusinessError("卖家确认后才可以确认收货")

    with transaction():
        if not OrderRepository.complete(order_id):
            raise BusinessError("订单状态已变化，请刷新后重试")
        if not item_service.mark_sold(order["item_id"]):
            raise BusinessError("商品状态异常，请联系管理员")

    # 完成一笔交易，双方信用分 +1（上限 150，由 repository 兜底）
    UserRepository.adjust_credit(order["buyer_id"], 1)
    UserRepository.adjust_credit(order["seller_id"], 1)

    notify_service.order_completed(
        order["order_no"], order["item_title"],
        order["buyer_id"], order["seller_id"],
        order["buyer_nickname"], order["seller_nickname"],
    )


def cancel_order(user, order_id: int, reason: str) -> None:
    """买家取消订单（待确认或待交易），商品回到在售状态。"""
    order = OrderRepository.get(order_id)
    if order is None:
        raise BusinessError("订单不存在")
    if order["buyer_id"] != user["id"]:
        raise BusinessError("只有买家可以取消订单")
    if not can_transit(order["status"], "cancelled"):
        raise BusinessError("当前订单状态不能取消")

    reason = optional_text(reason, "取消原因", 100) or "买家主动取消"
    with transaction():
        if not OrderRepository.close(order_id, order["status"], "cancelled", reason):
            raise BusinessError("订单状态已变化，请刷新后重试")
        item_service.release_after_order(order["item_id"])

    notify_service.order_closed(
        order["seller_id"], order["order_no"], order["item_title"], f"买家取消（{reason}）"
    )


def reject_order(user, order_id: int, reason: str) -> None:
    """卖家拒绝订单：created -> rejected，商品回到在售状态。"""
    order = OrderRepository.get(order_id)
    if order is None:
        raise BusinessError("订单不存在")
    if order["seller_id"] != user["id"]:
        raise BusinessError("只有卖家可以拒绝订单")
    if order["status"] != "created":
        raise BusinessError("只能拒绝待确认的订单")

    reason = optional_text(reason, "拒绝原因", 100) or "卖家拒绝交易"
    with transaction():
        if not OrderRepository.close(order_id, "created", "rejected", reason):
            raise BusinessError("订单状态已变化，请刷新后重试")
        item_service.release_after_order(order["item_id"])

    notify_service.order_closed(
        order["buyer_id"], order["order_no"], order["item_title"], f"卖家拒绝（{reason}）"
    )


def expire_stale_orders() -> int:
    """惰性清理：超过配置小时数仍未确认的订单自动取消并释放商品。

    不引入定时任务，在请求入口按节流间隔调用，保证演示环境零额外进程。
    """
    hours = int(current_app.config["ORDER_EXPIRE_HOURS"])
    before = hours_before(hours)
    rows = OrderRepository.list_expired(before, limit=50)
    expired = 0
    for row in rows:
        with transaction():
            if not OrderRepository.close(
                row["id"], "created", "cancelled", f"超过 {hours} 小时未确认，系统自动取消"
            ):
                continue
            item_service.release_after_order(row["item_id"])
        expired += 1
        notify_service.order_closed(
            row["buyer_id"], row["order_no"], "",
            "卖家超时未确认，系统已自动取消并释放商品"
        )
    return expired


def get_order_detail(user, order_id: int):
    """订单详情，只有买卖双方与管理员/审核员可看。"""
    order = OrderRepository.get(order_id)
    if order is None:
        return None
    if user["role"] not in {"admin", "auditor"} and user["id"] not in {
        order["buyer_id"], order["seller_id"]
    }:
        raise BusinessError("无权查看该订单")
    return order


def list_orders(user_id: int, side: str, status: str, page: int, per_page: int):
    from ..utils.pagination import Page
    offset = (page - 1) * per_page
    rows = OrderRepository.list_by_user(user_id, side, status, offset, per_page)
    total = OrderRepository.count_by_user(user_id, side, status)
    return Page(items=rows, page=page, per_page=per_page, total=total)
