"""认证路由：登录、注册、退出、资料与密码。"""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from ..services import auth_service
from ..utils.errors import BusinessError
from ..utils.security import login_required, login_user, logout_user

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _safe_next(target: str | None) -> str | None:
    """只允许站内相对路径，防止 open redirect。"""
    if not target:
        return None
    if target.startswith("/") and not target.startswith("//"):
        return target
    return None


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        student_no = (request.form.get("student_no") or "").strip()
        password = request.form.get("password") or ""
        try:
            user = auth_service.authenticate(student_no, password)
        except BusinessError as exc:
            flash(exc.message, "error")
            return render_template("auth/login.html", student_no=student_no), 400

        login_user(user["id"])
        flash(f"欢迎回来，{user['nickname']}", "success")
        return redirect(_safe_next(request.args.get("next")) or url_for("item.index"))

    if request.args.get("next"):
        flash("请先登录后再继续操作", "warning")
    return render_template("auth/login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        form = request.form
        try:
            user_id = auth_service.register(
                student_no=form.get("student_no", ""),
                nickname=form.get("nickname", ""),
                password=form.get("password", ""),
                confirm=form.get("confirm", ""),
                email=form.get("email", ""),
                phone=form.get("phone", ""),
                campus=form.get("campus", ""),
            )
        except BusinessError as exc:
            flash(exc.message, "error")
            return render_template("auth/register.html", form=form), 400

        login_user(user_id)
        flash("注册成功，欢迎加入校园二手市场", "success")
        return redirect(url_for("item.index"))

    return render_template("auth/register.html", form={})


@bp.route("/logout")
def logout():
    logout_user()
    flash("你已退出登录", "info")
    return redirect(url_for("item.index"))


@bp.route("/password", methods=["POST"])
@login_required
def change_password():
    from flask import g
    form = request.form
    try:
        auth_service.change_password(
            g.user["id"],
            form.get("old_password", ""),
            form.get("new_password", ""),
            form.get("confirm", ""),
        )
    except BusinessError as exc:
        flash(exc.message, "error")
        return redirect(url_for("user.profile"))
    flash("密码修改成功，请使用新密码登录", "success")
    logout_user()
    return redirect(url_for("auth.login"))
