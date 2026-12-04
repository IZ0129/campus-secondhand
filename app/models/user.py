"""用户数据访问。"""
from ..db import execute, execute_rowcount, query_all, query_one, query_value
from ..utils.timeutil import now_str


class UserRepository:
    @staticmethod
    def get_by_id(user_id: int):
        return query_one("SELECT * FROM users WHERE id = ?", (user_id,))

    @staticmethod
    def get_public(user_id: int):
        """对外展示用，不取密码哈希。"""
        return query_one(
            "SELECT id, student_no, nickname, avatar, role, credit_score, campus, created_at "
            "FROM users WHERE id = ?",
            (user_id,),
        )

    @staticmethod
    def get_by_student_no(student_no: str):
        return query_one("SELECT * FROM users WHERE student_no = ?", (student_no,))

    @staticmethod
    def create(student_no: str, nickname: str, password_hash: str,
               email: str = "", phone: str = "", campus: str = "",
               role: str = "student") -> int:
        stamp = now_str()
        return execute(
            "INSERT INTO users (student_no, nickname, password_hash, email, phone, campus, "
            "role, status, credit_score, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, 'active', 100, ?, ?)",
            (student_no, nickname, password_hash, email, phone, campus, role, stamp, stamp),
        )

    @staticmethod
    def update_profile(user_id: int, nickname: str, email: str, phone: str,
                       campus: str, avatar: str | None = None) -> None:
        if avatar is None:
            execute(
                "UPDATE users SET nickname = ?, email = ?, phone = ?, campus = ?, updated_at = ? "
                "WHERE id = ?",
                (nickname, email, phone, campus, now_str(), user_id),
            )
            return
        execute(
            "UPDATE users SET nickname = ?, email = ?, phone = ?, campus = ?, avatar = ?, "
            "updated_at = ? WHERE id = ?",
            (nickname, email, phone, campus, avatar, now_str(), user_id),
        )

    @staticmethod
    def update_password(user_id: int, password_hash: str) -> None:
        execute("UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
                (password_hash, now_str(), user_id))

    @staticmethod
    def set_status(user_id: int, status: str) -> int:
        return execute_rowcount("UPDATE users SET status = ?, updated_at = ? WHERE id = ?",
                                (status, now_str(), user_id))

    @staticmethod
    def set_role(user_id: int, role: str) -> int:
        return execute_rowcount("UPDATE users SET role = ?, updated_at = ? WHERE id = ?",
                                (role, now_str(), user_id))

    @staticmethod
    def adjust_credit(user_id: int, delta: int) -> None:
        """信用分限定在 0~150，差评扣分但不清零。"""
        execute(
            "UPDATE users SET credit_score = MAX(0, MIN(150, credit_score + ?)), updated_at = ? "
            "WHERE id = ?",
            (delta, now_str(), user_id),
        )

    @staticmethod
    def _filters(keyword: str, role: str, status: str) -> tuple[str, list]:
        where, params = ["1 = 1"], []
        if keyword:
            where.append("(student_no LIKE ? OR nickname LIKE ?)")
            params += [f"%{keyword}%", f"%{keyword}%"]
        if role:
            where.append("role = ?")
            params.append(role)
        if status:
            where.append("status = ?")
            params.append(status)
        return " AND ".join(where), params

    @staticmethod
    def list_paged(keyword: str, role: str, status: str, offset: int, limit: int):
        where_sql, params = UserRepository._filters(keyword, role, status)
        return query_all(
            f"SELECT * FROM users WHERE {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
            (*params, limit, offset),
        )

    @staticmethod
    def count(keyword: str, role: str, status: str) -> int:
        where_sql, params = UserRepository._filters(keyword, role, status)
        return int(query_value(f"SELECT COUNT(*) FROM users WHERE {where_sql}", tuple(params)))

    @staticmethod
    def count_by_role() -> dict[str, int]:
        rows = query_all("SELECT role, COUNT(*) AS total FROM users GROUP BY role")
        return {row["role"]: row["total"] for row in rows}
