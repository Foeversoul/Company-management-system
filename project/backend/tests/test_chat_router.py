"""模型路由测试

覆盖 model_router 的完整路由策略：
1. 领域关键词独立命中 → RAG 知识库
2. 通用词 + 领域词同时命中 → RAG
3. 仅通用关键词命中 → CLOUD 云端大模型
4. 所有关键词都不命中 → CLOUD
5. 手动指定模型 → 按指定值分流
"""
import pytest

from app.services.model_router import (
    RouteDecision,
    RouteTarget,
    resolve_target,
    route,
    route_by_keywords,
)


class TestRouteByKeywords:
    """route_by_keywords 返回三元组 (命中词, 命中的领域, 额外详情)"""

    @pytest.mark.parametrize(
        "message, expected_keyword, expected_domain",
        [
            ("帮我查一下张三的工资", "工资", "薪酬管理"),
            ("今年的年终奖什么时候发", "年终奖", "薪酬管理"),
            ("公积金缴纳比例是多少", "公积金", "薪酬管理"),
            ("公司的考勤制度是怎样的", "考勤", "人事制度"),
            ("请假流程怎么走", "请假", "人事制度"),
            ("离职补偿金怎么算", "补偿金", "人事制度"),
            ("差旅费怎么报销", "差旅费", "财务报销"),
            ("会议室怎么预约", "会议室", "行政管理"),
            ("访客来访需要什么手续", "访客", "行政管理"),
        ],
    )
    def test_domain_keyword_routes_to_rag(self, message, expected_keyword, expected_domain):
        """命中领域关键词 → 返回 (命中词, 领域, None)"""
        assert route_by_keywords(message) == (expected_keyword, expected_domain, None)

    def test_general_keyword_only_routes_to_cloud(self):
        """仅命中通用词（无领域词）→ (None, None, 通用词提示)"""
        keyword, domain, extra = route_by_keywords("怎么学Python")
        assert keyword is None
        assert domain is None
        assert "通用词" in extra

    def test_no_keyword_hit_routes_to_cloud(self):
        """无任何关键词命中 → (None, None, None)"""
        assert route_by_keywords("今天天气不错") == (None, None, None)


class TestRouteDecision:
    """route() 返回 RouteDecision 对象"""

    @pytest.mark.asyncio
    async def test_domain_keyword_returns_rag_decision(self):
        decision = await route("帮我查一下张三的工资")
        assert isinstance(decision, RouteDecision)
        assert decision.target == RouteTarget.RAG
        assert decision.matched_keyword == "工资"
        assert decision.matched_domain == "薪酬管理"

    @pytest.mark.asyncio
    async def test_general_keyword_returns_cloud_decision(self):
        decision = await route("怎么学Python")
        assert isinstance(decision, RouteDecision)
        assert decision.target == RouteTarget.CLOUD
        # 未命中领域词时 matched 字段保持默认空
        assert decision.matched_keyword == ""

    @pytest.mark.asyncio
    async def test_no_keyword_returns_cloud_decision(self):
        decision = await route("今天天气不错")
        assert isinstance(decision, RouteDecision)
        assert decision.target == RouteTarget.CLOUD


class TestResolveTarget:
    """手动指定与自动路由的分流"""

    @pytest.mark.asyncio
    async def test_force_cloud(self):
        decision = await resolve_target("cloud", "帮我查一下张三的工资")
        assert decision.target == RouteTarget.CLOUD
        assert "手动指定" in decision.reason

    @pytest.mark.asyncio
    async def test_force_rag(self):
        decision = await resolve_target("rag", "今天天气不错")
        assert decision.target == RouteTarget.RAG

    @pytest.mark.asyncio
    async def test_force_auto_delegates_to_route(self):
        # auto 模式下委托给 route()，领域词命中 → RAG
        decision = await resolve_target("auto", "请假流程怎么走")
        assert decision.target == RouteTarget.RAG
        assert decision.matched_domain == "人事制度"
