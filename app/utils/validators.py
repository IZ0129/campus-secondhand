"""输入校验：所有外部输入在 service 入口统一过滤。

原则：先校验类型与长度，再校验业务规则；金额只接受两位小数，转成整数分。
"""
import re
from decimal import Decimal, InvalidOperation

from .errors import BusinessError

STUDENT_NO_RE = re.compile(r"^\d{8,12}$")
PHONE_RE = re.compile(r"^1[3-9]\d{9}$")

MAX_PRICE_CENTS = 100_000_00  # 单品上限 10 万元，防止误填


def require_text(value: str | None, label: str, min_len: int = 1, max_len: int = 200) -> str:
    text = (value or "").strip()
    if len(text) < min_len:
        raise BusinessError(f"{label}不能为空", label)
    if len(text) > max_len:
        raise BusinessError(f"{label}不能超过 {max_len} 个字符", label)
    return text


def optional_text(value: str | None, label: str, max_len: int = 200) -> str:
    text = (value or "").strip()
    if len(text) > max_len:
        raise BusinessError(f"{label}不能超过 {max_len} 个字符", label)
    return text


def validate_student_no(value: str | None) -> str:
    text = (value or "").strip()
    if not STUDENT_NO_RE.match(text):
        raise BusinessError("学号应为 8~12 位数字", "学号")
    return text


def validate_password(value: str | None) -> str:
    text = value or ""
    if len(text) < 6:
        raise BusinessError("密码至少 6 位", "密码")
    if len(text) > 32:
        raise BusinessError("密码不能超过 32 位", "密码")
    if text.isdigit() or text.isalpha():
        raise BusinessError("密码需同时包含字母和数字", "密码")
    return text


def validate_phone(value: str | None) -> str:
    text = (value or "").strip()
    if text and not PHONE_RE.match(text):
        raise BusinessError("手机号格式不正确", "手机号")
    return text


def parse_price_to_cents(value: str | None, label: str = "价格", allow_zero: bool = False) -> int:
    """把用户输入的元转成分，拒绝负数与超过两位小数。"""
    text = (value or "").strip()
    if not text:
        raise BusinessError(f"{label}不能为空", label)
    try:
        amount = Decimal(text)
    except InvalidOperation as exc:
        raise BusinessError(f"{label}格式不正确", label) from exc
    if amount < 0:
        raise BusinessError(f"{label}不能为负数", label)
    if not allow_zero and amount == 0:
        raise BusinessError(f"{label}必须大于 0", label)
    if amount.as_tuple().exponent < -2:
        raise BusinessError(f"{label}最多保留两位小数", label)
    cents = int(amount * 100)
    if cents > MAX_PRICE_CENTS:
        raise BusinessError(f"{label}超出系统上限", label)
    return cents


def validate_rating(value: str | int | None) -> int:
    try:
        rating = int(value or 0)
    except (TypeError, ValueError) as exc:
        raise BusinessError("评分必须是 1~5 的整数", "评分") from exc
    if rating < 1 or rating > 5:
        raise BusinessError("评分必须是 1~5 的整数", "评分")
    return rating


def clamp_page_size(value: int, default: int = 12, maximum: int = 60) -> int:
    if value <= 0:
        return default
    return min(value, maximum)
