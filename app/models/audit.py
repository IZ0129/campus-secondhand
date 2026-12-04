"""后台操作审计日志。"""
from ..db import execute, query_all, query_value
from ..utils.timeutil import now_str


class AuditRepository:
    @staticmethod
    def log(operator_id: int, action: str, target_type: str, target_id: int,
            detail: str = "") -> int:
        return execute(
            "INSERT INTO audit_logs (operator_id, action, target_type, target_id, detail, "
            "created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (operator_id, action, target_type, target_id, detail, now_str()),
        )

    @staticmethod
    def list_paged(offset: int, limit: int):
        return query_all(
            "SELECT a.*, u.nickname AS operator_nickname FROM audit_logs a "
            "JOIN users u ON u.id = a.operator_id "
            "ORDER BY a.created_at DESC, a.id DESC LIMIT ? OFFSET ?",
            (limit, offset),
        )

    @staticmethod
    def count() -> int:
        return int(query_value("SELECT COUNT(*) FROM audit_logs"))

    @staticmethod
    def latest(limit: int = 8):
        return query_all(
            "SELECT a.*, u.nickname AS operator_nickname FROM audit_logs a "
            "JOIN users u ON u.id = a.operator_id "
            "ORDER BY a.created_at DESC, a.id DESC LIMIT ?",
            (limit,),
        )
