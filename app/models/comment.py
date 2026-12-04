"""留言数据访问。"""
from ..db import execute, execute_rowcount, query_all, query_one, query_value
from ..utils.timeutil import now_str


class CommentRepository:
    @staticmethod
    def create(item_id: int, user_id: int, content: str, parent_id: int | None = None) -> int:
        return execute(
            "INSERT INTO comments (item_id, user_id, parent_id, content, status, created_at) "
            "VALUES (?, ?, ?, ?, 'visible', ?)",
            (item_id, user_id, parent_id, content, now_str()),
        )

    @staticmethod
    def get(comment_id: int):
        return query_one(
            "SELECT c.*, u.nickname, u.role FROM comments c "
            "JOIN users u ON u.id = c.user_id WHERE c.id = ?",
            (comment_id,),
        )

    @staticmethod
    def list_by_item(item_id: int, include_hidden: bool = False):
        sql = ("SELECT c.*, u.nickname, u.role, u.avatar, p.nickname AS reply_to "
               "FROM comments c "
               "JOIN users u ON u.id = c.user_id "
               "LEFT JOIN comments pc ON pc.id = c.parent_id "
               "LEFT JOIN users p ON p.id = pc.user_id "
               "WHERE c.item_id = ?")
        if not include_hidden:
            sql += " AND c.status = 'visible'"
        sql += " ORDER BY c.created_at ASC, c.id ASC"
        return query_all(sql, (item_id,))

    @staticmethod
    def set_status(comment_id: int, status: str) -> int:
        return execute_rowcount("UPDATE comments SET status = ? WHERE id = ?", (status, comment_id))

    @staticmethod
    def count_by_item(item_id: int) -> int:
        return int(query_value(
            "SELECT COUNT(*) FROM comments WHERE item_id = ? AND status = 'visible'", (item_id,)
        ))

    @staticmethod
    def count_by_user(user_id: int) -> int:
        return int(query_value("SELECT COUNT(*) FROM comments WHERE user_id = ?", (user_id,)))

    @staticmethod
    def list_paged(keyword: str, offset: int, limit: int):
        where, params = "1 = 1", []
        if keyword:
            where += " AND c.content LIKE ?"
            params.append(f"%{keyword}%")
        return query_all(
            "SELECT c.*, u.nickname, i.title AS item_title FROM comments c "
            "JOIN users u ON u.id = c.user_id JOIN items i ON i.id = c.item_id "
            f"WHERE {where} ORDER BY c.created_at DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )

    @staticmethod
    def count_all(keyword: str = "") -> int:
        where, params = "1 = 1", []
        if keyword:
            where += " AND content LIKE ?"
            params.append(f"%{keyword}%")
        return int(query_value(f"SELECT COUNT(*) FROM comments c WHERE {where}", tuple(params)))
