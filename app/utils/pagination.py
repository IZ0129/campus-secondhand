"""分页对象：把 offset/limit 与页码窗口算在一起，模板只负责渲染。"""
from dataclasses import dataclass
from typing import Sequence


@dataclass
class Page:
    items: Sequence
    page: int
    per_page: int
    total: int

    @property
    def pages(self) -> int:
        if self.per_page <= 0:
            return 1
        return max(1, (self.total + self.per_page - 1) // self.per_page)

    @property
    def has_prev(self) -> bool:
        return self.page > 1

    @property
    def has_next(self) -> bool:
        return self.page < self.pages

    @property
    def prev_num(self) -> int:
        return max(1, self.page - 1)

    @property
    def next_num(self) -> int:
        return min(self.pages, self.page + 1)

    @property
    def start_index(self) -> int:
        return 0 if self.total == 0 else (self.page - 1) * self.per_page + 1

    @property
    def end_index(self) -> int:
        return min(self.page * self.per_page, self.total)

    def iter_pages(self, window: int = 2):
        """生成页码序列，超出窗口的位置用 None 表示省略号。"""
        last = 0
        for num in range(1, self.pages + 1):
            if num <= 2 or num > self.pages - 2 or abs(num - self.page) <= window:
                if last + 1 != num:
                    yield None
                yield num
                last = num


def normalize_page(raw: str | int | None) -> int:
    try:
        value = int(raw or 1)
    except (TypeError, ValueError):
        return 1
    return max(1, value)
