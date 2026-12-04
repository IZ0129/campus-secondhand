"""图片上传：白名单后缀 + UUID 重命名 + 数量限制。

不校验图片内容（避免引入 Pillow 依赖），但服务端不会把上传目录当代码执行，
且文件名完全由服务端生成，杜绝路径穿越与覆盖攻击。
"""
import os
import uuid

from flask import current_app
from werkzeug.datastructures import FileStorage
from werkzeug.utils import secure_filename

from .errors import BusinessError


def allowed_file(filename: str) -> bool:
    if "." not in filename:
        return False
    ext = filename.rsplit(".", 1)[1].lower()
    return ext in current_app.config["ALLOWED_EXTENSIONS"]


def save_images(files: list[FileStorage]) -> list[str]:
    """保存商品图片，返回可直接用于 <img src> 的相对路径列表。"""
    valid_files = [f for f in files if f and f.filename]
    limit = current_app.config["MAX_IMAGES_PER_ITEM"]
    if len(valid_files) > limit:
        raise BusinessError(f"最多上传 {limit} 张图片", "图片")

    upload_dir = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_dir, exist_ok=True)

    paths: list[str] = []
    for storage in valid_files:
        if not allowed_file(storage.filename):
            raise BusinessError("只支持 png / jpg / jpeg / gif / webp 格式", "图片")
        ext = secure_filename(storage.filename).rsplit(".", 1)[1].lower()
        name = f"{uuid.uuid4().hex}.{ext}"
        storage.save(os.path.join(upload_dir, name))
        paths.append(f"/static/uploads/{name}")
    return paths


def delete_images(paths: list[str]) -> None:
    """删除商品时清理物理文件，失败不影响业务（文件可能已不存在）。"""
    upload_dir = current_app.config["UPLOAD_FOLDER"]
    for path in paths:
        name = os.path.basename(path)
        target = os.path.join(upload_dir, name)
        try:
            if os.path.isfile(target):
                os.remove(target)
        except OSError:
            pass
