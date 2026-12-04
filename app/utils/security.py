"""认证、授权与 CSRF。

设计要点：
1. 角色用等级比较，auditor 的要求对 admin 自动成立，避免重复判断。
2. 归属校验不放在装饰器里，因为不同资源的归属字段不同，统一由 service 校验。
3. CSRF token 放在 session，所有 POST 请求在 before_request 统一校验。
"""
import hmac
import secrets
from functools import wraps
from typing import Callable

from flask import abort, flash, g, redirect, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from ..db import query_one

ROLE_LEVEL = {"student": 1, "auditor": 2, "admin": 3}
ROLE_TEXT = {"student": "学生用户", "auditor": "审核员", "admin": "管理员"}


def hash_password(raw: str) -> str:
    """scrypt 加盐哈希，单向不可逆。"""
    return generate_password_hash(raw, method="scrypt")


def verify_password(raw: str, hashed: str) -> bool:
    return check_password_hash(hashed, raw)


def login_user(user_id: int) -> None:
    """登录成功后重建 session，防止会话固定攻击。"""
    session.clear()
    session["uid"] = user_id
    session["_csrf_token"] = secrets.token_hex(16)


def logout_user() -> None:
    session.clear()


def load_current_user() -> None:
    """每个请求把当前用户挂到 g.user，被封禁的账号立即失效。"""
    g.user = None
    uid = session.get("uid")
    if not uid:
        return
    row = query_one(
        "SELECT id, student_no, nickname, role, status, credit_score, avatar, campus "
        "FROM users WHERE id = ?",
        (uid,),
    )
    if row is None or row["status"] != "active":
        session.clear()
        return
    g.user = row


def login_required(view: Callable) -> Callable:
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.get("user") is None:
            flash("请先登录后再操作", "warning")
            return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
        return view(*args, **kwargs)

    return wrapper


def role_required(min_role: str) -> Callable:
    """要求至少达到 min_role 等级，未登录先跳登录。"""

    def decorator(view: Callable) -> Callable:
        @wraps(view)
        def wrapper(*args, **kwargs):
            user = g.get("user")
            if user is None:
                flash("请先登录后再操作", "warning")
                return redirect(url_for("auth.login", next=request.full_path.rstrip("?")))
            if ROLE_LEVEL.get(user["role"], 0) < ROLE_LEVEL.get(min_role, 99):
                abort(403)
            return view(*args, **kwargs)

        return wrapper

    return decorator


def csrf_token() -> str:
    """模板里通过 csrf_token() 取隐藏域值。"""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_hex(16)
        session["_csrf_token"] = token
    return token


def validate_csrf() -> None:
    """所有 POST 统一校验，失败直接 400，杜绝跨站提交。"""
    sent = request.form.get("_csrf") or request.headers.get("X-CSRF-Token", "")
    expected = session.get("_csrf_token", "")
    if not expected or not sent or not hmac.compare_digest(expected, sent):
        abort(400, description="表单已过期，请刷新页面后重新提交")
