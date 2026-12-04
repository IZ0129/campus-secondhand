"""消息通知服务。

所有通知都由业务事件触发，service 层只负责「什么事件产生什么文案」，
不关心投递方式（当前为站内信，后续可换成邮件/短信而不影响调用方）。
"""
from ..models.notification import NotificationRepository


def push(user_id: int, type_: str, title: str, content: str = "", link: str = "") -> int:
    if not user_id:
        return 0
    return NotificationRepository.create(user_id, type_, title, content, link)


def order_created(seller_id: int, order_no: str, item_title: str, buyer_nickname: str) -> None:
    push(seller_id, "order", "收到新订单",
         f"{buyer_nickname} 对你的商品「{item_title}」下单了，请及时确认。",
         f"/order/detail/{order_no}")


def order_confirmed(buyer_id: int, order_no: str, item_title: str, seller_nickname: str) -> None:
    push(buyer_id, "order", "卖家已确认订单",
         f"{seller_nickname} 已确认「{item_title}」的订单，请按约定地点完成线下交易。",
         f"/order/detail/{order_no}")


def order_completed(order_no: str, item_title: str, buyer_id: int, seller_id: int,
                    buyer_nickname: str, seller_nickname: str) -> None:
    push(buyer_id, "order", "交易已完成",
         f"你与 {seller_nickname} 的「{item_title}」交易已完成，欢迎评价对方。",
         f"/order/detail/{order_no}")
    push(seller_id, "order", "交易已完成",
         f"你与 {buyer_nickname} 的「{item_title}」交易已完成，欢迎评价对方。",
         f"/order/detail/{order_no}")


def order_closed(user_id: int, order_no: str, item_title: str, reason_text: str) -> None:
    push(user_id, "order", "订单已关闭",
         f"「{item_title}」的订单已关闭：{reason_text}",
         f"/order/detail/{order_no}")


def item_approved(seller_id: int, item_id: int, title: str) -> None:
    push(seller_id, "audit", "商品审核通过",
         f"你发布的「{title}」已通过审核，现已上架展示。", f"/item/{item_id}")


def item_rejected(seller_id: int, item_id: int, title: str, reason: str) -> None:
    push(seller_id, "audit", "商品审核未通过",
         f"「{title}」未通过审核：{reason}。修改后可重新提交。", f"/item/{item_id}/edit")


def item_off_shelf(seller_id: int, item_id: int, title: str, reason: str) -> None:
    push(seller_id, "audit", "商品被下架",
         f"「{title}」已被管理员下架：{reason}", f"/item/{item_id}")


def comment_replied(user_id: int, item_id: int, item_title: str, replier: str) -> None:
    push(user_id, "comment", "收到新回复",
         f"{replier} 回复了你在「{item_title}」下的留言。", f"/item/{item_id}")


def report_result(reporter_id: int, accepted: bool, note: str) -> None:
    title = "举报已受理" if accepted else "举报未通过"
    push(reporter_id, "report", title, note, "/user/reports")


def report_against(target_user_id: int, content: str) -> None:
    push(target_user_id, "report", "你被举报并处理", content, "/user/messages")


def review_received(user_id: int, rating: int, nickname: str) -> None:
    push(user_id, "review", "收到新的交易评价",
         f"{nickname} 给了你 {rating} 星评价。", "/user/reviews")
