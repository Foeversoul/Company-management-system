"""AI 服务切换模块测试（C4）

覆盖：
1. 状态读取：DB 为准 / 配置非法回退 auto / Redis 缓存快速读取
2. 可用性探测：cloud→熔断器、dify→rag_service（异常兜底 false）、auto 恒可用
3. 切换事务：
   - 同目标 → 不切换（noop）
   - 目标不可用 → 拒绝并记录 failed
   - 成功 → 更新配置 + 同步缓存 + 记录 success 日志 + 审计
   - 缓存同步失败 → 回滚 DB 配置 + 记录 rolled_back
   - 非法提供商 → ValueError
4. 切换历史：分页 + operator_id 过滤 + 字段转换
"""
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from app.services import ai_service
from app.services.ai_service import AIProvider


def _cfg(active: str = "auto") -> SimpleNamespace:
    """AI 服务配置实体替身"""
    return SimpleNamespace(
        id=1,
        active_provider=active,
        updated_by=None,
        updated_by_name=None,
        update_time=None,
    )


def _log(id: int = 1, **overrides) -> SimpleNamespace:
    """切换历史实体替身"""
    data = {
        "id": id,
        "operator_name": "杨总",
        "from_provider": "auto",
        "to_provider": "cloud",
        "status": "success",
        "reason": None,
        "created_at": "2026-08-11T10:00:00",
    }
    data.update(overrides)
    return SimpleNamespace(**data)


class TestGetActiveProvider:
    @pytest.mark.asyncio
    async def test_read_from_db(self):
        with patch(
            "app.services.ai_service.ai_service_config_dao.get_config",
            new=AsyncMock(return_value=_cfg("dify")),
        ):
            assert await ai_service.get_active_provider(db=object()) == AIProvider.DIFY

    @pytest.mark.asyncio
    async def test_invalid_db_value_falls_back_to_auto(self):
        """DB 配置值非法时回退 auto，避免下游解析崩溃"""
        with patch(
            "app.services.ai_service.ai_service_config_dao.get_config",
            new=AsyncMock(return_value=_cfg("hacked")),
        ):
            assert await ai_service.get_active_provider(db=object()) == AIProvider.AUTO

    @pytest.mark.asyncio
    async def test_read_from_redis_cache(self, fake_redis):
        """无 DB 场景：从 Redis 缓存读取活跃提供商"""
        await fake_redis.set("ai_service:active_provider", "cloud")
        with patch("app.services.ai_service.redis_client", fake_redis):
            assert await ai_service.get_active_provider() == AIProvider.CLOUD

    @pytest.mark.asyncio
    async def test_empty_cache_falls_back_to_auto(self, fake_redis):
        with patch("app.services.ai_service.redis_client", fake_redis):
            assert await ai_service.get_active_provider() == AIProvider.AUTO


class TestCheckProviderAvailable:
    @pytest.mark.asyncio
    async def test_cloud_uses_circuit_breaker(self):
        """cloud 可用性 = 熔断器未打开"""
        with patch(
            "app.services.ai_service.circuit_breaker.is_open",
            return_value=False,
        ):
            assert await ai_service.check_provider_available(AIProvider.CLOUD) is True
        with patch(
            "app.services.ai_service.circuit_breaker.is_open",
            return_value=True,
        ):
            assert await ai_service.check_provider_available(AIProvider.CLOUD) is False

    @pytest.mark.asyncio
    async def test_dify_probe_with_timeout_fallback(self):
        """dify 可用性探测：异常/超时兜底 false"""
        with patch(
            "app.services.ai_service.rag_service.is_available",
            new=AsyncMock(return_value=True),
        ):
            assert await ai_service.check_provider_available(AIProvider.DIFY) is True
        with patch(
            "app.services.ai_service.rag_service.is_available",
            new=AsyncMock(side_effect=TimeoutError),
        ):
            assert await ai_service.check_provider_available(AIProvider.DIFY) is False

    @pytest.mark.asyncio
    async def test_auto_always_available(self):
        assert await ai_service.check_provider_available(AIProvider.AUTO) is True


