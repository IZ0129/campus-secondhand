"""举报服务：受理、处置与通知。

举报对象分三类，处置动作不同：
    item    -> 商品强制下架
    user    -> 账号封禁
    comment -> 留言隐藏
"""
from ..db import transaction
from ..models.audit import AuditRepository
from ..models.comment import CommentRepository
from ..models.item import ItemRepository
from ..models.report import ReportRepository
from ..models.user import UserRepository
from ..utils.errors import BusinessError
from ..utils.validators import optional_text, require_text
from . import notify_service

TARGET_TYPES = {"item": "商品", "user": "用户", "comment": "留言"}
COMMON_REASONS = ["虚假信息", "违禁物品", "价格欺诈", "骚扰辱骂", "涉嫌诈骗", "其他"]


def submit(reporter, target_type: str, target_id: int,
           reason: str, description: str = "") -> int:
    if target_type not in TARGET_TYPES:
        raise BusinessError("举报对象类型不正确")
    try:
        target_id = int(target_id)
    except (TypeError, ValueError) as exc:
        raise BusinessError("举报对象不存在") from exc

    reason = require_text(reason, "举报理由", 2, 30)
    description = optional_text(description, "补充说明", 300)

    if target_type == "item":
        target = ItemRepository.get(target_id)
        if target is None:
            raise BusinessError("举报的商品不存在")
        if target["seller_id"] == reporter["id"]:
            raise BusinessError("不能举报自己发布的商品")
    elif target_type == "user":
        target = UserRepository.get_by_id(target_id)
        if target is None:
            raise BusinessError("举报的用户不存在")
        if target["id"] == reporter["id"]:
            raise BusinessError("不能举报自己")
    else:
        target = CommentRepository.get(target_id)
        if target is None:
            raise BusinessError("举报的留言不存在")
        if target["user_id"] == reporter["id"]:
            raise BusinessError("不能举报自己的留言")

    if ReportRepository.find_pending(reporter["id"], target_type, target_id):
        raise BusinessError("你已举报过该对象，正在等待处理")

    return ReportRepository.create(reporter["id"], target_type, target_id, reason, description)


def handle(handler, report_id: int, decision: str, note: str) -> None:
    """审核员处理举报，decision 为 accepted（成立）或 rejected（不成立）。"""
    if decision not in {"accepted", "rejected"}:
        raise BusinessError("处理结论不正确")
    report = ReportRepository.get(report_id)
    if report is None:
        raise BusinessError("举报记录不存在")
    if report["status"] != "pending":
        raise BusinessError("该举报已处理，不能重复处理")

    note = require_text(note, "处理意见", 2, 200)
    accepted = decision == "accepted"

    with transaction():
        if not ReportRepository.handle(report_id, decision, handler["id"], note):
            raise BusinessError("举报状态已变化，请刷新后重试")
        punishment = _apply_punishment(report, note) if accepted else ""

    AuditRepository.log(
        handler["id"], "handle_report", "report", report_id,
        f"{TARGET_TYPES.get(report['target_type'], report['target_type'])}#{report['target_id']} "
        f"{'成立' if accepted else '不成立'}：{note}"
    )

    notify_service.report_result(
        report["reporter_id"], accepted,
        f"你提交的举报已{'受理' if accepted else '驳回'}。{('处置结果：' + punishment) if punishment else ''}{note}"
    )


def _apply_punishment(report, note: str) -> str:
    """执行实际处置，返回给举报人看的处置说明。"""
    target_type, target_id = report["target_type"], report["target_id"]
    if target_type == "item":
        item = ItemRepository.get(target_id)
        if item is None:
            return "商品已不存在"
        ItemRepository.set_status(target_id, "off_shelf", f"举报成立：{note}")
        notify_service.item_off_shelf(item["seller_id"], target_id, item["title"], note)
        return "商品已下架"
    if target_type == "user":
        user = UserRepository.get_by_id(target_id)
        if user is None:
            return "用户已不存在"
        if user["role"] == "admin":
            return "管理员账号不在处置范围内"
        UserRepository.set_status(target_id, "banned")
        notify_service.report_against(target_id, f"你的账号因被举报已封禁：{note}")
        return "账号已封禁"
    comment = CommentRepository.get(target_id)
    if comment is None:
        return "留言已不存在"
    CommentRepository.set_status(target_id, "hidden")
    notify_service.report_against(comment["user_id"], f"你的留言因被举报已隐藏：{note}")
    return "留言已隐藏"


def list_reports(status: str, target_type: str, keyword: str, page: int, per_page: int):
    from ..utils.pagination import Page
    offset = (page - 1) * per_page
    rows = ReportRepository.list_paged(status, target_type, keyword, offset, per_page)
    total = ReportRepository.count(status, target_type, keyword)
    return Page(items=rows, page=page, per_page=per_page, total=total)


def list_my_reports(user_id: int, page: int, per_page: int):
    from ..utils.pagination import Page
    offset = (page - 1) * per_page
    rows = ReportRepository.list_by_reporter(user_id, offset, per_page)
    total = ReportRepository.count_by_reporter(user_id)
    return Page(items=rows, page=page, per_page=per_page, total=total)
