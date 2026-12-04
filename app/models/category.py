"""分类数据访问。"""
from ..db import execute, execute_rowcount, query_all, query_one


class CategoryRepository:
    @staticmethod
    def all_active():
        return query_all(
            "SELECT * FROM categories WHERE is_active = 1 ORDER BY sort_order, id"
        )

    @staticmethod
    def all():
        return query_all("SELECT * FROM categories ORDER BY sort_order, id")

    @staticmethod
    def get(category_id: int):
        return query_one("SELECT * FROM categories WHERE id = ?", (category_id,))

    @staticmethod
    def get_by_name(name: str):
        return query_one("SELECT * FROM categories WHERE name = ?", (name,))

    @staticmethod
    def create(name: str, icon: str = "", sort_order: int = 0) -> int:
        return execute(
            "INSERT INTO categories (name, icon, sort_order, is_active) VALUES (?, ?, ?, 1)",
            (name, icon, sort_order),
        )

    @staticmethod
    def update(category_id: int, name: str, icon: str, sort_order: int, is_active: int) -> int:
        return execute_rowcount(
            "UPDATE categories SET name = ?, icon = ?, sort_order = ?, is_active = ? WHERE id = ?",
            (name, icon, sort_order, is_active, category_id),
        )

    @staticmethod
    def count_items(category_id: int) -> int:
        row = query_one(
            "SELECT COUNT(*) AS total FROM items WHERE category_id = ? AND deleted_at IS NULL",
            (category_id,),
        )
        return int(row["total"]) if row else 0
