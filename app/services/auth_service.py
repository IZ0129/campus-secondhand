"""认证相关的业务规则：注册、登录、改密、资料维护。"""
from ..models.user import UserRepository
from ..utils.errors import BusinessError
from ..utils.security import hash_password, verify_password
from ..utils.validators import (
    optional_text,
    require_text,
    validate_password,
    validate_phone,
    validate_student_no,
)


def register(student_no: str, nickname: str, password: str, confirm: str,
             email: str = "", phone: str = "", campus: str = "") -> int:
    """注册学生账号。学号唯一，密码两次一致且复杂度达标。"""
    student_no = validate_student_no(student_no)
    nickname = require_text(nickname, "昵称", 2, 20)
    if password != confirm:
        raise BusinessError("两次输入的密码不一致", "确认密码")
    validate_password(password)
    email = optional_text(email, "邮箱", 60)
    phone = validate_phone(phone)
    campus = optional_text(campus, "校区", 30)

    if UserRepository.get_by_student_no(student_no):
        raise BusinessError("该学号已注册，请直接登录", "学号")

    return UserRepository.create(
        student_no=student_no,
        nickname=nickname,
        password_hash=hash_password(password),
        email=email,
        phone=phone,
        campus=campus,
        role="student",
    )


def authenticate(student_no: str, password: str):
    """校验账号密码，返回用户行；失败抛业务异常（不区分账号不存在与密码错误）。"""
    student_no = (student_no or "").strip()
    if not student_no or not password:
        raise BusinessError("请输入学号和密码")
    user = UserRepository.get_by_student_no(student_no)
    if user is None or not verify_password(password, user["password_hash"]):
        raise BusinessError("学号或密码错误")
    if user["status"] != "active":
        raise BusinessError("该账号已被封禁，请联系管理员")
    return user


def change_password(user_id: int, old_password: str, new_password: str, confirm: str):
    user = UserRepository.get_by_id(user_id)
    if user is None:
        raise BusinessError("账号不存在")
    if not verify_password(old_password, user["password_hash"]):
        raise BusinessError("原密码不正确", "原密码")
    if new_password != confirm:
        raise BusinessError("两次输入的新密码不一致", "确认密码")
    if new_password == old_password:
        raise BusinessError("新密码不能与原密码相同", "新密码")
    validate_password(new_password)
    UserRepository.update_password(user_id, hash_password(new_password))


def update_profile(user_id: int, nickname: str, email: str, phone: str, campus: str) -> None:
    nickname = require_text(nickname, "昵称", 2, 20)
    email = optional_text(email, "邮箱", 60)
    phone = validate_phone(phone)
    campus = optional_text(campus, "校区", 30)
    UserRepository.update_profile(user_id, nickname, email, phone, campus)


def get_profile(user_id: int):
    return UserRepository.get_public(user_id)
