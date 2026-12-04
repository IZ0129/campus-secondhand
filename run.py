"""启动入口：python run.py

开发时默认开启调试与热重载；设置 FLASK_DEBUG=0 可关闭（用于自动化测试或演示）。
"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(host="127.0.0.1", port=5000, debug=debug, use_reloader=debug)
