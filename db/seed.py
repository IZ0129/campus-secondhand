"""演示数据初始化。

用法：.venv/Scripts/python.exe db/seed.py
会重建数据库并写入 3 类角色、8 个分类、19 件商品（15 件在售）、
3 笔订单、4 条评价、2 条举报与站内信。

图片位于 app/static/uploads/item-XX.jpg，均来自 Pexels 免费图库。
"""
import glob
import os
import sys
from datetime import datetime, timedelta

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

from app import create_app                      # noqa: E402
from app.db import get_db                        # noqa: E402
from app.utils.security import hash_password     # noqa: E402
from app.utils.timeutil import FMT               # noqa: E402

CATEGORIES = [
    ("教材书籍", "书", 1),
    ("电子数码", "电", 2),
    ("生活用品", "生", 3),
    ("运动器材", "动", 4),
    ("服饰鞋包", "衣", 5),
    ("自行车", "车", 6),
    ("乐器", "乐", 7),
    ("其他", "其", 8),
]

# (学号, 昵称, 密码, 角色, 校区, 信用分)
USERS = [
    ("20210000", "系统管理员", "Admin123", "admin", "东校区", 150),
    ("20210001", "审核员小林", "Auditor123", "auditor", "东校区", 130),
    ("20210002", "陈屿", "Student123", "student", "东校区", 118),
    ("20210003", "李知遥", "Student123", "student", "西校区", 109),
    ("20210004", "王沐", "Student123", "student", "南校区", 98),
    ("20210005", "赵一鸣", "Student123", "student", "东校区", 122),
    ("20210006", "周雨桐", "Student123", "student", "西校区", 92),
    ("20210007", "孙予安", "Student123", "student", "南校区", 108),
]

