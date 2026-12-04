"""商品数据访问。

状态字段一律通过条件更新（UPDATE ... WHERE status = ?）修改，
用受影响行数判断是否抢到这次流转，避免并发下重复变更。
"""
from ..db import execute, execute_rowcount, query_all, query_one, query_value
from ..utils.timeutil import now_str

ITEM_BASE_SQL = """
    SELECT i.*,
           c.name  AS category_name,
           u.nickname AS seller_nickname,
           u.credit_score AS seller_credit,
           u.campus AS seller_campus
    FROM items i
    JOIN categories c ON c.id = i.category_id
    JOIN users u      ON u.id = i.seller_id
"""

SORT_MAP = {
    "latest": "i.created_at DESC, i.id DESC",
    "price_asc": "i.price ASC, i.id DESC",
    "price_desc": "i.price DESC, i.id DESC",
    "hot": "i.view_count DESC, i.created_at DESC",
}


class ItemRepository:
    @staticmethod
    def get(item_id: int):
        return query_one(
            ITEM_BASE_SQL + " WHERE i.id = ? AND i.deleted_at IS NULL", (item_id,)
        )

    @staticmethod
    def get_raw(item_id: int):
        return query_one("SELECT * FROM items WHERE id = ? AND deleted_at IS NULL", (item_id,))

    @staticmethod
    def create(seller_id: int, category_id: int, title: str, description: str,
               price: int, original_price: int, condition_level: str,
               campus: str, trade_place: str, status: str = "pending") -> int:
        stamp = now_str()
        return execute(
            "INSERT INTO items (seller_id, category_id, title, description, price, "
            "original_price, condition_level, campus, trade_place, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (seller_id, category_id, title, description, price, original_price,
             condition_level, campus, trade_place, status, stamp, stamp),
        )

    @staticmethod
    def update_content(item_id: int, category_id: int, title: str, description: str,
                       price: int, original_price: int, condition_level: str,
                       campus: str, trade_place: str) -> None:
        execute(
            "UPDATE items SET category_id = ?, title = ?, description = ?, price = ?, "
            "original_price = ?, condition_level = ?, campus = ?, trade_place = ?, updated_at = ? "
            "WHERE id = ?",
            (category_id, title, description, price, original_price, condition_level,
             campus, trade_place, now_str(), item_id),
        )

    @staticmethod
    def transition(item_id: int, from_status: str, to_status: str,
                   seller_id: int | None = None, reject_reason: str = "") -> bool:
        """按「当前状态」条件更新，返回是否成功。seller_id 非空时同时校验归属。"""
        sql = ("UPDATE items SET status = ?, reject_reason = ?, updated_at = ? "
               "WHERE id = ? AND status = ? AND deleted_at IS NULL")
        params: list = [to_status, reject_reason, now_str(), item_id, from_status]
        if seller_id is not None:
            sql += " AND seller_id = ?"
            params.append(seller_id)
        return execute_rowcount(sql, tuple(params)) == 1

    @staticmethod
    def set_status(item_id: int, status: str, reject_reason: str = "") -> int:
        """管理员强制操作，不校验原状态。"""
        return execute_rowcount(
            "UPDATE items SET status = ?, reject_reason = ?, updated_at = ? WHERE id = ?",
            (status, reject_reason, now_str(), item_id),
        )

    @staticmethod
    def soft_delete(item_id: int) -> int:
        return execute_rowcount(
            "UPDATE items SET deleted_at = ?, updated_at = ? WHERE id = ? AND deleted_at IS NULL",
            (now_str(), now_str(), item_id),
        )

    @staticmethod
    def incr_view(item_id: int) -> None:
        execute("UPDATE items SET view_count = view_count + 1 WHERE id = ?", (item_id,))

    @staticmethod
    def _build_filters(keyword: str, category_id: int, condition: str, campus: str,
                       min_price: int | None, max_price: int | None,
                       status: str, seller_id: int) -> tuple[list[str], list]:
        where = ["i.deleted_at IS NULL"]
        params: list = []
        if status:
            where.append("i.status = ?")
            params.append(status)
        if seller_id:
            where.append("i.seller_id = ?")
            params.append(seller_id)
        if keyword:
            where.append("(i.title LIKE ? OR i.description LIKE ?)")
            params += [f"%{keyword}%", f"%{keyword}%"]
        if category_id:
            where.append("i.category_id = ?")
            params.append(category_id)
        if condition:
            where.append("i.condition_level = ?")
            params.append(condition)
        if campus:
            where.append("i.campus = ?")
            params.append(campus)
        if min_price is not None:
            where.append("i.price >= ?")
            params.append(min_price)
        if max_price is not None:
            where.append("i.price <= ?")
            params.append(max_price)
        return where, params

    @staticmethod
    def search(keyword: str = "", category_id: int = 0, condition: str = "",
               campus: str = "", min_price: int | None = None, max_price: int | None = None,
               status: str = "on_sale", seller_id: int = 0, sort: str = "latest",
               offset: int = 0, limit: int = 12):
        where, params = ItemRepository._build_filters(
            keyword, category_id, condition, campus, min_price, max_price, status, seller_id
        )
        order_by = SORT_MAP.get(sort, SORT_MAP["latest"])
        sql = (ITEM_BASE_SQL + " WHERE " + " AND ".join(where)
               + f" ORDER BY {order_by} LIMIT ? OFFSET ?")
        return query_all(sql, (*params, limit, offset))

    @staticmethod
    def count_search(keyword: str = "", category_id: int = 0, condition: str = "",
                     campus: str = "", min_price: int | None = None,
                     max_price: int | None = None, status: str = "on_sale",
                     seller_id: int = 0) -> int:
        where, params = ItemRepository._build_filters(
            keyword, category_id, condition, campus, min_price, max_price, status, seller_id
        )
        sql = "SELECT COUNT(*) FROM items i WHERE " + " AND ".join(where)
        return int(query_value(sql, tuple(params)))

    @staticmethod
    def _admin_filters(status: str, keyword: str) -> tuple[list[str], list]:
        where, params = ["i.deleted_at IS NULL"], []
        if status:
            where.append("i.status = ?")
            params.append(status)
        if keyword:
            where.append("(i.title LIKE ? OR u.nickname LIKE ?)")
            params += [f"%{keyword}%", f"%{keyword}%"]
        return where, params

    @staticmethod
    def list_by_status(status: str, keyword: str = "", offset: int = 0, limit: int = 12):
        where, params = ItemRepository._admin_filters(status, keyword)
        sql = (ITEM_BASE_SQL + " WHERE " + " AND ".join(where)
               + " ORDER BY i.updated_at DESC LIMIT ? OFFSET ?")
        return query_all(sql, (*params, limit, offset))

    @staticmethod
    def count_list_by_status(status: str, keyword: str = "") -> int:
        where, params = ItemRepository._admin_filters(status, keyword)
        sql = ("SELECT COUNT(*) FROM items i JOIN users u ON u.id = i.seller_id "
               "WHERE " + " AND ".join(where))
        return int(query_value(sql, tuple(params)))

    @staticmethod
    def count_by_status(status: str = "") -> int:
        if status:
            return int(query_value(
                "SELECT COUNT(*) FROM items WHERE status = ? AND deleted_at IS NULL", (status,)
            ))
        return int(query_value("SELECT COUNT(*) FROM items WHERE deleted_at IS NULL"))

    @staticmethod
    def count_by_category() -> list:
        return query_all(
            "SELECT c.id, c.name, COUNT(i.id) AS total FROM categories c "
            "LEFT JOIN items i ON i.category_id = c.id AND i.status = 'on_sale' "
            "GROUP BY c.id ORDER BY c.sort_order"
        )

    # ---------- 图片 ----------
    @staticmethod
    def add_image(item_id: int, path: str, sort_order: int = 0) -> None:
        execute("INSERT INTO item_images (item_id, path, sort_order) VALUES (?, ?, ?)",
                (item_id, path, sort_order))

    @staticmethod
    def list_images(item_id: int):
        return query_all(
            "SELECT * FROM item_images WHERE item_id = ? ORDER BY sort_order, id", (item_id,)
        )

    @staticmethod
    def list_images_batch(item_ids: list[int]) -> dict[int, list[str]]:
        """列表页取封面，避免逐条查询。"""
        if not item_ids:
            return {}
        placeholders = ",".join("?" * len(item_ids))
        rows = query_all(
            f"SELECT item_id, path FROM item_images WHERE item_id IN ({placeholders}) "
            "ORDER BY item_id, sort_order, id",
            tuple(item_ids),
        )
        result: dict[int, list[str]] = {}
        for row in rows:
            result.setdefault(row["item_id"], []).append(row["path"])
        return result

    @staticmethod
    def clear_images(item_id: int) -> list[str]:
        rows = ItemRepository.list_images(item_id)
        paths = [row["path"] for row in rows]
        execute("DELETE FROM item_images WHERE item_id = ?", (item_id,))
        return paths
