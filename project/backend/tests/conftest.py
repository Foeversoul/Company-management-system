"""pytest 配置与 fixtures"""
import pytest

from app.services.data_scope import CurrentUser


class FakeRedis:
    """内存版 Redis 客户端（async get/set），用于隔离测试，避免依赖真实 Redis"""

    def __init__(self):
        self._data: dict[str, str] = {}

    async def get(self, key: str) -> str | None:
        return self._data.get(key)

    async def set(self, key: str, value: str, ex: int | None = None) -> bool:
        self._data[key] = value
        return True

    async def delete(self, *keys: str) -> int:
        removed = sum(1 for k in keys if self._data.pop(k, None) is not None)
        return removed


@pytest.fixture
def fake_redis():
    """注入的内存版 Redis，替换 auth_service 中的全局 redis_client"""
    return FakeRedis()


@pytest.fixture
def make_user():
    """当前用户（CurrentUser）工厂"""

    def _make(role_code: str, user_id: int = 1, department: str | None = None) -> CurrentUser:
        return CurrentUser(
            user_id=user_id,
            role_id={"boss": 1, "finance": 2, "employee": 3}.get(role_code, 3),
            role_code=role_code,
            department=department,
            real_name="测试用户",
        )

    return _make


@pytest.fixture
def boss_user(make_user):
    """Boss 用户：全公司数据权限"""
    return make_user("boss")


@pytest.fixture
def finance_user(make_user):
    """财务用户：本部门 + 全公司工资权限"""
    return make_user("finance", department="财务部")


@pytest.fixture
def employee_user(make_user):
    """员工用户：仅自身数据"""
    return make_user("employee", user_id=3, department="技术部")


@pytest.fixture
def sample_user_payload():
    """测试用户数据（登录用例使用）"""
    return {
        "username": "testuser",
        "password": "test123456",
        "role_id": 3,
        "real_name": "测试用户",
        "department": "技术部",
    }


@pytest.fixture
def boss_token():
    """Boss 角色 Token（模拟）"""
    return "Bearer mock_boss_token"


@pytest.fixture
def employee_token():
    """Employee 角色 Token（模拟）"""
    return "Bearer mock_employee_token"
