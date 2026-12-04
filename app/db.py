"""SQLite 连接管理与查询助手。

连接使用 autocommit 模式（isolation_level=None），需要原子性的业务
（如下单扣状态）显式调用 transaction() 获取写锁。
"""
import sqlite3
from contextlib import contextmanager
from typing import Any, Iterator, Sequence

from flask import current_app, g

Params = Sequence[Any] | dict[str, Any]


def get_db() -> sqlite3.Connection:
    """取得当前请求的连接，请求结束时由 close_db 关闭。"""
    if "db" not in g:
        conn = sqlite3.connect(current_app.config["DATABASE"], isolation_level=None)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        g.db = conn
    return g.db


def close_db(exc: BaseException | None = None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_app(app) -> None:
    app.teardown_appcontext(close_db)


def query_all(sql: str, params: Params = ()) -> list[sqlite3.Row]:
    return get_db().execute(sql, params).fetchall()


def query_one(sql: str, params: Params = ()) -> sqlite3.Row | None:
    return get_db().execute(sql, params).fetchone()


def query_value(sql: str, params: Params = (), default: Any = 0) -> Any:
    """取单行单列，用于 COUNT/SUM 一类聚合。"""
    row = query_one(sql, params)
    if row is None:
        return default
    value = row[0]
    return default if value is None else value


def execute(sql: str, params: Params = ()) -> int:
    """执行写语句，返回自增主键。"""
    cur = get_db().execute(sql, params)
    return int(cur.lastrowid or 0)


def execute_rowcount(sql: str, params: Params = ()) -> int:
    """执行写语句，返回受影响行数（用于条件更新判断是否抢到资源）。"""
    cur = get_db().execute(sql, params)
    return cur.rowcount


@contextmanager
def transaction() -> Iterator[sqlite3.Connection]:
    """显式事务：BEGIN IMMEDIATE 立即取写锁，避免并发下单产生双订单。"""
    conn = get_db()
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()