# 索引 0-14 为在售；15-19 为已售出 / 交易中 / 已下架 / 待审核，用于演示订单、举报与审核链路
ITEMS = [
    dict(title="九成新《数据结构（C语言版）》教材", cat=0, price=25, original=45,
         condition="good", campus="东校区", place="图书馆一楼大厅", status="on_sale",
         seller=2, image="01",
         desc="大二上学期用过，书角有轻微翻阅痕迹，内页干净无笔记。\n附赠配套习题册，考研或补考都用得上，可小刀。"),
    dict(title="考研英语真题 + 手写笔记", cat=0, price=30, original=68,
         condition="good", campus="西校区", place="西区自习室", status="on_sale",
         seller=3, image="02",
         desc="真题刷了两遍，笔记写在活页纸上，一起打包出。\n阅读部分的解题思路都标出来了，适合基础一般的同学。"),
    dict(title="戴尔 24 寸显示器 1080P", cat=1, price=400, original=799,
         condition="good", campus="东校区", place="东区 5 号楼楼下", status="on_sale",
         seller=2, image="03",
         desc="换了带鱼屏淘汰下来的，1080P 60Hz，无坏点无亮点。\n带 HDMI 线和电源适配器，可以当场通电验货。"),
    dict(title="机械键盘 87 键 彩色键帽", cat=1, price=120, original=299,
         condition="like_new", campus="南校区", place="南苑 3 号楼", status="on_sale",
         seller=5, image="04",
         desc="红轴，敲字很轻，宿舍用不吵。键帽是自己换的彩色款，原装键帽也一并送。\n用了一个学期，无失灵按键。"),
    dict(title="宿舍小冰箱 50L", cat=2, price=180, original=400,
         condition="good", campus="南校区", place="南苑 6 号楼楼下", status="on_sale",
         seller=6, image="07",
         desc="毕业清仓，制冷正常，冷藏室能放六七瓶饮料。\n外观有轻微划痕，不影响使用，需要自己搬走，可以帮忙抬到楼下。"),
    dict(title="玻璃冷水壶 1.5L", cat=2, price=15, original=39,
         condition="like_new", campus="东校区", place="东区食堂门口", status="on_sale",
         seller=3, image="08",
         desc="买来泡柠檬水用的，用了不到十次。\n壶身无磕碰，滤网齐全，可以直接装开水。"),
    dict(title="黑白帆布鞋 42 码", cat=4, price=80, original=299,
         condition="good", campus="西校区", place="西区快递站", status="on_sale",
         seller=2, image="11",
         desc="经典款，买大了半码只穿过几次。\n鞋底磨损很轻，鞋面洗过一次，没有开胶。"),
    dict(title="捷安特通勤自行车 26 寸", cat=5, price=350, original=899,
         condition="fair", campus="东校区", place="东门车棚", status="on_sale",
         seller=6, image="12",
         desc="骑了两年，链条上个月刚换过，刹车和变速都正常。\n车锁一起送，校内代步很够用，建议先来看车再决定。"),
    dict(title="尤克里里 23 寸 单板", cat=6, price=120, original=260,
         condition="like_new", campus="东校区", place="艺术楼门口", status="on_sale",
         seller=3, image="13",
         desc="社团招新时买的，后来没坚持学下去。\n琴身无磕碰，音准正常，送琴包和一本入门教材。"),
    dict(title="复古行李箱 24 寸", cat=7, price=90, original=260,
         condition="fair", campus="南校区", place="南苑 1 号楼", status="on_sale",
         seller=6, image="14",
         desc="皮质复古款，托运过几次，表面有划痕和磨损，拉链和轮子都正常。\n适合不介意旧痕迹的同学。"),
    dict(title="白色帆布双肩包", cat=4, price=45, original=129,
         condition="good", campus="西校区", place="西区图书馆", status="on_sale",
         seller=2, image="15",
         desc="能装下 14 寸笔记本，肩带完好。\n背带底部有点泛黄，已经洗过，介意的慎拍。"),
    dict(title="斯伯丁篮球 7 号 室外款", cat=3, price=70, original=150,
         condition="good", campus="东校区", place="东区篮球场", status="on_sale",
         seller=5, image="10",
         desc="打过一个赛季，表皮略有磨损但不影响手感。\n已经打好气，下午球场直接试。"),
    dict(title="美的电饭煲 3L 宿舍用", cat=2, price=65, original=159,
         condition="good", campus="南校区", place="南苑 2 号楼", status="on_sale",
         seller=7, image="16",
         desc="煮饭、煮粥都正常，内胆有几道轻微划痕，不影响使用。\n宿舍限电 800W 以下可以用，附赠量米杯。"),
    dict(title="罗技无线鼠标 M330", cat=1, price=45, original=99,
         condition="like_new", campus="东校区", place="东区 5 号楼楼下", status="on_sale",
         seller=2, image="17",
         desc="静音按键，用了一个月换游戏鼠标了。\n含 USB 接收器和一节电池，宿舍晚上用不吵人。"),
    dict(title="瑜伽垫 + 哑铃一对", cat=3, price=35, original=89,
         condition="good", campus="东校区", place="体育馆门口", status="on_sale",
         seller=5, image="18",
         desc="垫子 6mm 厚，卷起来带绑带，哑铃是 2kg 一对。\n练了两个月，垫面干净，无破损。"),

    # ---- 以下不在市集展示，用于订单、举报与后台演示 ----
    dict(title="AirPods 二代 无线耳机", cat=1, price=280, original=999,
         condition="good", campus="西校区", place="西门快递站", status="sold",
         seller=3, image="05",
         desc="换手机后闲置，左右耳电池正常，已重置。"),
    dict(title="黑色金属护眼台灯", cat=2, price=35, original=99,
         condition="good", campus="东校区", place="东区 5 号楼楼下", status="sold",
         seller=2, image="06",
         desc="三档亮度，USB 供电，灯管无频闪，功能正常。"),
    dict(title="羽毛球拍一对 送三个球", cat=3, price=60, original=129,
         condition="good", campus="东校区", place="体育馆羽毛球场", status="locked",
         seller=2, image="09",
         desc="打了一个学期，线还是原装线，手胶换过一次，两支一起出。"),
    dict(title="老式落地电风扇", cat=2, price=40, original=129,
         condition="fair", campus="西校区", place="西区 3 号楼", status="off_shelf",
         seller=6, image="19",
         desc="风力很大，就是声音有点吵，适合放客厅。"),

    # 待审核：让审核台有可操作对象
    dict(title="桌面小风扇 USB 静音款", cat=2, price=25, original=59,
         condition="good", campus="东校区", place="东区 3 号楼", status="pending",
         seller=7, image="19",
         desc="USB 供电，三档风速，放桌上不占地方。\n用了一个夏天，风力正常，扇叶已擦干净。"),
]

