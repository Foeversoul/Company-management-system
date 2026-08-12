"""AI 对话路由端到端测试（E1 交付）

将原根目录独立脚本 test_e2e.py 纳入 pytest 测试套件：
- 验证 auto 智能路由：知识库问题走 rag，非知识库问题走 cloud；
- 标记 ``@pytest.mark.e2e``：默认不随全量单测执行（避免无服务时失败），
  需显式 ``pytest -m e2e`` 一键执行（依赖 docker compose 服务运行）。

用法：
    docker exec company-backend pytest tests/test_e2e_router.py -m e2e -v
"""
import httpx
import pytest

# 后端服务地址（容器内访问宿主映射端口）
BASE_URL = "http://localhost:8000/api/v1"

# 路由用例：(问题, 期望 model_type)
ROUTE_CASES = [
    ("我的年假有多少天", "rag"),
    ("怎么报销差旅费", "rag"),
    ("工伤怎么处理", "rag"),
    ("实习生工资怎么算", "rag"),
    ("公司有哪些福利", "rag"),
    ("怎么学Python编程", "cloud"),
    ("会议室怎么预约", "rag"),
    ("个税怎么扣除", "rag"),
]

# 本文件所有用例均为端到端测试，需显式 -m e2e 执行
pytestmark = pytest.mark.e2e


@pytest.fixture(scope="session")
def auth_headers() -> dict[str, str]:
    """登录 boss 账号，返回鉴权请求头（会话级复用一次登录）"""
    with httpx.Client(base_url=BASE_URL, timeout=30) as client:
        resp = client.post(
            "/auth/login",
            json={"username": "boss", "password": "123456"},
        )
        assert resp.status_code == 200, f"e2e 前置登录失败: {resp.status_code} {resp.text}"
        token = resp.json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.parametrize("message,expected_model", ROUTE_CASES, ids=[c[0] for c in ROUTE_CASES])
async def test_auto_route_to_expected_model(
    auth_headers: dict[str, str], message: str, expected_model: str
) -> None:
    """auto 模式下问题应按预期路由到 rag / cloud"""
    async with httpx.AsyncClient(base_url=BASE_URL, timeout=60) as client:
        resp = await client.post(
            "/chat/send",
            json={
                "message": message,
                "session_id": "test-e2e-v1",
                "force_model": "auto",
            },
            headers=auth_headers,
        )
    assert resp.status_code == 200, f"HTTP {resp.status_code}: {resp.text}"
    data = resp.json().get("data", {})
    actual_model = data.get("model_type")
    assert actual_model == expected_model, (
        f"「{message}」路由异常: model_type={actual_model}（期望 {expected_model}），"
        f"fallback={data.get('fallback_used')}"
    )
