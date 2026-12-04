"""商品服务：发布、编辑、上下架、审核。

商品状态机（唯一真相源）：
    draft / rejected / off_shelf ──提交审核──> pending
    pending ──审核通过──> on_sale ──被下单──> locked ──订单完成──> sold
    pending ──审核驳回──> rejected
    on_sale ──卖家下架──> off_shelf
    locked  ──订单关闭──> on_sale
"""
from ..models.audit import AuditRepository
from ..models.category import CategoryRepository
from ..models.comment import CommentRepository
from ..models.item import ItemRepository
from ..models.user import UserRepository
from ..utils.errors import BusinessError
from ..utils.validators import (
    optional_text,
    parse_price_to_cents,
    require_text,
)

# 允许的状态流转：key 为当前状态，value 为可到达状态
ITEM_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"pending"},
    "rejected": {"pending"},
    "off_shelf": {"pending"},
    "pending": {"on_sale", "rejected"},
    "on_sale": {"locked", "off_shelf"},
    "locked": {"sold", "on_sale"},
    "sold": set(),
}

EDITABLE_STATUS = {"draft", "pending", "rejected", "off_shelf"}
CONDITIONS = {"new", "like_new", "good", "fair"}


def can_transit(from_status: str, to_status: str) -> bool:
    return to_status in ITEM_TRANSITIONS.get(from_status, set())


def _parse_payload(payload) -> dict:
    """把表单字典校验成干净的业务字段。"""
    try:
        category_id = int(payload.get("category_id") or 0)
    except (TypeError, ValueError) as exc:
        raise BusinessError("请选择商品分类", "分类") from exc

    category = CategoryRepository.get(category_id)
    if category is None or not category["is_active"]:
        raise BusinessError("请选择有效的商品分类", "分类")

    title = require_text(payload.get("title"), "商品标题", 4, 60)
    description = require_text(payload.get("description"), "商品描述", 10, 2000)
    price = parse_price_to_cents(payload.get("price"), "售价")
    original_price = parse_price_to_cents(
        payload.get("original_price"), "原价", allow_zero=True
    ) if (payload.get("original_price") or "").strip() else 0
    if original_price and original_price < price:
        raise BusinessError("原价不能低于售价", "原价")

    condition = (payload.get("condition_level") or "").strip()
    if condition not in CONDITIONS:
        raise BusinessError("请选择商品成色", "成色")

    campus = require_text(payload.get("campus"), "所在校区", 2, 30)
    trade_place = require_text(payload.get("trade_place"), "交易地点", 2, 60)

    return {
        "category_id": category_id,
        "title": title,
        "description": description,
        "price": price,
        "original_price": original_price,
        "condition_level": condition,
        "campus": campus,
        "trade_place": trade_place,
    }


def create_item(seller_id: int, payload, image_paths: list[str],
                as_draft: bool = False) -> int:
    data = _parse_payload(payload)
    if not image_paths and not as_draft:
        raise BusinessError("请至少上传一张商品图片", "图片")

    status = "draft" if as_draft else "pending"
    item_id = ItemRepository.create(seller_id=seller_id, status=status, **data)
    for index, path in enumerate(image_paths):
        ItemRepository.add_image(item_id, path, index)
    if not as_draft:
        # 通知审核员有新商品待审
        for auditor in UserRepository.list_paged("", "auditor", "active", 0, 20):
            from .notify_service import push
            push(auditor["id"], "audit", "有新的商品待审核",
                 f"商品「{data['title']}」等待审核。", "/admin/items?status=pending")
    return item_id


def update_item(user, item_id: int, payload, image_paths: list[str]) -> None:
    item = ItemRepository.get_raw(item_id)
    if item is None:
        raise BusinessError("商品不存在或已删除")
    if item["seller_id"] != user["id"]:
        raise BusinessError("只能编辑自己发布的商品")
    if item["status"] not in EDITABLE_STATUS:
        raise BusinessError("交易中或已售出的商品不能编辑")

    data = _parse_payload(payload)
    ItemRepository.update_content(item_id, **data)

    if image_paths:
        old_paths = ItemRepository.clear_images(item_id)
        for index, path in enumerate(image_paths):
            ItemRepository.add_image(item_id, path, index)
        from ..utils.uploads import delete_images
        delete_images(old_paths)


def submit_for_review(user, item_id: int) -> None:
    """把草稿/被驳回/已下架的商品重新提交审核。"""
    item = ItemRepository.get_raw(item_id)
    if item is None:
        raise BusinessError("商品不存在或已删除")
    if item["seller_id"] != user["id"]:
        raise BusinessError("只能操作自己发布的商品")
    if not can_transit(item["status"], "pending"):
        raise BusinessError(f"当前状态（{item['status']}）不能提交审核")
    if not ItemRepository.list_images(item_id):
        raise BusinessError("请先上传至少一张商品图片")
    if not ItemRepository.transition(item_id, item["status"], "pending", user["id"]):
        raise BusinessError("商品状态已变化，请刷新后重试")


