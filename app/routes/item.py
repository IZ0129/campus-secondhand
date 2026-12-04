"""商品路由：浏览、搜索、发布、编辑、留言、下单入口、举报入口。"""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..models.category import CategoryRepository
from ..models.item import ItemRepository
from ..models.order import OrderRepository
from ..services import item_service, order_service, report_service
from ..utils.errors import BusinessError
from ..utils.pagination import normalize_page
from ..utils.security import login_required
from ..utils.uploads import save_images
from ..utils.validators import parse_price_to_cents

bp = Blueprint("item", __name__)

CAMPUSES = ["东校区", "西校区", "南校区", "北校区"]


def _int_arg(name: str, default: int = 0) -> int:
    try:
        return int(request.args.get(name) or default)
    except (TypeError, ValueError):
        return default


def _optional_cents(name: str) -> int | None:
    raw = (request.args.get(name) or "").strip()
    if not raw:
        return None
    try:
        return parse_price_to_cents(raw, allow_zero=True)
    except BusinessError:
        return None


@bp.route("/")
def index():
    page = normalize_page(request.args.get("page"))
    per_page = 12
    filters = {
        "keyword": (request.args.get("q") or "").strip(),
        "category_id": _int_arg("category"),
        "condition": (request.args.get("condition") or "").strip(),
        "campus": (request.args.get("campus") or "").strip(),
        "min_price": _optional_cents("min_price"),
        "max_price": _optional_cents("max_price"),
        "sort": (request.args.get("sort") or "latest").strip(),
    }
    page_obj, covers = item_service.search_items(filters, page, per_page)

    from ..models.order import OrderRepository
    from ..models.user import UserRepository
    stats = {
        "on_sale": ItemRepository.count_by_status("on_sale"),
        "users": UserRepository.count("", "", ""),
        "deals": OrderRepository.count_by_status("completed"),
    }
    browsing = bool(
        filters["keyword"] or filters["category_id"] or filters["condition"]
        or filters["min_price"] is not None or filters["max_price"] is not None
        or page > 1
    )

    return render_template(
        "item/list.html",
        page_obj=page_obj,
        covers=covers,
        filters=filters,
        categories=CategoryRepository.all_active(),
        category_counts={row["id"]: row["total"] for row in ItemRepository.count_by_category()},
        campuses=CAMPUSES,
        stats=stats,
        browsing=browsing,
        title="校园二手市场",
    )


@bp.route("/item/<int:item_id>")
def detail(item_id: int):
    data = item_service.get_detail(item_id)
    if data is None:
        abort(404)

    item = data["item"]
    user = g.get("user")
    is_owner = bool(user) and user["id"] == item["seller_id"]
    active_order = OrderRepository.find_active_by_item(item_id)

    return render_template(
        "item/detail.html",
        **data,
        is_owner=is_owner,
        active_order=active_order,
        can_buy=bool(user) and not is_owner and item["status"] == "on_sale",
        campuses=CAMPUSES,
    )


@bp.route("/item/publish", methods=["GET", "POST"])
@login_required
def publish():
    if request.method == "POST":
        as_draft = request.form.get("action") == "draft"
        try:
            paths = save_images(request.files.getlist("images"))
            item_id = item_service.create_item(
                g.user["id"], request.form, paths, as_draft=as_draft
            )
        except BusinessError as exc:
            flash(exc.message, "error")
            return render_template(
                "item/publish.html",
                categories=CategoryRepository.all_active(),
                campuses=CAMPUSES,
                form=request.form,
                mode="create",
            ), 400

        flash("草稿已保存" if as_draft else "发布成功，等待审核员审核", "success")
        return redirect(url_for("user.my_items") if as_draft else url_for("item.detail", item_id=item_id))

    return render_template(
        "item/publish.html",
        categories=CategoryRepository.all_active(),
        campuses=CAMPUSES,
        form={},
        mode="create",
    )


