"""核心交易链路：注册 → 发布 → 审核 → 下单 → 确认 → 收货 → 评价。

这是课程要求的「业务流程完整性」验证，必须端到端跑通。
"""
import io

from conftest import get_token, register


def _publish(client, title="九成新台灯"):
    data = {
        "_csrf": get_token(client, "/item/publish"),
        "title": title,
        "category_id": "3",
        "condition_level": "good",
        "price": "35",
        "original_price": "99",
        "campus": "东校区",
        "trade_place": "图书馆门口",
        "description": "用了一年，功能正常，无磕碰，可以当面验货。",
        "images": (io.BytesIO(b"fake-jpeg-bytes"), "lamp.jpg"),
        "action": "publish",
    }
    return client.post("/item/publish", data=data, content_type="multipart/form-data",
                       follow_redirects=True)


def test_full_trade_flow(app):
    seller = app.test_client()
    buyer = app.test_client()
    auditor = app.test_client()

    # 1. 注册三个角色
    assert "注册成功" in register(seller, "20230001", "卖家小陈").get_data(as_text=True)
    assert "注册成功" in register(buyer, "20230002", "买家小王").get_data(as_text=True)
    assert "注册成功" in register(auditor, "20230003", "审核小刘").get_data(as_text=True)

    # 2. 卖家发布商品 -> 待审核，市集不展示
    resp = _publish(seller)
    assert resp.status_code == 200
    html = seller.get("/user/items").get_data(as_text=True)
    assert "待审核" in html

    with app.app_context():
        from app.db import query_one
        item = query_one("SELECT * FROM items WHERE title = ?", ("九成新台灯",))
        assert item is not None
        item_id = item["id"]
        assert item["status"] == "pending"

    # 3. 审核员通过 -> 上架
    with app.app_context():
        from app.db import query_one, execute
        execute("UPDATE users SET role = 'auditor' WHERE student_no = '20230003'")
    token = get_token(auditor, "/admin/items?status=pending")
    resp = auditor.post(f"/admin/items/{item_id}/approve",
                        data={"_csrf": token}, follow_redirects=True)
    assert "已通过审核" in resp.get_data(as_text=True)

    with app.app_context():
        from app.db import query_one
        assert query_one("SELECT status FROM items WHERE id = ?", (item_id,))["status"] == "on_sale"

    # 4. 买家下单 -> 商品锁定
    token = get_token(buyer, f"/item/{item_id}")
    resp = buyer.post(f"/item/{item_id}/order",
                      data={"_csrf": token, "remark": "今天下午图书馆见"},
                      follow_redirects=True)
    assert "下单成功" in resp.get_data(as_text=True)

    with app.app_context():
        from app.db import query_one
        order = query_one("SELECT * FROM orders WHERE item_id = ?", (item_id,))
        order_id = order["id"]
        assert order["status"] == "created"
        assert query_one("SELECT status FROM items WHERE id = ?", (item_id,))["status"] == "locked"

    # 5. 另一买家再下单 -> 必须失败
    other = app.test_client()
    register(other, "20230004", "路人小张")
    token = get_token(other, f"/item/{item_id}")
    resp = other.post(f"/item/{item_id}/order", data={"_csrf": token}, follow_redirects=True)
    assert "不可购买" in resp.get_data(as_text=True) or "已被下单" in resp.get_data(as_text=True)

    # 6. 卖家确认
    token = get_token(seller, "/order/my?side=sell")
    resp = seller.post(f"/order/{order_id}/confirm", data={"_csrf": token}, follow_redirects=True)
    assert "已确认订单" in resp.get_data(as_text=True)

    # 7. 买家确认收货 -> 商品已售出
    token = get_token(buyer, "/order/my?side=buy")
    resp = buyer.post(f"/order/{order_id}/complete", data={"_csrf": token}, follow_redirects=True)
    assert "交易完成" in resp.get_data(as_text=True)

    with app.app_context():
        from app.db import query_one
        assert query_one("SELECT status FROM orders WHERE id = ?", (order_id,))["status"] == "completed"
        assert query_one("SELECT status FROM items WHERE id = ?", (item_id,))["status"] == "sold"

    # 8. 买家评价 5 星 -> 卖家信用分 +2，且不能重复评价
    with app.app_context():
        from app.db import query_one
        order_no = query_one("SELECT order_no FROM orders WHERE id = ?", (order_id,))["order_no"]
        # 交易完成时双方各 +1
        assert query_one(
            "SELECT credit_score FROM users WHERE student_no = '20230001'")["credit_score"] == 101

    token = get_token(buyer, f"/order/detail/{order_no}")
    resp = buyer.post(f"/order/{order_id}/review",
                      data={"_csrf": token, "rating": "5", "content": "台灯很好用"},
                      follow_redirects=True)
    assert "评价已提交" in resp.get_data(as_text=True)

    with app.app_context():
        from app.db import query_one
        credit = query_one(
            "SELECT credit_score FROM users WHERE student_no = '20230001'")["credit_score"]
        assert credit == 103          # 完成交易 +1，五星好评再 +2
        review_count = query_one(
            "SELECT COUNT(*) AS c FROM reviews WHERE order_id = ?", (order_id,))["c"]
        assert review_count == 1

    resp = buyer.post(f"/order/{order_id}/review",
                      data={"_csrf": get_token(buyer, "/user/profile"), "rating": "5"},
                      follow_redirects=True)
    assert "已经评价过" in resp.get_data(as_text=True)


def test_seller_gets_notification_after_order(app):
    seller = app.test_client()
    buyer = app.test_client()
    register(seller, "20230011", "卖家甲")
    register(buyer, "20230012", "买家乙")

    _publish(seller, "闲置计算器")
    with app.app_context():
        from app.db import query_one, execute
        item_id = query_one("SELECT id FROM items WHERE title = ?", ("闲置计算器",))["id"]
        execute("UPDATE items SET status = 'on_sale' WHERE id = ?", (item_id,))

    token = get_token(buyer, f"/item/{item_id}")
    buyer.post(f"/item/{item_id}/order", data={"_csrf": token}, follow_redirects=True)

    html = seller.get("/user/messages").get_data(as_text=True)
    assert "收到新订单" in html
    assert "闲置计算器" in html
