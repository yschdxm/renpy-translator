"""Claude SDK 依赖与打包健康检查"""
import asyncio


def test_deep_health_constructs_anthropic_adapter():
    from server.api import health_deep
    payload = asyncio.run(health_deep())
    assert payload['checks']['anthropic_adapter'] is True
    assert payload['checks']['anthropic_sdk'] != 'unknown'
