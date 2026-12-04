-- ============================================================
-- 校园二手交易平台 数据库结构 (SQLite 3)
-- 约定：金额单位为「分」；时间为 TEXT，格式 YYYY-MM-DD HH:MM:SS
-- ============================================================
PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS audit_logs;
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS notifications;
DROP TABLE IF EXISTS reports;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS comments;
DROP TABLE IF EXISTS item_images;
DROP TABLE IF EXISTS items;
DROP TABLE IF EXISTS categories;
DROP TABLE IF EXISTS users;

-- 用户：学生 / 审核员 / 管理员三类角色
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_no    TEXT    NOT NULL UNIQUE,                 -- 学号，注册唯一凭证
    nickname      TEXT    NOT NULL,
    password_hash TEXT    NOT NULL,                        -- scrypt 哈希，不可逆
    email         TEXT    NOT NULL DEFAULT '',
    phone         TEXT    NOT NULL DEFAULT '',
    avatar        TEXT    NOT NULL DEFAULT '',
    role          TEXT    NOT NULL DEFAULT 'student'
                  CHECK (role IN ('student', 'auditor', 'admin')),
    status        TEXT    NOT NULL DEFAULT 'active'
                  CHECK (status IN ('active', 'banned')),
    credit_score  INTEGER NOT NULL DEFAULT 100,            -- 信用分，差评扣分
    campus        TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL,
    updated_at    TEXT    NOT NULL
);

CREATE INDEX idx_users_role ON users(role, status);

-- 商品分类
CREATE TABLE categories (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    name       TEXT    NOT NULL UNIQUE,
    icon       TEXT    NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active  INTEGER NOT NULL DEFAULT 1
);

-- 商品：状态机见 CLAUDE.md 第 6 节
CREATE TABLE items (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    seller_id       INTEGER NOT NULL REFERENCES users(id),
    category_id     INTEGER NOT NULL REFERENCES categories(id),
    title           TEXT    NOT NULL,
    description     TEXT    NOT NULL DEFAULT '',
    price           INTEGER NOT NULL CHECK (price >= 0),          -- 分
    original_price  INTEGER NOT NULL DEFAULT 0 CHECK (original_price >= 0),
    condition_level TEXT    NOT NULL DEFAULT 'good'
                    CHECK (condition_level IN ('new', 'like_new', 'good', 'fair')),
    campus          TEXT    NOT NULL DEFAULT '',
    trade_place     TEXT    NOT NULL DEFAULT '',                  -- 期望交易地点
    status          TEXT    NOT NULL DEFAULT 'pending'
                    CHECK (status IN ('draft', 'pending', 'on_sale', 'locked',
                                      'sold', 'off_shelf', 'rejected')),
    reject_reason   TEXT    NOT NULL DEFAULT '',
    view_count      INTEGER NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL,
    updated_at      TEXT    NOT NULL,
    deleted_at      TEXT                                          -- 软删除标记
);

CREATE INDEX idx_items_status   ON items(status, created_at DESC);
CREATE INDEX idx_items_seller   ON items(seller_id, status);
CREATE INDEX idx_items_category ON items(category_id, status);
CREATE INDEX idx_items_title    ON items(title);