def take_off_shelf(user, item_id: int) -> None:
    item = ItemRepository.get_raw(item_id)
    if item is None:
        raise BusinessError("商品不存在或已删除")
    if item["seller_id"] != user["id"]:
        raise BusinessError("只能操作自己发布的商品")
    if not can_transit(item["status"], "off_shelf"):
        raise BusinessError("只有「在售」状态的商品可以下架")
    if not ItemRepository.transition(item_id, item["status"], "off_shelf", user["id"]):
        raise BusinessError("商品状态已变化，请刷新后重试")


def delete_item(user, item_id: int) -> None:
    """软删除：已产生订单的商品不物理删除，保留交易凭证。"""
    item = ItemRepository.get_raw(item_id)
    if item is None:
        raise BusinessError("商品不存在或已删除")
    if item["seller_id"] != user["id"]:
        raise BusinessError("只能删除自己发布的商品")
    if item["status"] in {"locked", "sold"}:
        raise BusinessError("交易中或已售出的商品不能删除")
    ItemRepository.soft_delete(item_id)


def approve_item(auditor, item_id: int) -> None:
    """审核通过：pending -> on_sale，并通知卖家。"""
    item = ItemRepository.get_raw(item_id)
    if item is None:
        raise BusinessError("商品不存在或已删除")
    if item["status"] != "pending":
        raise BusinessError("该商品不在待审核状态")
    if not ItemRepository.transition(item_id, "pending", "on_sale"):
        raise BusinessError("商品状态已变化，请刷新后重试")

    AuditRepository.log(auditor["id"], "approve_item", "item", item_id, item["title"])
    from .notify_service import item_approved
    item_approved(item["seller_id"], item_id, item["title"])


def reject_item(auditor, item_id: int, reason: str) -> None:
    """审核驳回：pending -> rejected，必须填写原因。"""
    reason = require_text(reason, "驳回原因", 2, 100)
    item = ItemRepository.get_raw(item_id)
    if item is None:
        raise BusinessError("商品不存在或已删除")
    if item["status"] != "pending":
        raise BusinessError("该商品不在待审核状态")
    if not ItemRepository.transition(item_id, "pending", "rejected", reject_reason=reason):
        raise BusinessError("商品状态已变化，请刷新后重试")

    AuditRepository.log(auditor["id"], "reject_item", "item", item_id, f"{item['title']}：{reason}")
    from .notify_service import item_rejected
    item_rejected(item["seller_id"], item_id, item["title"], reason)


# ---------- 供订单服务调用的状态流转 ----------

def lock_for_order(item_id: int) -> bool:
    """下单锁定：on_sale -> locked，条件更新保证同一商品只有一个赢家。"""
    return ItemRepository.transition(item_id, "on_sale", "locked")


def release_after_order(item_id: int) -> bool:
    """订单关闭：locked -> on_sale。"""
    return ItemRepository.transition(item_id, "locked", "on_sale")


def mark_sold(item_id: int) -> bool:
    """订单完成：locked -> sold。"""
    return ItemRepository.transition(item_id, "locked", "sold")


# ---------- 查询 ----------

def get_detail(item_id: int, count_view: bool = True):
    item = ItemRepository.get(item_id)
    if item is None:
        return None
    if count_view:
        ItemRepository.incr_view(item_id)
    images = ItemRepository.list_images(item_id)
    comments = CommentRepository.list_by_item(item_id)
    seller = UserRepository.get_public(item["seller_id"])
    return {
        "item": item,
        "images": images,
        "comments": comments,
        "seller": seller,
        "comment_count": len(comments),
    }


def search_items(filters: dict, page: int, per_page: int):
    from ..utils.pagination import Page
    offset = (page - 1) * per_page
    rows = ItemRepository.search(
        keyword=filters.get("keyword", ""),
        category_id=filters.get("category_id", 0),
        condition=filters.get("condition", ""),
        campus=filters.get("campus", ""),
        min_price=filters.get("min_price"),
        max_price=filters.get("max_price"),
        sort=filters.get("sort", "latest"),
        offset=offset,
        limit=per_page,
    )
    total = ItemRepository.count_search(
        keyword=filters.get("keyword", ""),
        category_id=filters.get("category_id", 0),
        condition=filters.get("condition", ""),
        campus=filters.get("campus", ""),
        min_price=filters.get("min_price"),
        max_price=filters.get("max_price"),
    )
    covers = ItemRepository.list_images_batch([row["id"] for row in rows])
    return Page(items=rows, page=page, per_page=per_page, total=total), covers


def list_my_items(user_id: int, status: str, page: int, per_page: int):
    from ..utils.pagination import Page
    offset = (page - 1) * per_page
    rows = ItemRepository.search(status=status, seller_id=user_id, offset=offset, limit=per_page)
    total = ItemRepository.count_search(status=status, seller_id=user_id)
    covers = ItemRepository.list_images_batch([row["id"] for row in rows])
    return Page(items=rows, page=page, per_page=per_page, total=total), covers
