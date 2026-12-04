"""pytest 公共夹具：每个测试使用独立的临时数据库与上传目录。"""
import os
import re
import sys
import tempfile

import pytest

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from app import create_app          # noqa: E402
from app.db import get_db            # noqa: E402
from config import Config            # noqa: E402


@pytest.fixture()
def app():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    upload_dir = tempfile.mkdtemp(prefix="uploads-")

    class TestConfig(Config):
        TESTING = True
        SECRET_KEY = "test-secret-key"
        DATABASE = db_path
        UPLOAD_FOLDER = upload_dir

    application = create_app(TestConfig)
    with application.app_context():
        with open(os.path.join(BASE_DIR, "db", "schema.sql"), encoding="utf-8") as fp:
            get_db().executescript(fp.read())
        # 测试库需要基础分类，否则发布商品无法通过校验
        db = get_db()
        for name, icon, order in [
            ("教材书籍", "书", 1), ("电子数码", "电", 2), ("生活用品", "生", 3),
            ("运动器材", "动", 4), ("服饰鞋包", "衣", 5), ("自行车", "车", 6),
            ("乐器", "乐", 7), ("其他", "其", 8),
        ]:
            db.execute(
                "INSERT INTO categories (name, icon, sort_order, is_active) VALUES (?, ?, ?, 1)",
                (name, icon, order),
            )
        db.commit()

    yield application

    try:
        os.unlink(db_path)
    except OSError:
        pass


@pytest.fixture()
def client(app):
    return app.test_client()


def get_token(client, path="/auth/login") -> str:
    """从页面 HTML 中取出 CSRF token，模拟真实表单提交。"""
    html = client.get(path).get_data(as_text=True)
    match = re.search(r'name="_csrf" value="([^"]+)"', html)
    assert match, f"{path} 页面没有找到 CSRF token"
    return match.group(1)


def register(client, student_no="20230001", nickname="测试同学",
             password="Test1234", campus="东校区"):
    data = {
        "_csrf": get_token(client, "/auth/register"),
        "student_no": student_no,
        "nickname": nickname,
        "password": password,
        "confirm": password,
        "campus": campus,
        "email": f"{student_no}@campus.edu.cn",
        "phone": "",
    }
    return client.post("/auth/register", data=data, follow_redirects=True)


def login(client, student_no="20230001", password="Test1234"):
    data = {
        "_csrf": get_token(client, "/auth/login"),
        "student_no": student_no,
        "password": password,
    }
    return client.post("/auth/login", data=data, follow_redirects=True)
