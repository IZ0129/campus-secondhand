"""后台路由：审核工作台（审核员+管理员）与系统管理（仅管理员）。

权限分界：
    role_required("auditor") —— 商品审核、举报处理、强制下架
    role_required("admin")   —— 用户封禁、角色调整、分类维护、审计日志
"""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..models.item import ItemRepository
from ..services import admin_service, item_service, report_service
from ..utils.errors import BusinessError
from ..utils.pagination import normalize_page
from ..utils.security import role_required

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.route("/")
@role_required("auditor")
def dashboard():
    stats = admin_service.dashboard()
    pending_items, pending_covers = admin_service.list_items("pending", "", 1, 6)
    pending_reports = report_service.list_reports("pending", "", "", 1, 6)
    return render_template(
        "admin/dashboard.html",
        stats=stats,
        pending_items=pending_items,
        pending_covers=pending_covers,
        pending_reports=pending_reports,
    )


@bp.route("/items")
@role_required("auditor")
def items():
    status = request.args.get("status")
    status = "pending" if status is None else status.strip()
    keyword = (request.args.get("q") or "").strip()
    page_obj, covers = admin_service.list_items(
        status, keyword, normalize_page(request.args.get("page")), 12
    )
    return render_template(
        "admin/items.html",
        page_obj=page_obj,
        covers=covers,
        status=status,
        keyword=keyword,
    )


@bp.route("/items/<int:item_id>/approve", methods=["POST"])
@role_required("auditor")
def approve_item(item_id: int):
    try:
        item_service.approve_item(g.user, item_id)
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("已通过审核，商品已上架", "success")
    return redirect(request.referrer or url_for("admin.items"))


@bp.route("/items/<int:item_id>/reject", methods=["POST"])
@role_required("auditor")
def reject_item(item_id: int):
    try:
        item_service.reject_item(g.user, item_id, request.form.get("reason", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("已驳回，卖家会收到通知", "success")
    return redirect(request.referrer or url_for("admin.items"))


@bp.route("/items/<int:item_id>/off-shelf", methods=["POST"])
@role_required("auditor")
def off_shelf_item(item_id: int):
    try:
        admin_service.force_off_shelf(g.user, item_id, request.form.get("reason", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("商品已强制下架", "success")
    return redirect(request.referrer or url_for("admin.items"))


@bp.route("/items/<int:item_id>/restore", methods=["POST"])
@role_required("admin")
def restore_item(item_id: int):
    try:
        admin_service.restore_item(g.user, item_id)
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("商品已恢复上架", "success")
    return redirect(request.referrer or url_for("admin.items"))


@bp.route("/reports")
@role_required("auditor")
def reports():
    status = request.args.get("status")
    status = "pending" if status is None else status.strip()
    target_type = (request.args.get("type") or "").strip()
    keyword = (request.args.get("q") or "").strip()
    page_obj = report_service.list_reports(
        status, target_type, keyword, normalize_page(request.args.get("page")), 12
    )
    return render_template(
        "admin/reports.html",
        page_obj=page_obj,
        status=status,
        target_type=target_type,
        keyword=keyword,
        reasons=report_service.COMMON_REASONS,
        target_types=report_service.TARGET_TYPES,
    )


@bp.route("/reports/<int:report_id>/handle", methods=["POST"])
@role_required("auditor")
def handle_report(report_id: int):
    decision = request.form.get("decision", "")
    try:
        report_service.handle(g.user, report_id, decision, request.form.get("note", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("举报已处理，处置结果已通知相关用户", "success")
    return redirect(request.referrer or url_for("admin.reports"))


@bp.route("/users")
@role_required("admin")
def users():
    keyword = (request.args.get("q") or "").strip()
    role = (request.args.get("role") or "").strip()
    status = (request.args.get("status") or "").strip()
    page_obj = admin_service.list_users(
        keyword, role, status, normalize_page(request.args.get("page")), 15
    )
    return render_template(
        "admin/users.html",
        page_obj=page_obj,
        keyword=keyword,
        role=role,
        status=status,
        roles=admin_service.ROLES,
    )


@bp.route("/users/<int:user_id>/ban", methods=["POST"])
@role_required("admin")
def ban_user(user_id: int):
    try:
        admin_service.ban_user(g.user, user_id, request.form.get("reason", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("账号已封禁", "success")
    return redirect(request.referrer or url_for("admin.users"))


@bp.route("/users/<int:user_id>/unban", methods=["POST"])
@role_required("admin")
def unban_user(user_id: int):
    try:
        admin_service.unban_user(g.user, user_id)
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("账号已解封", "success")
    return redirect(request.referrer or url_for("admin.users"))


@bp.route("/users/<int:user_id>/role", methods=["POST"])
@role_required("admin")
def set_role(user_id: int):
    try:
        admin_service.set_role(g.user, user_id, request.form.get("role", ""))
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("角色已调整", "success")
    return redirect(request.referrer or url_for("admin.users"))


@bp.route("/categories")
@role_required("admin")
def categories():
    return render_template("admin/categories.html", categories=admin_service.list_categories())


@bp.route("/categories/create", methods=["POST"])
@role_required("admin")
def create_category():
    try:
        admin_service.create_category(
            g.user,
            request.form.get("name", ""),
            request.form.get("icon", ""),
            request.form.get("sort_order", "0"),
        )
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("分类已新增", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/categories/<int:category_id>/update", methods=["POST"])
@role_required("admin")
def update_category(category_id: int):
    try:
        admin_service.update_category(
            g.user,
            category_id,
            request.form.get("name", ""),
            request.form.get("icon", ""),
            request.form.get("sort_order", "0"),
            request.form.get("is_active", "0"),
        )
    except BusinessError as exc:
        flash(exc.message, "error")
    else:
        flash("分类已更新", "success")
    return redirect(url_for("admin.categories"))


@bp.route("/orders")
@role_required("admin")
def orders():
    keyword = (request.args.get("q") or "").strip()
    status = (request.args.get("status") or "").strip()
    page_obj = admin_service.list_all_orders(
        keyword, status, normalize_page(request.args.get("page")), 15
    )
    return render_template(
        "admin/orders.html", page_obj=page_obj, keyword=keyword, status=status
    )


@bp.route("/logs")
@role_required("admin")
def logs():
    page_obj = admin_service.list_audit_logs(normalize_page(request.args.get("page")), 20)
    return render_template("admin/logs.html", page_obj=page_obj)
