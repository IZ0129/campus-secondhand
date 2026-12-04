"""评价数据访问。"""
from ..db import execute, query_all, query_one, query_value
from ..utils.timeutil import now_str


class ReviewRepository:
    @staticmethod
    def exists(order_id: int, from_user_id: int) -> bool:
        return query_one(
            "SELECT id FROM reviews WHERE order_id = ? AND from_user_id = ?",
            (order_id, from_user_id),
        ) is not None

    @staticmethod
    def create(order_id: int, from_user_id: int, to_user_id: int,
               rating: int, content: str = "") -> int:
        return execute(
            "INSERT INTO reviews (order_id, from_user_id, to_user_id, rating, content, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (order_id, from_user_id, to_user_id, rating, content, now_str()),
        )

    @staticmethod
    def get_by_order(order_id: int):
        return query_all(
            "SELECT r.*, u.nickname AS from_nickname FROM reviews r "
            "JOIN users u ON u.id = r.from_user_id WHERE r.order_id = ? ORDER BY r.id",
            (order_id,),
        )

    @staticmethod
    def list_by_target(user_id: int, offset: int, limit: int):
        return query_all(
            "SELECT r.*, u.nickname AS from_nickname, i.title AS item_title "
            "FROM reviews r JOIN users u ON u.id = r.from_user_id "
            "JOIN orders o ON o.id = r.order_id JOIN items i ON i.id = o.item_id "
            "WHERE r.to_user_id = ? ORDER BY r.created_at DESC LIMIT ? OFFSET ?",
            (user_id, limit, offset),
        )

    @staticmethod
    def count_by_target(user_id: int) -> int:
        return int(query_value("SELECT COUNT(*) FROM reviews WHERE to_user_id = ?", (user_id,)))

    @staticmethod
    def average_rating(user_id: int) -> float:
        value = query_value(
            "SELECT ROUND(AVG(rating), 1) FROM reviews WHERE to_user_id = ?", (user_id,), 0
        )
        return float(value or 0)

    @staticmethod
    def rating_distribution(user_id: int) -> dict[int, int]:
        rows = query_all(
            "SELECT rating, COUNT(*) AS total FROM reviews WHERE to_user_id = ? GROUP BY rating",
            (user_id,),
        )
        return {row["rating"]: row["total"] for row in rows}
