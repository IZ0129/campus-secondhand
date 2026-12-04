"""应用配置。

密钥不写入代码：首次启动时在 instance/secret_key 生成并复用，
避免把 SECRET_KEY 提交进 Git 历史。
"""
import os
import secrets

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")


def _load_or_create_secret() -> str:
    """读取本地密钥文件，不存在则生成。"""
    os.makedirs(INSTANCE_DIR, exist_ok=True)
    path = os.path.join(INSTANCE_DIR, "secret_key")
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as fp:
            key = fp.read().strip()
            if key:
                return key
    key = secrets.token_hex(32)
    with open(path, "w", encoding="utf-8") as fp:
        fp.write(key)
    return key


class Config:
    SECRET_KEY = _load_or_create_secret()
    DATABASE = os.path.join(BASE_DIR, "db", "campus_market.db")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "app", "static", "uploads")
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024          # 单次请求上限 5MB
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}
    MAX_IMAGES_PER_ITEM = 4
    PER_PAGE = 12                                  # 商品列表每页条数
    ORDER_EXPIRE_HOURS = 24                        # 卖家未确认自动取消
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    JSON_AS_ASCII = False
