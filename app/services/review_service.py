"""评价服务：一单一评，评分影响对方信用分。

信用分规则：
    5 星 +2 / 4 星 +1 / 3 星 0 / 2 星 -3 / 1 星 -6
信用分区间 0~150，由 UserRepository.adjust_credit 兜底裁剪。
"""
from ..models.order import OrderRepository
from ..models.review import ReviewRepository
from ..models.user import UserRepository
from ..utils.errors import BusinessError
from ..utils.validators import optional_text, validate_rating
from . import notify_service

CREDIT_DELTA = {5: 2, 4: 1, 3: 0, 2: -3, 1: -6}


def submit_review(user, order_id: int, rating, content: str = "") -> None:
    order = OrderRepository.get(order_id)
    if order is None:
        raise BusinessError("订单不存在")
    if order["status"] != "completed":
        raise BusinessError("只有已完成的订单可以评价")
    if user["id"] not in {order["buyer_id"], order["seller_id"]}:
        raise BusinessError("只有交易双方可以评价")

    if ReviewRepository.exists(order_id, user["id"]):
        raise BusinessError("你已经评价过这笔订单")

    rating = validate_rating(rating)
    content = optional_text(content, "评价内容", 300)

    to_user_id = order["seller_id"] if user["id"] == order["buyer_id"] else order["buyer_id"]
    ReviewRepository.create(order_id, user["id"], to_user_id, rating, content)
    UserRepository.adjust_credit(to_user_id, CREDIT_DELTA.get(rating, 0))
    notify_service.review_received(to_user_id, rating, user["nickname"])


def list_reviews(user_id: int, page: int, per_page: int):
    from ..utils.pagination import Page
    offset = (page - 1) * per_page
    rows = ReviewRepository.list_by_target(user_id, offset, per_page)
    total = ReviewRepository.count_by_target(user_id)
    return Page(items=rows, page=page, per_page=per_page, total=total)


def rating_summary(user_id: int) -> dict:
    return {
        "average": ReviewRepository.average_rating(user_id),
        "total": ReviewRepository.count_by_target(user_id),
        "distribution": ReviewRepository.rating_distribution(user_id),
    }


def reviews_of_order(order_id: int):
    return ReviewRepository.get_by_order(order_id)
