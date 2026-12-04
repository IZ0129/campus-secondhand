"""应用工厂。

职责：装配蓝图、请求钩子、错误页与 CLI 命令，不承载任何业务逻辑。
"""
import os
import time

from flask import Flask, flash, g, redirect, render_template, request, url_for

from config import Config
from . import db
from .utils.errors import BusinessError
from .utils.filters import register_filters
from .utils.security import load_current_user, validate_csrf

# 订单超时清理的节流时间戳（进程级），避免每个请求都扫表
_last_expire_check = 0.0
EXPIRE_CHECK_INTERVAL = 60


def create_app(config_object=Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    register_filters(app)
    _register_blueprints(app)
    _register_hooks(app)
    _register_error_handlers(app)
    _register_cli(app)
    _register_context(app)
    return app


def _register_blueprints(app: Flask) -> None:
    from .routes.admin import bp as admin_bp
    from .routes.auth import bp as auth_bp
    from .routes.item import bp as item_bp
    from .routes.order import bp as order_bp
    from .routes.user import bp as user_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(item_bp)
    app.register_blueprint(order_bp)
    app.register_blueprint(user_bp)
    app.register_blueprint(admin_bp)


def _register_hooks(app: Flask) -> None:
    @app.before_request
    def _load_user_and_protect() -> None:
        load_current_user()
        if request.method == "POST":
            validate_csrf()
        if request.endpoint != "static":
            _maybe_expire_orders(app)

    def _maybe_expire_orders(app: Flask) -> None:
        global _last_expire_check
        now = time.time()
        if now - _last_expire_check < EXPIRE_CHECK_INTERVAL:
            return
        _last_expire_check = now
        from .services import order_service
        try:
            order_service.expire_stale_orders()
        except Exception:                      # 清理失败不能阻断正常请求
            app.logger.exception("订单超时清理失败")


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(BusinessError)
    def _handle_business_error(exc: BusinessError):
        flash(exc.message, "error")
        back = request.referrer or ""
        if not back.startswith(request.host_url):
            back = url_for("item.index")
        return redirect(back)

    @app.errorhandler(400)
    def _bad_request(exc):
        return render_template("error.html", code=400, title="请求无效",
                               message=getattr(exc, "description", "请求参数有误")), 400

    @app.errorhandler(403)
    def _forbidden(exc):
        return render_template("error.html", code=403, title="没有访问权限",
                               message="当前账号无权访问该页面"), 403

    @app.errorhandler(404)
    def _not_found(exc):
        return render_template("error.html", code=404, title="页面不存在",
                               message="你要找的商品或页面可能已被删除"), 404

    @app.errorhandler(413)
    def _too_large(exc):
        return render_template("error.html", code=413, title="文件过大",
                               message="单次上传不能超过 5MB"), 413

    @app.errorhandler(500)
    def _server_error(exc):
        app.logger.exception("服务器内部错误")
        return render_template("error.html", code=500, title="服务器开小差了",
                               message="请稍后重试，或联系管理员"), 500


def _register_context(app: Flask) -> None:
    @app.context_processor
    def _inject_globals():
        from .models.notification import NotificationRepository
        user = g.get("user")
        unread = NotificationRepository.count_unread(user["id"]) if user else 0
        return {
            "unread_count": unread,
            "site_name": "校园二手市场",
        }


def _register_cli(app: Flask) -> None:
    import click

    @app.cli.command("init-db")
    def init_db_command():
        """重建数据库表结构（会清空全部数据）。"""
        root = os.path.dirname(app.root_path)
        schema_path = os.path.join(root, "db", "schema.sql")
        with open(schema_path, "r", encoding="utf-8") as fp:
            db.get_db().executescript(fp.read())
        click.echo("数据库已初始化：db/campus_market.db")
