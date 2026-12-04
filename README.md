# 校园二手交易平台

面向校内学生的二手闲置交易系统。基于 Python Flask + SQLite，服务端渲染，零前端构建依赖，`python run.py` 即可运行。

核心不是「商品增删改查」，而是**带状态机的交易流程**、**三类角色的权限隔离**与**事件驱动的消息机制**。

## 功能清单

| 编号 | 功能 | 说明 |
|---|---|---|
| F1 | 注册登录与学号认证 | 学号唯一、scrypt 加盐哈希、会话重建防固定攻击 |
| F2 | 商品发布与管理 | 多图上传、分类成色、草稿保存、编辑、上下架、软删除 |
| F3 | 搜索与筛选 | 关键词、分类、成色、价格区间、四种排序、分页 |
| F4 | 留言咨询 | 商品下留言与回复，卖家标识，留言可被隐藏 |
| F5 | 订单交易 | 下单锁货 → 卖家确认 → 线下交易 → 买家收货 → 完成；可取消/拒绝 |
| F6 | 举报与审核 | 举报商品/用户/留言，审核员受理后自动处置并通知 |
| F7 | 消息通知 | 订单、审核、举报、评价、回复五类站内信，未读计数 |
| F8 | 管理员内容管理 | 用户封禁/解封/角色调整、分类维护、商品强制下架与恢复 |
| F9 | 个人中心 | 资料维护、我的发布、我买到的、我卖出的、举报记录 |
| F10 | 信用评价 | 一单一评、五星制，评分联动信用分（0~150） |

## 角色与权限

| 角色 | 权限范围 |
|---|---|
| 游客 | 浏览、搜索、查看商品详情与留言 |
| 学生 `student` | 发布商品、下单、留言、举报、评价、维护个人资料 |
| 审核员 `auditor` | 学生全部权限 + 商品审核、举报处理、强制下架 |
| 管理员 `admin` | 审核员全部权限 + 用户封禁/角色调整、分类管理、订单总览、审计日志 |

权限用角色等级实现（`student 1 < auditor 2 < admin 3`），资源级操作再校验归属，防止越权修改他人数据。

## 状态机

```
商品：draft / rejected / off_shelf ──提交审核──> pending
      pending ──通过──> on_sale ──被下单──> locked ──订单完成──> sold
      pending ──驳回──> rejected        on_sale ──下架──> off_shelf
      locked  ──订单关闭──> on_sale

订单：created ──卖家确认──> confirmed ──买家收货──> completed
      created ──买家取消──> cancelled   created ──卖家拒绝──> rejected
      confirmed ──买家取消──> cancelled

举报：pending ──受理──> accepted（商品下架 / 用户封禁 / 留言隐藏）
      pending ──驳回──> rejected
```

状态流转只允许在 `app/services/item_service.py` 与 `order_service.py` 中发生，且全部使用带原状态条件的 UPDATE，重复点击不会产生二次流转。

## 快速开始

```bash
# 1. 安装依赖（本项目只依赖 Flask）
python -m venv .venv
.venv/Scripts/python.exe -m pip install -r requirements.txt

# 2. 初始化数据库并写入演示数据
.venv/Scripts/python.exe db/seed.py

# 3. 启动
.venv/Scripts/python.exe run.py
# 打开 http://127.0.0.1:5000
```

仅建表不灌数据：`.venv/Scripts/python.exe -m flask --app run init-db`

关闭调试（演示或生产）：`FLASK_DEBUG=0 .venv/Scripts/python.exe run.py`

## 演示账号

| 角色 | 学号 | 密码 | 昵称 |
|---|---|---|---|
| 管理员 | 20210000 | Admin123 | 系统管理员 |
| 审核员 | 20210001 | Auditor123 | 审核员小林 |
| 学生（卖家） | 20210002 | Student123 | 陈屿 |
| 学生 | 20210003 | Student123 | 李知遥 |
| 学生（买家） | 20210004 | Student123 | 王沐 |
| 学生 | 20210005 | Student123 | 赵一鸣 |
| 学生 | 20210006 | Student123 | 周雨桐 |
| 学生 | 20210007 | Student123 | 孙予安 |

演示数据包含 15 件在售商品、1 件已售出商品、14 条留言、1 笔已完成订单（含双向评价）、1 条已处理举报与 6 条站内信。

## 界面说明

首页由四块组成：顶部主视觉区（搜索入口 + 实时统计 + 商品拼贴）、分类导航（带各分类在售数量）、筛选栏（分类 chip 与成色/价格/排序分区）、商品网格。

所有样式为手写 CSS（`app/static/css/main.css`），不引用任何 CDN 或外部字体，断网也能正常显示；商品图片已下载到本地 `app/static/uploads/`。

## 素材说明

- 商品图片来自 [Pexels](https://www.pexels.com/) 免费图库，按其许可用于非商业的课程演示场景，未修改原图内容，仅做了尺寸压缩。
- 图标为 CSS 绘制的文字徽标，未使用第三方图标库。
- 除此之外的代码、模板、样式均为本项目自行编写。

## 目录结构

```
app/
  __init__.py        应用工厂：蓝图、钩子、错误页、CLI
  db.py              SQLite 连接、查询助手、显式事务
  models/            Repository：只写 SQL
  services/          Service：业务规则与状态流转
  routes/            蓝图：auth / item / order / user / admin
  utils/             安全、校验、上传、分页、时间、过滤器
  templates/         Jinja2 模板（base.html 为唯一布局母版）
  static/            手写 CSS / 原生 JS / 上传目录
db/
  schema.sql         10 张表与索引
  seed.py            演示数据（含每件商品的 SVG 封面）
tests/               pytest 用例（交易链路、权限、举报、超时）
docs/                设计与测试补充材料
run.py               启动入口
```

## 数据库设计

10 张表：`users` `categories` `items` `item_images` `comments` `orders` `reports` `notifications` `reviews` `audit_logs`。

- 金额统一以「分」存整数，避免浮点误差
- 时间统一 `YYYY-MM-DD HH:MM:SS` 文本
- 商品与订单不做物理删除，保留交易凭证
- 举报表用部分唯一索引 `WHERE status = 'pending'` 防止重复举报

## 关键实现说明

**并发下单**：`order_service.create_order` 在 `BEGIN IMMEDIATE` 事务内执行 `UPDATE items SET status='locked' WHERE id=? AND status='on_sale'`，用受影响行数判断是否抢到商品，只有一个请求能成功，其余得到「手慢了」提示。

**订单超时**：卖家 24 小时未确认自动取消。不引入定时任务，在请求入口按 60 秒节流触发惰性清理，演示环境零额外进程。

**消息机制**：`notify_service` 只描述「什么事件产生什么文案」，业务代码不关心投递方式，后续换邮件/短信只需改这一层。

**安全**：全部写操作 POST + CSRF Token；密码 scrypt 哈希；Jinja2 自动转义；上传白名单 + UUID 重命名；登录后重建 session。

## 测试

```bash
.venv/Scripts/python.exe -m pytest -q
```

覆盖：完整交易链路（发布→审核→下单→确认→收货→评价）、并发重复下单拦截、越权编辑拦截、CSRF 校验、举报处置链路、订单超时释放、封禁后会话立即失效。

## 约定

代码分层与状态机约束见 `CLAUDE.md`。修改业务规则时先改 service 层的状态表，不要在路由层直接改状态字段。
