"""举报数据访问。"""
from ..db import execute, execute_rowcount, query_all, query_one, query_value
from ..utils.timeutil import now_str


class ReportRepository:
    @staticmethod
    def create(reporter_id: int, target_type: str, target_id: int,
               reason: str, description: str = "") -> int:
        return execute(
            "INSERT INTO reports (reporter_id, target_type, target_id, reason, description, "
            "status, created_at) VALUES (?, ?, ?, ?, ?, 'pending', ?)",
            (reporter_id, target_type, target_id, reason, description, now_str()),
        )

    @staticmethod
    def get(report_id: int):
        return query_one(
            "SELECT r.*, u.nickname AS reporter_nickname, h.nickname AS handler_nickname "
            "FROM reports r JOIN users u ON u.id = r.reporter_id "
            "LEFT JOIN users h ON h.id = r.handler_id WHERE r.id = ?",
            (report_id,),
        )

    @staticmethod
    def find_pending(reporter_id: int, target_type: str, target_id: int):
        return query_one(
            "SELECT * FROM reports WHERE reporter_id = ? AND target_type = ? "
            "AND target_id = ? AND status = 'pending'",
            (reporter_id, target_type, target_id),
        )

    @staticmethod
    def handle(report_id: int, status: str, handler_id: int, note: str) -> bool:
        return execute_rowcount(
            "UPDATE reports SET status = ?, handler_id = ?, handle_note = ?, handled_at = ? "
            "WHERE id = ? AND status = 'pending'",
            (status, handler_id, note, now_str(), report_id),
        ) == 1

    @staticmethod
    def _filters(status: str, target_type: str, keyword: str) -> tuple[list[str], list]:
        where, params = ["1 = 1"], []
        if status:
            where.append("r.status = ?")
            params.append(status)
        if target_type:
            where.append("r.target_type = ?")
            params.append(target_type)
        if keyword:
            where.append("(r.reason LIKE ? OR r.description LIKE ? OR u.nickname LIKE ?)")
            params += [f"%{keyword}%"] * 3
        return where, params

    @staticmethod
    def list_paged(status: str = "", target_type: str = "", keyword: str = "",
                   offset: int = 0, limit: int = 12):
        where, params = ReportRepository._filters(status, target_type, keyword)
        sql = ("SELECT r.*, u.nickname AS reporter_nickname, h.nickname AS handler_nickname "
               "FROM reports r "
               "JOIN users u ON u.id = r.reporter_id "
               "LEFT JOIN users h ON h.id = r.handler_id "
               "WHERE " + " AND ".join(where)
               + " ORDER BY CASE r.status WHEN 'pending' THEN 0 ELSE 1 END, "
                 "r.created_at DESC LIMIT ? OFFSET ?")
        return query_all(sql, (*params, limit, offset))

    @staticmethod
    def count(status: str = "", target_type: str = "", keyword: str = "") -> int:
        where, params = ReportRepository._filters(status, target_type, keyword)
        sql = ("SELECT COUNT(*) FROM reports r JOIN users u ON u.id = r.reporter_id "
               "WHERE " + " AND ".join(where))
        return int(query_value(sql, tuple(params)))

    @staticmethod
    def count_pending() -> int:
        return int(query_value("SELECT COUNT(*) FROM reports WHERE status = 'pending'"))

    @staticmethod
    def list_by_reporter(reporter_id: int, offset: int, limit: int):
        return query_all(
            "SELECT * FROM reports WHERE reporter_id = ? "
            "ORDER BY created_at DESC LIMIT ? OFFSET ?",
            (reporter_id, limit, offset),
        )

    @staticmethod
    def count_by_reporter(reporter_id: int) -> int:
        return int(query_value(
            "SELECT COUNT(*) FROM reports WHERE reporter_id = ?", (reporter_id,)
        ))

    @staticmethod
    def count_by_target(target_type: str, target_id: int, status: str = "accepted") -> int:
        return int(query_value(
            "SELECT COUNT(*) FROM reports WHERE target_type = ? AND target_id = ? AND status = ?",
            (target_type, target_id, status),
        ))