# (商品索引, 留言人索引, 内容, 回复目标在本列表中的位置)
COMMENTS = [
    (0, 3, "同学你好，书里有划线或者笔记吗？", None),
    (0, 2, "没有划线，只有目录页写了个名字，可以擦掉。", 0),
    (0, 5, "20 可以的话我今天下午就来拿。", None),
    (1, 6, "笔记是全的吗？想看下阅读部分的整理。", None),
    (2, 4, "显示器有坏点吗？能带笔记本过去测一下吗？", None),
    (2, 2, "无坏点，带 HDMI 线来就能测，晚上七点后都在。", 4),
    (3, 7, "键盘是什么轴的？", None),
    (4, 3, "冰箱噪音大不大？宿舍晚上能用吗？", None),
    (6, 7, "鞋码偏大还是偏小？", None),
    (7, 5, "车子能骑到南校区吗，续航怎么样哈哈", None),
    (8, 6, "尤克里里带包吗？", None),
    (9, 4, "箱子轮子还顺吗？", None),
    (11, 6, "球是什么时候买的？气足不足？", None),
    (12, 3, "电饭煲内胆有划痕吗？", None),
    (13, 5, "鼠标按键有双击问题吗？", None),
]


def seed() -> None:
    app = create_app()
    with app.app_context():
        db = get_db()
        schema_path = os.path.join(BASE_DIR, "db", "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as fp:
            db.executescript(fp.read())

        upload_dir = app.config["UPLOAD_FOLDER"]
        for pattern in ("seed-*.svg", "A_*.png"):
            for path in glob.glob(os.path.join(upload_dir, pattern)):
                try:
                    os.remove(path)
                except OSError:
                    pass

        now = datetime.now()
        category_ids, user_ids, item_ids = [], [], []

        for name, icon, sort_order in CATEGORIES:
            cur = db.execute(
                "INSERT INTO categories (name, icon, sort_order, is_active) VALUES (?, ?, ?, 1)",
                (name, icon, sort_order),
            )
            category_ids.append(cur.lastrowid)

        for index, (student_no, nickname, password, role, campus, credit) in enumerate(USERS):
            created = (now - timedelta(days=70 - index * 4)).strftime(FMT)
            cur = db.execute(
                "INSERT INTO users (student_no, nickname, password_hash, email, phone, campus, "
                "role, status, credit_score, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?)",
                (student_no, nickname, hash_password(password),
                 f"{student_no}@campus.edu.cn", "1380000" + student_no[-4:],
                 campus, role, credit, created, created),
            )
            user_ids.append(cur.lastrowid)

        for index, item in enumerate(ITEMS):
            created = (now - timedelta(hours=index * 8 + 2, minutes=index * 3)).strftime(FMT)
            cur = db.execute(
                "INSERT INTO items (seller_id, category_id, title, description, price, "
                "original_price, condition_level, campus, trade_place, status, view_count, "
                "reject_reason, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, '', ?, ?)",
                (user_ids[item["seller"]], category_ids[item["cat"]], item["title"],
                 item["desc"], item["price"] * 100, item["original"] * 100,
                 item["condition"], item["campus"], item["place"], item["status"],
                 22 + (index * 37) % 186, created, created),
            )
            item_id = cur.lastrowid
            item_ids.append(item_id)
            db.execute(
                "INSERT INTO item_images (item_id, path, sort_order) VALUES (?, ?, 0)",
                (item_id, f"/static/uploads/item-{item['image']}.jpg"),
            )

        comment_ids = []
        for offset, (item_idx, user_idx, content, parent_local) in enumerate(COMMENTS):
            created = (now - timedelta(days=3, hours=-offset * 2)).strftime(FMT)
            parent_id = comment_ids[parent_local] if parent_local is not None else None
            cur = db.execute(
                "INSERT INTO comments (item_id, user_id, parent_id, content, status, created_at) "
                "VALUES (?, ?, ?, ?, 'visible', ?)",
                (item_ids[item_idx], user_ids[user_idx], parent_id, content, created),
            )
            comment_ids.append(cur.lastrowid)

        def add_order(item_idx, buyer_idx, seller_idx, status, remark,
                      created_at, confirmed_at=None, completed_at=None, amount=None):
            price = amount if amount is not None else ITEMS[item_idx]["price"] * 100
            closed = completed_at if status == "completed" else None
            cur = db.execute(
                "INSERT INTO orders (order_no, item_id, buyer_id, seller_id, amount, status, "
                "buyer_remark, created_at, confirmed_at, completed_at, closed_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (f"SH{created_at[:10].replace('-', '')}{400000 + item_idx}{buyer_idx}",
                 item_ids[item_idx], user_ids[buyer_idx], user_ids[seller_idx],
                 price, status, remark, created_at, confirmed_at, completed_at, closed),
            )
            return cur.lastrowid

        def add_review(order_id, from_idx, to_idx, rating, content, created_at):
            db.execute(
                "INSERT INTO reviews (order_id, from_user_id, to_user_id, rating, content, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (order_id, user_ids[from_idx], user_ids[to_idx], rating, content, created_at),
            )

        # 订单 A：陈屿买李知遥的 AirPods（已完成，双向评价）
        a_created = (now - timedelta(days=8)).strftime(FMT)
        a_confirmed = (now - timedelta(days=8, hours=-4)).strftime(FMT)
        a_done = (now - timedelta(days=7)).strftime(FMT)
        order_a = add_order(15, 2, 3, "completed", "周四下午西门快递站可以吗，我带现金",
                            a_created, a_confirmed, a_done)
        add_review(order_a, 2, 3, 5, "耳机跟描述一致，电池也耐用，卖家很守时。", a_done)
        add_review(order_a, 3, 2, 5, "买家提前到了，交易很顺利。", a_done)

        # 订单 B：赵一鸣买陈屿的台灯（已完成，双向评价）
        b_created = (now - timedelta(days=5)).strftime(FMT)
        b_confirmed = (now - timedelta(days=5, hours=-2)).strftime(FMT)
        b_done = (now - timedelta(days=4)).strftime(FMT)
        order_b = add_order(16, 5, 2, "completed", "晚上七点后都在宿舍，随时可以来拿",
                            b_created, b_confirmed, b_done)
        add_review(order_b, 5, 2, 5, "台灯很亮，卖家还送了个灯泡，人很好。", b_done)
        add_review(order_b, 2, 5, 5, "买家很爽快，见面就成交了。", b_done)

        # 订单 C：王沐买陈屿的羽毛球拍（待卖家确认）
        c_created = (now - timedelta(hours=6)).strftime(FMT)
        add_order(17, 4, 2, "created", "明天中午体育馆可以吗，我想先试试拍子",
                  c_created)

        # 举报 1：已受理（李知遥举报周雨桐的电风扇，商品已下架）
        db.execute(
            "INSERT INTO reports (reporter_id, target_type, target_id, reason, description, "
            "status, handler_id, handle_note, created_at, handled_at) "
            "VALUES (?, 'item', ?, '虚假信息', '实物噪声特别大，描述里完全没提，见面才知道', "
            "'accepted', ?, '已核实，商品强制下架并要求卖家整改', ?, ?)",
            (user_ids[3], item_ids[18], user_ids[1],
             (now - timedelta(days=3)).strftime(FMT),
             (now - timedelta(days=2)).strftime(FMT)),
        )

        # 举报 2：待处理（周雨桐举报李知遥的尤克里里）
        db.execute(
            "INSERT INTO reports (reporter_id, target_type, target_id, reason, description, "
            "status, created_at) VALUES (?, 'item', ?, '价格欺诈', '标价 120，私聊说 150 才卖', "
            "'pending', ?)",
            (user_ids[6], item_ids[8], (now - timedelta(hours=5)).strftime(FMT)),
        )

        notices = [
            (user_ids[2], "review", "收到新的交易评价", "赵一鸣 给了你 5 星评价。",
             "/user/reviews", 0),
            (user_ids[2], "review", "收到新的交易评价", "李知遥 给了你 5 星评价。",
             "/user/reviews", 1),
            (user_ids[2], "order", "收到新订单",
             "王沐 对你的商品「羽毛球拍一对 送三个球」下单了，请及时确认。",
             "/order/my?side=sell", 0),
            (user_ids[2], "order", "交易已完成",
             "你与 赵一鸣 的「黑色金属护眼台灯」交易已完成，欢迎评价对方。",
             "/order/my?side=sell", 1),
            (user_ids[2], "audit", "商品审核通过",
             "你发布的「罗技无线鼠标 M330」已通过审核，现已上架展示。",
             f"/item/{item_ids[13]}", 1),
            (user_ids[3], "report", "举报已受理",
             "你提交的举报已受理。处置结果：商品已下架", "/user/reports", 1),
            (user_ids[3], "review", "收到新的交易评价", "陈屿 给了你 5 星评价。",
             "/user/reviews", 1),
            (user_ids[6], "report", "商品被下架",
             "你的商品「老式落地电风扇」因举报被下架：已核实，商品强制下架并要求卖家整改",
             "/user/items", 0),
            (user_ids[4], "order", "等待卖家确认",
             "你对「羽毛球拍一对 送三个球」的订单已提交，卖家确认后即可约定交易。",
             "/order/my?side=buy", 0),
            (user_ids[7], "audit", "商品审核通过",
             "你发布的「美的电饭煲 3L 宿舍用」已通过审核，现已上架展示。",
             f"/item/{item_ids[12]}", 1),
        ]
        for i, (user_id, type_, title, content, link, is_read) in enumerate(notices):
            db.execute(
                "INSERT INTO notifications (user_id, type, title, content, link, is_read, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (user_id, type_, title, content, link, is_read,
                 (now - timedelta(hours=3 + i)).strftime(FMT)),
            )

        logs = [
            (user_ids[1], "approve_item", "item", item_ids[2], "戴尔 24 寸显示器 1080P", 6),
            (user_ids[1], "approve_item", "item", item_ids[13], "罗技无线鼠标 M330", 3),
            (user_ids[1], "approve_item", "item", item_ids[12], "美的电饭煲 3L 宿舍用", 2),
            (user_ids[1], "handle_report", "report", 1,
             "商品#19 举报成立：已核实，商品强制下架并要求卖家整改", 2),
        ]
        for operator, action, target_type, target_id, detail, days_ago in logs:
            db.execute(
                "INSERT INTO audit_logs (operator_id, action, target_type, target_id, detail, "
                "created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (operator, action, target_type, target_id, detail,
                 (now - timedelta(days=days_ago)).strftime(FMT)),
            )

        db.commit()

        on_sale = sum(1 for i in ITEMS if i["status"] == "on_sale")
        print("演示数据已写入")
        print(f"  分类 {len(category_ids)} 个 / 用户 {len(user_ids)} 位 / 商品 {len(item_ids)} 件"
              f"（在售 {on_sale} 件）")
        print("  订单 3 笔（已完成 2、待确认 1） / 评价 4 条 / 举报 2 条 / 留言 "
              f"{len(COMMENTS)} 条")
        print("  管理员      20210000 / Admin123")
        print("  审核员      20210001 / Auditor123")
        print("  学生（卖家）20210002 / Student123  陈屿")
        print("  学生        20210003 / Student123  李知遥")
        print("  学生（买家）20210004 / Student123  王沐")


if __name__ == "__main__":
    seed()