class TestSwitchProvider:
    @pytest.mark.asyncio
    async def test_same_provider_noop(self, boss_user):
        """目标与当前一致：不切换、不写日志"""
        with patch(
            "app.services.ai_service.get_active_provider",
            new=AsyncMock(return_value=AIProvider.CLOUD),
        ) as mock_active, patch(
            "app.services.ai_service.ai_service_switch_log_dao.create",
            new=AsyncMock(),
        ) as mock_log, patch(
            "app.services.ai_service.ai_service_config_dao.ensure_default",
            new=AsyncMock(return_value=_cfg("cloud")),
        ):
            result = await ai_service.switch_provider(None, boss_user, "cloud")

            assert result["switched"] is False
            assert "无需切换" in result["message"]
            mock_log.assert_not_awaited()
            mock_active.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_switch_rejected_when_target_unavailable(self, boss_user):
        """目标不可用：拒绝切换并记录 failed 历史"""
        with patch(
            "app.services.ai_service.get_active_provider",
            new=AsyncMock(return_value=AIProvider.AUTO),
        ), patch(
            "app.services.ai_service.check_provider_available",
            new=AsyncMock(return_value=False),
        ) as mock_check, patch(
            "app.services.ai_service.ai_service_switch_log_dao.create",
            new=AsyncMock(),
        ) as mock_log:
            result = await ai_service.switch_provider(None, boss_user, "cloud")

            assert result["switched"] is False
            assert "不可用" in result["message"]
            mock_log.assert_awaited_once()
            log_args = mock_log.await_args.args[1]
            assert log_args["status"] == "failed"
            assert log_args["reason"] == "目标服务不可用"
            assert log_args["operator_id"] == boss_user.user_id

    @pytest.mark.asyncio
    async def test_switch_success(self, boss_user, fake_redis):
        """成功切换：更新配置 + 同步缓存 + success 日志 + 审计"""
        with patch(
            "app.services.ai_service.get_active_provider",
            new=AsyncMock(return_value=AIProvider.AUTO),
        ), patch(
            "app.services.ai_service.check_provider_available",
            new=AsyncMock(return_value=True),
        ), patch(
            "app.services.ai_service.ai_service_config_dao.ensure_default",
            new=AsyncMock(return_value=_cfg("auto")),
        ), patch(
            "app.services.ai_service.ai_service_switch_log_dao.create",
            new=AsyncMock(),
        ) as mock_log, patch(
            "app.services.ai_service.operation_log_dao.create_log",
            new=AsyncMock(),
        ) as mock_audit, patch(
            "app.services.ai_service.redis_client", fake_redis,
        ):
            result = await ai_service.switch_provider(AsyncMock(), boss_user, "cloud")

            assert result["switched"] is True
            assert result["active_provider"] == "cloud"
            # Redis 缓存同步
            assert await fake_redis.get("ai_service:active_provider") == "cloud"
            # success 历史
            log_args = mock_log.await_args.args[1]
            assert log_args["from_provider"] == "auto"
            assert log_args["to_provider"] == "cloud"
            assert log_args["status"] == "success"
            # 审计：before=auto, after=cloud
            audit_args = mock_audit.await_args
            assert audit_args.kwargs["operation_type"] == "update"
            assert audit_args.kwargs["target_table"] == "ai_service_configs"
            assert audit_args.kwargs["before_data"] == {"active_provider": "auto"}
            assert audit_args.kwargs["after_data"] == {"active_provider": "cloud"}

    @pytest.mark.asyncio
    async def test_rollback_on_cache_failure(self, boss_user, fake_redis):
        """缓存同步失败：DB 配置回滚至原值 + 记录 rolled_back"""
        cfg = _cfg("auto")

        async def _set_cache_fail(_provider):
            raise RuntimeError("redis down")

        with patch(
            "app.services.ai_service.get_active_provider",
            new=AsyncMock(return_value=AIProvider.AUTO),
        ), patch(
            "app.services.ai_service.check_provider_available",
            new=AsyncMock(return_value=True),
        ), patch(
            "app.services.ai_service.ai_service_config_dao.ensure_default",
            new=AsyncMock(return_value=cfg),
        ), patch(
            "app.services.ai_service._set_cache", new=_set_cache_fail,
        ), patch(
            "app.services.ai_service.ai_service_switch_log_dao.create",
            new=AsyncMock(),
        ) as mock_log, patch(
            "app.services.ai_service.redis_client", fake_redis,
        ):
            result = await ai_service.switch_provider(AsyncMock(), boss_user, "dify")

            assert result["switched"] is False
            assert "回滚" in result["message"]
            # DB 配置已回滚为原值
            assert cfg.active_provider == "auto"
            log_args = mock_log.await_args.args[1]
            assert log_args["status"] == "rolled_back"
            assert "缓存同步失败" in log_args["reason"]

    @pytest.mark.asyncio
    async def test_invalid_provider_raises(self, boss_user):
        """非法提供商 → ValueError（枚举解析失败）"""
        with pytest.raises(ValueError):
            await ai_service.switch_provider(None, boss_user, "local")

    @pytest.mark.asyncio
    async def test_get_active_provider_reads_updated_config(self, boss_user):
        """切换后再次读取：返回新的活跃提供商（数据流转一致性）"""
        with patch(
            "app.services.ai_service.get_active_provider",
            new=AsyncMock(side_effect=[AIProvider.AUTO, AIProvider.AUTO, AIProvider.CLOUD]),
        ), patch(
            "app.services.ai_service.check_provider_available",
            new=AsyncMock(return_value=True),
        ), patch(
            "app.services.ai_service.ai_service_config_dao.ensure_default",
            new=AsyncMock(return_value=_cfg("auto")),
        ), patch(
            "app.services.ai_service.ai_service_switch_log_dao.create",
            new=AsyncMock(),
        ), patch(
            "app.services.ai_service.operation_log_dao.create_log",
            new=AsyncMock(),
        ), patch(
            "app.services.ai_service._set_cache", new=AsyncMock(),
        ):
            before = await ai_service.get_active_provider(db=object())
            result = await ai_service.switch_provider(AsyncMock(), boss_user, "cloud")
            after = await ai_service.get_active_provider(db=object())
            assert before == AIProvider.AUTO
            assert result["switched"] is True
            assert after == AIProvider.CLOUD


class TestListSwitches:
    @pytest.mark.asyncio
    async def test_pagination_and_filter(self, make_user):
        """切换历史：分页 + operator_id 过滤 + 字段转换"""
        logs = [_log(1, status="failed", reason="目标服务不可用"), _log(2)]
        with patch(
            "app.services.ai_service.ai_service_switch_log_dao.list_page",
            new=AsyncMock(return_value=(logs, 2)),
        ) as mock_page:
            result = await ai_service.list_switches(None, page=1, page_size=10, operator_id=7)

            mock_page.assert_awaited_once_with(
                None, skip=0, limit=10, operator_id=7,
            )
            assert result["total"] == 2
            assert result["items"][0]["status"] == "failed"
            assert result["items"][0]["reason"] == "目标服务不可用"

    @pytest.mark.asyncio
    async def test_page_2_offset(self, make_user):
        """第 2 页正确计算 offset"""
        with patch(
            "app.services.ai_service.ai_service_switch_log_dao.list_page",
            new=AsyncMock(return_value=([], 0)),
        ) as mock_page:
            await ai_service.list_switches(None, page=2, page_size=20)
            mock_page.assert_awaited_once_with(None, skip=20, limit=20, operator_id=None)
