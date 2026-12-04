"""用户中心路由：个人主页、资料、我的商品、消息、评价、举报记录。"""
from flask import (Blueprint, abort, flash, g, redirect, render_template,
                   request, url_for)

from ..models.item import ItemRepository
from ..models.notification import NotificationRepository
from ..models.user import UserRepository
from ..services import auth_service, item_service, report_service, review_service
from ..utils.errors import BusinessError
from ..utils.pagination import normalize_page
from ..utils.security import login_required

bp = Blueprint("user", __name__, url_prefix="/user")


@bp.route("/<int:user_id>")
def public_profile(user_id: int):
    user = UserRepository.get_public(user_id)
    if user is None:
        abort(404)
    page_obj, covers = item_service.list_my_items(user_id, "on_sale",
                                                  normalize_page(request.args.get("page")), 8)
    summary = review_service.rating_summary(user_id)
    return render_template(
        "user/public.html",
        profile=user,
        page_obj=page_obj,
        covers=covers,
        summary=summary,
    )


@bp.route("/profile")
@login_required
def profile():
    user = UserRepository.get_by_id(g.user["id"])
    summary = review_service.rating_summary(g.user["id"])
    return render_template("user/profile.html", profile=user, summary=summary)


@bp.route("/profile", methods=["POST"])
@login_required
def update_profile():
    form = request.form
    try:
        auth_service.update_profile(
            g.user["id"],
            form.get("nickname", ""),
            form.get("email", ""),
            form.get("phone", ""),
            form.get("campus", ""),
        )
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("user.profile"))
    flash("资料已更新", "success")
    return redirect(url_for("user.profile"))


@bp.route("/items")
@login_required
def my_items():
    status = (request.args.get("status") or "").strip()
    page_obj, covers = item_service.list_my_items(
        g.user["id"], status, normalize_page(request.args.get("page")), 8
    )
    counts = {
        key: ItemRepository.count_search(status=value, seller_id=g.user["id"])
        for key, value in {
            "all": "", "pending": "pending", "on_sale": "on_sale",
            "locked": "locked", "sold": "sold", "off_shelf": "off_shelf",
            "rejected": "rejected",
        }.items()
    }
    return render_template(
        "user/my_items.html",
        page_obj=page_obj,
        covers=covers,
        status=status,
        counts=counts,
    )


@bp.route("/messages")
@login_required
def messages():
    unread_only = request.args.get("unread") == "1"
    page_obj_items = NotificationRepository.list_paged(
        g.user["id"], (normalize_page(request.args.get("page")) - 1) * 15, 15, unread_only
    )
    total = NotificationRepository.count(g.user["id"], unread_only)
    from ..utils.pagination import Page
    page_obj = Page(items=page_obj_items, page=normalize_page(request.args.get("page")),
                    per_page=15, total=total)
    return render_template("user/messages.html", page_obj=page_obj, unread_only=unread_only)


@bp.route("/messages/<int:notice_id>/read", methods=["POST"])
@login_required
def read_message(notice_id: int):
    NotificationRepository.mark_read(notice_id, g.user["id"])
    target = request.form.get("link") or url_for("user.messages")
    if not target.startswith("/") or target.startswith("//"):
        target = url_for("user.messages")
    return redirect(target)


@bp.route("/messages/read-all", methods=["POST"])
@login_required
def read_all_messages():
    NotificationRepository.mark_all_read(g.user["id"])
    flash("已将全部消息标记为已读", "success")
    return redirect(url_for("user.messages"))


@bp.route("/reviews")
@login_required
def reviews():
    page_obj = review_service.list_reviews(g.user["id"], normalize_page(request.args.get("page")), 10)
    summary = review_service.rating_summary(g.user["id"])
    return render_template("user/reviews.html", page_obj=page_obj, summary=summary)


@bp.route("/reports")
@login_required
def reports():
    page_obj = report_service.list_my_reports(g.user["id"], normalize_page(request.args.get("page")), 10)
    return render_template("user/reports.html", page_obj=page_obj)
