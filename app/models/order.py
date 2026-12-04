"""订单数据访问。

所有状态变更都是条件更新，配合 service 层的 BEGIN IMMEDIATE 事务，
保证「同一商品不会出现两个有效订单」。
"""
from ..db import execute, execute_rowcount, query_all, query_one, query_value
from ..utils.timeutil import now_str

ORDER_BASE_SQL = """
    SELECT o.*,
           i.title AS item_title,
           (SELECT path FROM item_images im WHERE im.item_id = i.id
            ORDER BY im.sort_order, im.id LIMIT 1) AS item_cover,
           b.nickname AS buyer_nickname,
           s.nickname AS seller_nickname,
           (SELECT COUNT(*) FROM reviews r
            WHERE r.order_id = o.id AND r.from_user_id = o.buyer_id) AS buyer_reviewed,
           (SELECT COUNT(*) FROM reviews r
            WHERE r.order_id = o.id AND r.from_user_id = o.seller_id) AS seller_reviewed
    FROM orders o
    JOIN items i  ON i.id = o.item_id
    JOIN users b  ON b.id = o.buyer_id
    JOIN users s  ON s.id = o.seller_id
"""


class OrderRepository:
    @staticmethod
    def create(order_no: str, item_id: int, buyer_id: int, seller_id: int,
               amount: int, buyer_remark: str = "") -> int:
        return execute(
            "INSERT INTO orders (order_no, item_id, buyer_id, seller_id, amount, status, "
            "buyer_remark, created_at) VALUES (?, ?, ?, ?, ?, 'created', ?, ?)",
            (order_no, item_id, buyer_id, seller_id, amount, buyer_remark, now_str()),
        )

    @staticmethod
    def get(order_id: int):
        return query_one(ORDER_BASE_SQL + " WHERE o.id = ?", (order_id,))

    @staticmethod
    def get_by_no(order_no: str):
        return query_one(ORDER_BASE_SQL + " WHERE o.order_no = ?", (order_no,))

    @staticmethod
    def find_active_by_item(item_id: int):
        return query_one(
            "SELECT * FROM orders WHERE item_id = ? AND status IN ('created', 'confirmed') "
            "ORDER BY id DESC LIMIT 1",
            (item_id,),
        )

    @staticmethod
    def confirm(order_id: int) -> bool:
        return execute_rowcount(
            "UPDATE orders SET status = 'confirmed', confirmed_at = ? "
            "WHERE id = ? AND status = 'created'",
            (now_str(), order_id),
        ) == 1

    @staticmethod
    def complete(order_id: int) -> bool:
        stamp = now_str()
        return execute_rowcount(
            "UPDATE orders SET status = 'completed', completed_at = ?, closed_at = ? "
            "WHERE id = ? AND status = 'confirmed'",
            (stamp, stamp, order_id),
        ) == 1

    @staticmethod
    def close(order_id: int, from_status: str, to_status: str, reason: str) -> bool:
        """取消或拒绝，from_status 可以是单个状态或状态列表。"""
        stamp = now_str()
        if isinstance(from_status, (list, tuple)):
            placeholders = ",".join("?" * len(from_status))
            sql = (f"UPDATE orders SET status = ?, cancel_reason = ?, closed_at = ? "
                   f"WHERE id = ? AND status IN ({placeholders})")
            params = (to_status, reason, stamp, order_id, *from_status)
        else:
            sql = ("UPDATE orders SET status = ?, cancel_reason = ?, closed_at = ? "
                   "WHERE id = ? AND status = ?")
            params = (to_status, reason, stamp, order_id, from_status)
        return execute_rowcount(sql, params) == 1

    @staticmethod
    def list_expired(before: str, limit: int = 50):
        """找出超时未确认的订单，供惰性取消使用。"""
        return query_all(
            "SELECT * FROM orders WHERE status = 'created' AND created_at < ? LIMIT ?",
            (before, limit),
        )

    @staticmethod
    def list_by_user(user_id: int, side: str, status: str, offset: int, limit: int):
        column = "o.buyer_id" if side == "buy" else "o.seller_id"
        where = [f"{column} = ?"]
        params: list = [user_id]
        if status:
            where.append("o.status = ?")
            params.append(status)
        sql = (ORDER_BASE_SQL + " WHERE " + " AND ".join(where)
               + " ORDER BY o.created_at DESC LIMIT ? OFFSET ?")
        return query_all(sql, (*params, limit, offset))

    @staticmethod
    def count_by_user(user_id: int, side: str, status: str = "") -> int:
        column = "buyer_id" if side == "buy" else "seller_id"
        where = [f"{column} = ?"]
        params: list = [user_id]
        if status:
            where.append("status = ?")
            params.append(status)
        return int(query_value(
            f"SELECT COUNT(*) FROM orders WHERE {' AND '.join(where)}", tuple(params)
        ))

    @staticmethod
    def count_by_status(status: str = "") -> int:
        if status:
            return int(query_value("SELECT COUNT(*) FROM orders WHERE status = ?", (status,)))
        return int(query_value("SELECT COUNT(*) FROM orders"))

    @staticmethod
    def sum_completed_amount() -> int:
        return int(query_value(
            "SELECT COALESCE(SUM(amount), 0) FROM orders WHERE status = 'completed'"
        ))

    @staticmethod
    def list_all(keyword: str, status: str, offset: int, limit: int):
        where, params = ["1 = 1"], []
        if keyword:
            where.append("(o.order_no LIKE ? OR i.title LIKE ?)")
            params += [f"%{keyword}%", f"%{keyword}%"]
        if status:
            where.append("o.status = ?")
            params.append(status)
        sql = (ORDER_BASE_SQL + " WHERE " + " AND ".join(where)
               + " ORDER BY o.created_at DESC LIMIT ? OFFSET ?")
        return query_all(sql, (*params, limit, offset))

    @staticmethod
    def count_all(keyword: str = "", status: str = "") -> int:
        where, params = ["1 = 1"], []
        if keyword:
            where.append("(o.order_no LIKE ? OR i.title LIKE ?)")
            params += [f"%{keyword}%", f"%{keyword}%"]
        if status:
            where.append("o.status = ?")
            params.append(status)
        sql = ("SELECT COUNT(*) FROM orders o JOIN items i ON i.id = o.item_id "
               "WHERE " + " AND ".join(where))
        return int(query_value(sql, tuple(params)))
