"""Jinja2 过滤器与全局函数：把状态码翻译成中文，把分转成元。"""
from flask import g

from .security import ROLE_TEXT, csrf_token
from .timeutil import humanize

ITEM_STATUS_TEXT = {
    "draft": "草稿",
    "pending": "待审核",
    "on_sale": "在售",
    "locked": "交易中",
    "sold": "已售出",
    "off_shelf": "已下架",
    "rejected": "审核未通过",
}

ITEM_STATUS_STYLE = {
    "draft": "muted",
    "pending": "warning",
    "on_sale": "success",
    "locked": "info",
    "sold": "muted",
    "off_shelf": "muted",
    "rejected": "danger",
}

ORDER_STATUS_TEXT = {
    "created": "待卖家确认",
    "confirmed": "待线下交易",
    "completed": "已完成",
    "cancelled": "已取消",
    "rejected": "卖家已拒绝",
}

ORDER_STATUS_STYLE = {
    "created": "warning",
    "confirmed": "info",
    "completed": "success",
    "cancelled": "muted",
    "rejected": "danger",
}

REPORT_STATUS_TEXT = {"pending": "待处理", "accepted": "已受理", "rejected": "已驳回"}
REPORT_STATUS_STYLE = {"pending": "warning", "accepted": "success", "rejected": "muted"}

CONDITION_TEXT = {"new": "全新", "like_new": "几乎全新", "good": "成色良好", "fair": "有使用痕迹"}

TARGET_TYPE_TEXT = {"item": "商品", "user": "用户", "comment": "留言"}

AUDIT_ACTION_TEXT = {
    "approve_item": "审核通过商品",
    "reject_item": "驳回商品",
    "off_shelf_item": "强制下架商品",
    "handle_report": "处理举报",
    "ban_user": "封禁用户",
    "unban_user": "解封用户",
    "hide_comment": "隐藏留言",
    "create_category": "新增分类",
    "update_category": "修改分类",
}


def format_price(cents) -> str:
    """分 -> 元，去掉多余的 .00。"""
    try:
        value = int(cents)
    except (TypeError, ValueError):
        return "0"
    yuan = value / 100
    if value % 100 == 0:
        return f"{int(yuan)}"
    return f"{yuan:.2f}".rstrip("0").rstrip(".")


def format_money(cents) -> str:
    """带货币符号，用于金额展示。"""
    return f"¥{format_price(cents)}"


def discount_percent(price, original_price) -> int:
    """折扣百分比，原价缺失时返回 0。"""
    try:
        price, original_price = int(price), int(original_price)
    except (TypeError, ValueError):
        return 0
    if original_price <= 0 or price >= original_price:
        return 0
    return max(1, round(price * 100 / original_price))


def register_filters(app) -> None:
    app.jinja_env.filters["price"] = format_price
    app.jinja_env.filters["money"] = format_money
    app.jinja_env.filters["ago"] = humanize
    app.jinja_env.filters["item_status"] = lambda code: ITEM_STATUS_TEXT.get(code, code)
    app.jinja_env.filters["item_status_style"] = lambda code: ITEM_STATUS_STYLE.get(code, "muted")
    app.jinja_env.filters["order_status"] = lambda code: ORDER_STATUS_TEXT.get(code, code)
    app.jinja_env.filters["order_status_style"] = lambda code: ORDER_STATUS_STYLE.get(code, "muted")
    app.jinja_env.filters["report_status"] = lambda code: REPORT_STATUS_TEXT.get(code, code)
    app.jinja_env.filters["condition"] = lambda code: CONDITION_TEXT.get(code, code)
    app.jinja_env.filters["target_type"] = lambda code: TARGET_TYPE_TEXT.get(code, code)
    app.jinja_env.filters["discount"] = discount_percent

    app.jinja_env.globals["csrf_token"] = csrf_token
    app.jinja_env.globals["current_user"] = lambda: g.get("user")
    app.jinja_env.globals["ITEM_STATUS_TEXT"] = ITEM_STATUS_TEXT
    app.jinja_env.globals["ORDER_STATUS_TEXT"] = ORDER_STATUS_TEXT
    app.jinja_env.globals["CONDITION_TEXT"] = CONDITION_TEXT
    app.jinja_env.globals["ROLE_TEXT"] = ROLE_TEXT
    app.jinja_env.globals["AUDIT_ACTION_TEXT"] = AUDIT_ACTION_TEXT
