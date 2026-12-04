"""业务规则与安全边界：权限、CSRF、越权、举报处置、订单超时。"""
import io

from conftest import get_token, register


def _publish(client, title="测试商品", price="35"):
    data = {
        "_csrf": get_token(client, "/item/publish"),
        "title": title,
        "category_id": "3",
        "condition_level": "good",
        "price": price,
        "original_price": "99",
        "campus": "东校区",
        "trade_place": "图书馆门口",
        "description": "描述内容足够十个字符以上，用于通过校验。",
        "images": (io.BytesIO(b"fake"), "a.jpg"),
        "action": "publish",
    }
    return client.post("/item/publish", data=data, content_type="multipart/form-data",
                       follow_redirects=True)


def _make_item(app, seller_client, title="测试商品"):
    _publish(seller_client, title)
    with app.app_context():
        from app.db import query_one
        return query_one("SELECT * FROM items WHERE title = ?", (title,))["id"]


def _promote(app, student_no, role):
    with app.app_context():
        from app.db import execute
        execute("UPDATE users SET role = ? WHERE student_no = ?", (role, student_no))


def test_anonymous_cannot_publish(client):
    resp = client.get("/item/publish")
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]


def test_student_cannot_open_admin(app):
    student = app.test_client()
    register(student, "20230101", "普通学生")
    assert student.get("/admin/").status_code == 403
    assert student.get("/admin/users").status_code == 403


def test_csrf_required(client):
    resp = client.post("/auth/login", data={"student_no": "20210000", "password": "Admin123"})
    assert resp.status_code == 400


def test_cannot_edit_others_item(app):
    owner = app.test_client()
    stranger = app.test_client()
    register(owner, "20230111", "商品主人")
    register(stranger, "20230112", "路人")
    item_id = _make_item(app, owner, "别人的商品")

    resp = stranger.get(f"/item/{item_id}/edit")
    assert resp.status_code == 403


def test_report_flow_takes_item_off_shelf(app):
    seller = app.test_client()
    reporter = app.test_client()
    auditor = app.test_client()
    register(seller, "20230121", "卖家")
    register(reporter, "20230122", "举报人")
    register(auditor, "20230123", "审核员")
    _promote(app, "20230123", "auditor")

    item_id = _make_item(app, seller, "违规商品")
    with app.app_context():
        from app.db import execute
        execute("UPDATE items SET status = 'on_sale' WHERE id = ?", (item_id,))

    token = get_token(reporter, f"/item/{item_id}")
    resp = reporter.post(f"/item/{item_id}/report",
                         data={"_csrf": token, "reason": "虚假信息",
                               "description": "图片与实物不符"},
                         follow_redirects=True)
    assert "举报已提交" in resp.get_data(as_text=True)

    with app.app_context():
        from app.db import query_one
        report = query_one("SELECT * FROM reports WHERE target_id = ?", (item_id,))
        report_id = report["id"]
        assert report["status"] == "pending"

    token = get_token(auditor, "/admin/reports?status=pending")
    resp = auditor.post(f"/admin/reports/{report_id}/handle",
                        data={"_csrf": token, "decision": "accepted",
                              "note": "核实属实，商品下架"},
                        follow_redirects=True)
    assert "举报已处理" in resp.get_data(as_text=True)

    with app.app_context():
        from app.db import query_one
        assert query_one("SELECT status FROM items WHERE id = ?",
                         (item_id,))["status"] == "off_shelf"
        assert query_one("SELECT status FROM reports WHERE id = ?",
                         (report_id,))["status"] == "accepted"
        notice = query_one(
            "SELECT * FROM notifications WHERE user_id = ("
            "SELECT id FROM users WHERE student_no = '20230122') AND type = 'report'")
        assert notice is not None and "已受理" in notice["title"]


def test_duplicate_report_rejected(app):
    seller = app.test_client()
    reporter = app.test_client()
    register(seller, "20230131", "卖家二")
    register(reporter, "20230132", "举报人二")
    item_id = _make_item(app, seller, "重复举报商品")

    token = get_token(reporter, f"/item/{item_id}")
    reporter.post(f"/item/{item_id}/report",
                  data={"_csrf": token, "reason": "价格欺诈", "description": ""},
                  follow_redirects=True)

    token = get_token(reporter, "/user/profile")
    resp = reporter.post(f"/item/{item_id}/report",
                         data={"_csrf": token, "reason": "价格欺诈", "description": ""},
                         follow_redirects=True)
    assert "已举报过" in resp.get_data(as_text=True)


def test_expired_order_releases_item(app):
    seller = app.test_client()
    buyer = app.test_client()
    register(seller, "20230141", "卖家三")
    register(buyer, "20230142", "买家三")
    item_id = _make_item(app, seller, "超时商品")
    with app.app_context():
        from app.db import execute
        execute("UPDATE items SET status = 'on_sale' WHERE id = ?", (item_id,))

    token = get_token(buyer, f"/item/{item_id}")
    buyer.post(f"/item/{item_id}/order", data={"_csrf": token}, follow_redirects=True)

    with app.app_context():
        from app.db import execute, query_one
        from app.services import order_service
        order_id = query_one("SELECT id FROM orders WHERE item_id = ?", (item_id,))["id"]
        execute("UPDATE orders SET created_at = '2020-01-01 00:00:00' WHERE id = ?", (order_id,))
        assert order_service.expire_stale_orders() == 1
        assert query_one("SELECT status FROM orders WHERE id = ?",
                         (order_id,))["status"] == "cancelled"
        assert query_one("SELECT status FROM items WHERE id = ?",
                         (item_id,))["status"] == "on_sale"


def test_banned_user_loses_session(app):
    admin = app.test_client()
    victim = app.test_client()
    register(admin, "20230151", "管理员")
    register(victim, "20230152", "捣乱用户")
    _promote(app, "20230151", "admin")

    with app.app_context():
        from app.db import query_one
        victim_id = query_one(
            "SELECT id FROM users WHERE student_no = '20230152'")["id"]

    token = get_token(admin, "/admin/users")
    resp = admin.post(f"/admin/users/{victim_id}/ban",
                      data={"_csrf": token, "reason": "发布违规内容"},
                      follow_redirects=True)
    assert "账号已封禁" in resp.get_data(as_text=True)

    # 封禁后原会话立即失效，访问受保护页面会被跳转到登录
    resp = victim.get("/user/profile")
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]
