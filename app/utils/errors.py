"""统一的业务异常。

service 层校验不通过时抛出，路由层捕获后转成 flash 提示，
避免把校验逻辑散落在控制器里，也避免 500 裸奔。
"""


class BusinessError(Exception):
    """业务规则不满足。message 直接展示给用户，必须是中文可读文案。"""

    def __init__(self, message: str, field: str = "") -> None:
        super().__init__(message)
        self.message = message
        self.field = field