@bp.route("/item/<int:item_id>/edit", methods=["GET", "POST"])
@login_required
def edit(item_id: int):
    item = ItemRepository.get(item_id)
    if item is None:
        abort(404)
    if item["seller_id"] != g.user["id"]:
        abort(403)
    if request.method == "GET" and item["status"] not in item_service.EDITABLE_STATUS:
        flash("交易中或已售出的商品不能编辑", "warning")
        return redirect(url_for("item.detail", item_id=item_id))

    if request.method == "POST":
        try:
            paths = save_images(request.files.getlist("images"))
            item_service.update_item(g.user, item_id, request.form, paths)
        except BusinessError as exc:
            flash(exc.message, "error")
            return render_template(
                "item/publish.html",
                categories=CategoryRepository.all_active(),
                campuses=CAMPUSES,
                form=request.form,
                mode="edit",
                item=item,
                images=ItemRepository.list_images(item_id),
            ), 400

        flash("商品信息已更新", "success")
        return redirect(url_for("item.detail", item_id=item_id))

    return render_template(
        "item/publish.html",
        categories=CategoryRepository.all_active(),
        campuses=CAMPUSES,
        form=dict(item),
        mode="edit",
        item=item,
        images=ItemRepository.list_images(item_id),
    )


@bp.route("/item/<int:item_id>/submit", methods=["POST"])
@login_required
def submit(item_id: int):
    try:
        item_service.submit_for_review(g.user, item_id)
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("user.my_items"))
    flash("已提交审核，请等待审核结果", "success")
    return redirect(url_for("user.my_items"))


@bp.route("/item/<int:item_id>/off-shelf", methods=["POST"])
@login_required
def off_shelf(item_id: int):
    try:
        item_service.take_off_shelf(g.user, item_id)
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("user.my_items"))
    flash("商品已下架", "success")
    return redirect(url_for("user.my_items"))


@bp.route("/item/<int:item_id>/delete", methods=["POST"])
@login_required
def delete(item_id: int):
    try:
        item_service.delete_item(g.user, item_id)
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("user.my_items"))
    flash("商品已删除", "success")
    return redirect(url_for("user.my_items"))


@bp.route("/item/<int:item_id>/comment", methods=["POST"])
@login_required
def comment(item_id: int):
    from ..models.comment import CommentRepository
    from ..services import notify_service
    from ..utils.validators import require_text

    item = ItemRepository.get(item_id)
    if item is None:
        abort(404)
    try:
        content = require_text(request.form.get("content"), "留言内容", 2, 300)
        parent_id = request.form.get("parent_id")
        parent_id = int(parent_id) if parent_id else None
        CommentRepository.create(item_id, g.user["id"], content, parent_id)
        if parent_id:
            parent = CommentRepository.get(parent_id)
            if parent and parent["user_id"] != g.user["id"]:
                notify_service.comment_replied(
                    parent["user_id"], item_id, item["title"], g.user["nickname"]
                )
    except (BusinessError, ValueError) as exc:
        flash(getattr(exc, "message", "留言内容不合法"), "error")
        return redirect(url_for("item.detail", item_id=item_id))

    flash("留言已发布", "success")
    return redirect(url_for("item.detail", item_id=item_id) + "#comments")


@bp.route("/item/<int:item_id>/order", methods=["POST"])
@login_required
def place_order(item_id: int):
    try:
        _order_id, order_no = order_service.create_order(
            g.user, item_id, request.form.get("remark", "")
        )
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("item.detail", item_id=item_id))

    flash("下单成功，等待卖家确认", "success")
    return redirect(url_for("order.detail", order_no=order_no))


@bp.route("/item/<int:item_id>/report", methods=["POST"])
@login_required
def report(item_id: int):
    try:
        report_service.submit(
            g.user,
            "item",
            item_id,
            request.form.get("reason", ""),
            request.form.get("description", ""),
        )
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("item.detail", item_id=item_id))

    flash("举报已提交，审核员会尽快处理", "success")
    return redirect(url_for("item.detail", item_id=item_id))
