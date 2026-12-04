"""订单路由：我的订单、订单详情、状态流转、评价。"""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..models.order import OrderRepository
from ..services import order_service, review_service
from ..utils.errors import BusinessError
from ..utils.pagination import normalize_page
from ..utils.security import login_required

bp = Blueprint("order", __name__, url_prefix="/order")

STATUS_TABS = [
    ("", "全部"),
    ("created", "待确认"),
    ("confirmed", "待交易"),
    ("completed", "已完成"),
    ("cancelled", "已取消"),
    ("rejected", "已拒绝"),
]


@bp.route("/my")
@login_required
def my_orders():
    side = request.args.get("side") or "buy"
    if side not in {"buy", "sell"}:
        side = "buy"
    status = (request.args.get("status") or "").strip()
    page_obj = order_service.list_orders(g.user["id"], side, status,
                                         normalize_page(request.args.get("page")), 10)
    return render_template(
        "order/my_orders.html",
        page_obj=page_obj,
        side=side,
        status=status,
        tabs=STATUS_TABS,
        title="我买到的" if side == "buy" else "我卖出的",
    )


@bp.route("/detail/<order_no>")
@login_required
def detail(order_no: str):
    row = OrderRepository.get_by_no(order_no)
    if row is None:
        abort(404)
    order = order_service.get_order_detail(g.user, row["id"])
    reviews = review_service.reviews_of_order(order["id"])
    can_review = (
        order["status"] == "completed"
        and g.user["id"] in {order["buyer_id"], order["seller_id"]}
        and not (order["buyer_reviewed"] if g.user["id"] == order["buyer_id"]
                 else order["seller_reviewed"])
    )
    return render_template(
        "order/detail.html",
        order=order,
        reviews=reviews,
        can_review=can_review,
        is_buyer=g.user["id"] == order["buyer_id"],
        is_seller=g.user["id"] == order["seller_id"],
    )


@bp.route("/<int:order_id>/confirm", methods=["POST"])
@login_required
def confirm(order_id: int):
    try:
        order_service.confirm_order(g.user, order_id)
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(request.referrer or url_for("order.my_orders", side="sell"))
    flash("已确认订单，请与买家约定交易地点", "success")
    return redirect(url_for("order.my_orders", side="sell"))


@bp.route("/<int:order_id>/complete", methods=["POST"])
@login_required
def complete(order_id: int):
    try:
        order_service.complete_order(g.user, order_id)
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(request.referrer or url_for("order.my_orders", side="buy"))
    flash("交易完成，别忘了评价对方", "success")
    return redirect(url_for("order.my_orders", side="buy"))


@bp.route("/<int:order_id>/cancel", methods=["POST"])
@login_required
def cancel(order_id: int):
    try:
        order_service.cancel_order(g.user, order_id, request.form.get("reason", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(request.referrer or url_for("order.my_orders", side="buy"))
    flash("订单已取消，商品已重新上架", "success")
    return redirect(url_for("order.my_orders", side="buy"))


@bp.route("/<int:order_id>/reject", methods=["POST"])
@login_required
def reject(order_id: int):
    try:
        order_service.reject_order(g.user, order_id, request.form.get("reason", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(request.referrer or url_for("order.my_orders", side="sell"))
    flash("已拒绝该订单", "success")
    return redirect(url_for("order.my_orders", side="sell"))


@bp.route("/<int:order_id>/review", methods=["POST"])
@login_required
def review(order_id: int):
    try:
        review_service.submit_review(
            g.user, order_id, request.form.get("rating"), request.form.get("content", "")
        )
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(request.referrer or url_for("order.my_orders"))

    flash("评价已提交，感谢你的反馈", "success")
    row = OrderRepository.get(order_id)
    return redirect(url_for("order.detail", order_no=row["order_no"]))
