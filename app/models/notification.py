"""站内消息数据访问。"""
from ..db import execute, execute_rowcount, query_all, query_one, query_value
from ..utils.timeutil import now_str


class NotificationRepository:
    @staticmethod
    def create(user_id: int, type_: str, title: str, content: str = "", link: str = "") -> int:
        return execute(
            "INSERT INTO notifications (user_id, type, title, content, link, is_read, created_at) "
            "VALUES (?, ?, ?, ?, ?, 0, ?)",
            (user_id, type_, title, content, link, now_str()),
        )

    @staticmethod
    def create_many(rows: list[tuple[int, str, str, str, str]]) -> int:
        """批量写入 (user_id, type, title, content, link)。"""
        if not rows:
            return 0
        stamp = now_str()
        db_rows = [(u, t, ti, c, l, 0, stamp) for (u, t, ti, c, l) in rows]
        from ..db import get_db
        get_db().executemany(
            "INSERT INTO notifications (user_id, type, title, content, link, is_read, created_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            db_rows,
        )
        return len(db_rows)

    @staticmethod
    def list_paged(user_id: int, offset: int, limit: int, unread_only: bool = False):
        sql = "SELECT * FROM notifications WHERE user_id = ?"
        params: list = [user_id]
        if unread_only:
            sql += " AND is_read = 0"
        sql += " ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?"
        return query_all(sql, (*params, limit, offset))

    @staticmethod
    def count(user_id: int, unread_only: bool = False) -> int:
        sql = "SELECT COUNT(*) FROM notifications WHERE user_id = ?"
        if unread_only:
            sql += " AND is_read = 0"
        return int(query_value(sql, (user_id,)))

    @staticmethod
    def count_unread(user_id: int) -> int:
        return NotificationRepository.count(user_id, unread_only=True)

    @staticmethod
    def mark_read(notification_id: int, user_id: int) -> int:
        return execute_rowcount(
            "UPDATE notifications SET is_read = 1 WHERE id = ? AND user_id = ?",
            (notification_id, user_id),
        )

    @staticmethod
    def mark_all_read(user_id: int) -> int:
        return execute_rowcount(
            "UPDATE notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", (user_id,)
        )

    @staticmethod
    def latest(user_id: int, limit: int = 5):
        return query_all(
            "SELECT * FROM notifications WHERE user_id = ? "
            "ORDER BY created_at DESC, id DESC LIMIT ?",
            (user_id, limit),
        )