-- 商品图片（本地相对路径，最多 4 张）
CREATE TABLE item_images (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    path       TEXT    NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX idx_item_images_item ON item_images(item_id, sort_order);

-- 留言咨询：parent_id 非空表示对某条留言的回复
CREATE TABLE comments (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id    INTEGER NOT NULL REFERENCES items(id),
    user_id    INTEGER NOT NULL REFERENCES users(id),
    parent_id  INTEGER REFERENCES comments(id),
    content    TEXT    NOT NULL,
    status     TEXT    NOT NULL DEFAULT 'visible'
               CHECK (status IN ('visible', 'hidden')),
    created_at TEXT    NOT NULL
);

CREATE INDEX idx_comments_item ON comments(item_id, created_at);
CREATE INDEX idx_comments_user ON comments(user_id, created_at DESC);

-- 订单：状态机见 CLAUDE.md 第 6 节
CREATE TABLE orders (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    order_no      TEXT    NOT NULL UNIQUE,                -- 业务单号 SH+日期+随机
    item_id       INTEGER NOT NULL REFERENCES items(id),
    buyer_id      INTEGER NOT NULL REFERENCES users(id),
    seller_id     INTEGER NOT NULL REFERENCES users(id),
    amount        INTEGER NOT NULL CHECK (amount >= 0),   -- 下单时的商品价格快照
    status        TEXT    NOT NULL DEFAULT 'created'
                  CHECK (status IN ('created', 'confirmed', 'completed',
                                    'cancelled', 'rejected')),
    buyer_remark  TEXT    NOT NULL DEFAULT '',
    cancel_reason TEXT    NOT NULL DEFAULT '',
    created_at    TEXT    NOT NULL,
    confirmed_at  TEXT,
    completed_at  TEXT,
    closed_at     TEXT                                    -- 取消/拒绝/完成的时间
);

CREATE INDEX idx_orders_buyer  ON orders(buyer_id, status, created_at DESC);
CREATE INDEX idx_orders_seller ON orders(seller_id, status, created_at DESC);
CREATE INDEX idx_orders_item   ON orders(item_id, status);

-- 举报：商品 / 用户 / 留言三类对象
CREATE TABLE reports (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_id INTEGER NOT NULL REFERENCES users(id),
    target_type TEXT    NOT NULL CHECK (target_type IN ('item', 'user', 'comment')),
    target_id   INTEGER NOT NULL,
    reason      TEXT    NOT NULL,
    description TEXT    NOT NULL DEFAULT '',
    status      TEXT    NOT NULL DEFAULT 'pending'
                CHECK (status IN ('pending', 'accepted', 'rejected')),
    handler_id  INTEGER REFERENCES users(id),
    handle_note TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL,
    handled_at  TEXT
);

CREATE INDEX idx_reports_status ON reports(status, created_at DESC);
CREATE INDEX idx_reports_target ON reports(target_type, target_id);
-- 同一用户对同一对象同时只能有一条待处理举报，防止刷举报
CREATE UNIQUE INDEX idx_reports_unique_pending
    ON reports(reporter_id, target_type, target_id) WHERE status = 'pending';

-- 站内消息通知
CREATE TABLE notifications (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id),
    type       TEXT    NOT NULL,                          -- order / audit / report / comment / review
    title      TEXT    NOT NULL,
    content    TEXT    NOT NULL DEFAULT '',
    link       TEXT    NOT NULL DEFAULT '',               -- 点击跳转的路由
    is_read    INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL
);

CREATE INDEX idx_notifications_user ON notifications(user_id, is_read, created_at DESC);

-- 交易评价：一单一评，评分 1-5
CREATE TABLE reviews (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id     INTEGER NOT NULL REFERENCES orders(id),
    from_user_id INTEGER NOT NULL REFERENCES users(id),
    to_user_id   INTEGER NOT NULL REFERENCES users(id),
    rating       INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    content      TEXT    NOT NULL DEFAULT '',
    created_at   TEXT    NOT NULL,
    UNIQUE (order_id, from_user_id)
);

CREATE INDEX idx_reviews_to ON reviews(to_user_id, created_at DESC);

-- 后台操作审计日志
CREATE TABLE audit_logs (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    operator_id INTEGER NOT NULL REFERENCES users(id),
    action      TEXT    NOT NULL,                          -- approve_item / ban_user / handle_report ...
    target_type TEXT    NOT NULL,
    target_id   INTEGER NOT NULL,
    detail      TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL
);

CREATE INDEX idx_audit_operator ON audit_logs(operator_id, created_at DESC);
