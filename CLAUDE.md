# CLAUDE.md — 校园二手交易平台

《软件工程》课程期末综合实践项目。本文件是项目的强制约束，任何后续修改都必须遵守。

## 1. 项目定位

面向校内学生的二手物品交易系统。核心不是「能增删改查」，而是**带状态机的交易流程 + 多角色权限 + 消息机制**。
课程训练的四个重点必须能在代码里指出具体位置：

| 训练重点 | 落点 |
|---|---|
| 多角色权限 | `app/utils/security.py` 的 `role_required` + 各 service 的归属校验 |
| 商品状态管理 | `app/services/item_service.py` 的 `TRANSITIONS` 表 |
| 交易流程 | `app/services/order_service.py` 的 `ORDER_TRANSITIONS` 表 |
| 消息机制 | `app/services/notify_service.py`，由状态变更事件触发 |

## 2. 技术栈（不得擅自替换）

- Python 3.13 + Flask 3.1（已装在项目内 `.venv`，不使用全局包）
- SQLite 3（Python 内置 `sqlite3`，**不使用 ORM**，SQL 显式书写）
- Jinja2 服务端渲染 + 手写 CSS，**禁止引用任何 CDN**（演示环境可能断网）
- 依赖只允许 `Flask` 一个；密码哈希用 `werkzeug.security`，不额外装 bcrypt

## 3. 分层规则（越层即返工）

```
routes(控制器)  →  services(业务规则)  →  repositories(数据访问)  →  db(连接)
      ↓                    ↓
   templates          状态流转 / 权限 / 事务
```

- **routes 只做**：取参数、调 service、选模板、给 flash 提示。禁止写 SQL，禁止直接改业务状态字段。
- **services 只做**：业务校验、状态流转、跨表事务。禁止碰 `request` / `session` / `flash`。
- **repositories 只做**：SQL 与行对象映射。禁止写业务判断。
- 金额一律用**分**（INTEGER）存取，展示层除以 100，禁止用 float 存钱。

## 4. 目录约定

```
app/__init__.py      应用工厂（注册蓝图、错误页、模板全局、CLI）
app/db.py            SQLite 连接、query_one/query_all/execute/transaction
app/models/          *Repository：只写 SQL
app/services/        *Service：业务规则
app/routes/          蓝图：auth / item / order / user / admin
app/utils/           security(密码+RBAC+CSRF) / validators / uploads / pagination / timeutil
app/templates/       base.html 为唯一布局母版
app/static/css/      main.css（禁止内联大段样式）
app/static/uploads/  用户上传图片
db/schema.sql        建表脚本
db/seed.py           演示数据
tests/               pytest
run.py               启动入口
```

## 5. 数据库约束

10 张表：`users` `categories` `items` `item_images` `comments` `orders` `reports` `notifications` `reviews` `audit_logs`，建表语句以 `db/schema.sql` 为唯一准绳。

- 所有时间存 `TEXT`，格式固定 `YYYY-MM-DD HH:MM:SS`，由 `app/utils/timeutil.now_str()` 统一生成。
- 商品、用户、订单一律**软删除或状态标记**，不物理删除（订单与商品需保留交易凭证）。
- 外键必须写 `FOREIGN KEY ... REFERENCES`，连接时 `PRAGMA foreign_keys = ON`。
- 每个列表查询必须有对应索引，禁止全表扫描。

## 6. 状态机（唯一真相源在 service 层）

**商品** `items.status`
```
draft ──发布──> pending ──审核通过──> on_sale ──被下单──> locked ──订单完成──> sold
                   │                    │                    │
                   └─驳回─> rejected     └─下架─> off_shelf   └─订单取消/拒绝─> on_sale
```
- `off_shelf` / `rejected` / `draft` 可重新提交审核回到 `pending`
- 仅 `draft` / `rejected` / `off_shelf` 允许删除（软删 `deleted_at`）
- `locked` / `sold` 禁止编辑价格与描述

**订单** `orders.status`
```
created ──卖家确认──> confirmed ──买家确认收货──> completed
   │                      │
   └─买家取消─> cancelled  └─卖家拒绝─> rejected
```
- `created` 超过 24 小时未确认 → 惰性取消（查询时触发，回滚商品到 `on_sale`）
- 同一商品同时只能存在一个 `created`/`confirmed` 状态的订单（靠条件更新保证）

**举报** `reports.status`
```
pending ──受理成立──> accepted（商品下架 / 用户封禁）
   └────驳回────> rejected
```

## 7. 权限矩阵

| 操作 | 游客 | 学生 | 审核员 | 管理员 |
|---|---|---|---|---|
| 浏览/搜索商品、看留言 | 是 | 是 | 是 | 是 |
| 发布商品、下单、留言、举报、评价 | 否 | 是 | 是 | 是 |
| 商品审核、举报处理、留言隐藏 | 否 | 否 | 是 | 是 |
| 用户封禁、分类管理、审计日志 | 否 | 否 | 否 | 是 |

角色等级 `student(1) < auditor(2) < admin(3)`，`role_required('auditor')` 对 admin 同样放行。
**每次资源操作都必须再校验归属**（`item.seller_id == g.user.id`），不得只靠前端隐藏按钮。

## 8. 编码规范

- 全部函数写类型标注；公开方法写一句中文 docstring 说明业务规则。
- 命名：`snake_case`，布尔值用 `is_/has_/can_` 前缀。
- 单函数不超过 50 行，超了就拆到 service。
- 异常统一用 `app/utils/errors.py` 的 `BusinessError`，路由层捕获后 flash 提示，禁止 500 裸奔。
- 所有写操作必须 POST + CSRF token；金额、库存、状态一律在服务端二次校验。
- 用户输入输出 Jinja2 自动转义，禁用 `|safe`（除富文本描述经过 `bleach` 白名单——本项目不引入富文本，纯文本换行处理）。

## 9. 运行与验证

```bash
.venv/Scripts/python.exe run.py                  # 启动 http://127.0.0.1:5000
.venv/Scripts/python.exe -m flask --app run init-db   # 建表
.venv/Scripts/python.exe db/seed.py               # 灌演示数据
.venv/Scripts/python.exe -m pytest -q             # 跑测试
```

演示账号见 `README.md`。改完任何代码必须重跑 pytest，并实际点一遍涉及页面。

## 10. 禁止事项

- 不引入 ORM、前端框架、CDN、构建工具
- 不物理删除业务数据
- 不把密钥写进代码（`instance/secret_key` 自动生成）
- 不在路由层写 SQL 或改状态字段
- 不为了跑通而吞异常、注释掉校验
