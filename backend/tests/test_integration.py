"""
集成测试 - 验证两个语音模块与应用的集成

测试覆盖:
1. 配置验证 - 检查环境变量是否正确加载
2. 模块导入测试 - 验证所有模块可以正确导入
3. API路由测试 - 验证路由注册正确
4. 数据流测试 - 验证数据可以正确流经各组件
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_integration")


def test_config_load():
    """测试配置加载。"""
    logger.info("=== 测试 1: 配置加载 ===")
    try:
        from app.core.config import settings
        
        assert settings.VOLC_APP_ID == "2586586779", "VOLC_APP_ID 配置不正确"
        assert settings.DOUBAO_API_KEY == "-OEk039_Qj7ybdvwFqKPfjKc7y4TF4DL", "DOUBAO_API_KEY 配置不正确"
        assert settings.DOUBAO_ASR_API_KEY == "-OEk039_Qj7ybdvwFqKPfjKc7y4TF4DL", "DOUBAO_ASR_API_KEY 配置不正确"
        assert settings.DOUBAO_ASR_RESOURCE_ID == "volc.seedasr.sauc.duration", "DOUBAO_ASR_RESOURCE_ID 配置不正确"
        
        logger.info("✓ 配置加载成功")
        return True
    except Exception as e:
        logger.error(f"✗ 配置加载失败: {e}")
        return False


def test_module_imports():
    """测试所有模块可以正确导入。"""
    logger.info("=== 测试 2: 模块导入 ===")
    modules = [
        "app.services.doubao_asr",
        "app.services.doubao_asr_client",
        "app.services.doubao_realtime",
        "app.services.doubao_protocol",
        "app.api.asr_ws",
        "app.api.nova_ws",
    ]
    
    for module in modules:
        try:
            __import__(module)
            logger.info(f"✓ 导入 {module} 成功")
        except Exception as e:
            logger.error(f"✗ 导入 {module} 失败: {e}")
            return False
    
    return True


def test_service_classes():
    """测试服务类结构。"""
    logger.info("=== 测试 3: 服务类结构 ===")
    
    try:
        from app.services.doubao_asr import DoubaoASRClient as ASRClient1
        from app.services.doubao_asr_client import DoubaoASRClient as ASRClient2
        from app.services.doubao_realtime import DoubaoRealtimeSession
        
        assert hasattr(ASRClient1, 'connect'), "DoubaoASRClient (v1) 缺少 connect 方法"
        assert hasattr(ASRClient1, 'start_session'), "DoubaoASRClient (v1) 缺少 start_session 方法"
        assert hasattr(ASRClient1, 'send_audio'), "DoubaoASRClient (v1) 缺少 send_audio 方法"
        assert hasattr(ASRClient1, 'close'), "DoubaoASRClient (v1) 缺少 close 方法"
        
        assert hasattr(ASRClient2, 'connect'), "DoubaoASRClient (v2) 缺少 connect 方法"
        assert hasattr(ASRClient2, 'send_config'), "DoubaoASRClient (v2) 缺少 send_config 方法"
        assert hasattr(ASRClient2, 'send_audio'), "DoubaoASRClient (v2) 缺少 send_audio 方法"
        assert hasattr(ASRClient2, 'close'), "DoubaoASRClient (v2) 缺少 close 方法"
        
        assert hasattr(DoubaoRealtimeSession, 'connect'), "DoubaoRealtimeSession 缺少 connect 方法"
        assert hasattr(DoubaoRealtimeSession, 'start_session'), "DoubaoRealtimeSession 缺少 start_session 方法"
        assert hasattr(DoubaoRealtimeSession, 'send_audio'), "DoubaoRealtimeSession 缺少 send_audio 方法"
        assert hasattr(DoubaoRealtimeSession, 'send_text_query'), "DoubaoRealtimeSession 缺少 send_text_query 方法"
        assert hasattr(DoubaoRealtimeSession, 'interrupt'), "DoubaoRealtimeSession 缺少 interrupt 方法"
        assert hasattr(DoubaoRealtimeSession, 'disconnect'), "DoubaoRealtimeSession 缺少 disconnect 方法"
        
        logger.info("✓ 服务类结构验证成功")
        return True
    except Exception as e:
        logger.error(f"✗ 服务类结构验证失败: {e}")
        return False


def test_websocket_routes():
    """测试 WebSocket 路由注册。"""
    logger.info("=== 测试 4: WebSocket 路由 ===")
    
    try:
        from app.api.asr_ws import router as asr_router
        from app.api.nova_ws import router as nova_router
        
        asr_routes = [r.path for r in asr_router.routes]
        nova_routes = [r.path for r in nova_router.routes]
        
        assert "/ws/asr" in asr_routes, f"ASR WebSocket 路由未注册, 当前路由: {asr_routes}"
        assert "/nova" in nova_routes, f"NOVA WebSocket 路由未注册, 当前路由: {nova_routes}"
        
        logger.info(f"✓ ASR 路由: {asr_routes}")
        logger.info(f"✓ NOVA 路由: {nova_routes}")
        return True
    except Exception as e:
        logger.error(f"✗ 路由验证失败: {e}")
        return False


def test_protocol_encoding():
    """测试协议编解码功能。"""
    logger.info("=== 测试 5: 协议编解码 ===")
    
    try:
        from app.services.doubao_protocol import (
            encode_start_connection,
            encode_start_session,
            encode_audio,
            decode_frame,
            MsgType,
            FLAG_EVENT,
        )
        
        conn_frame = encode_start_connection("test-connect-id")
        assert len(conn_frame) > 0, "StartConnection 编码失败"
        
        session_config = {"dialog": {"bot_name": "Test"}}
        session_frame = encode_start_session("test-session-id", session_config)
        assert len(session_frame) > 0, "StartSession 编码失败"
        
        audio_frame = encode_audio(b"test-audio-data")
        assert len(audio_frame) > 0, "Audio 编码失败"
        
        logger.info("✓ 协议编码测试通过")
        return True
    except Exception as e:
        logger.error(f"✗ 协议编码测试失败: {e}")
        return False


def test_main_app():
    """测试主应用启动。"""
    logger.info("=== 测试 6: 主应用启动 ===")
    
    try:
        from app.main import app
        
        assert hasattr(app, 'router'), "应用缺少路由"
        
        routes = [route.path for route in app.router.routes]
        
        assert "/ws/asr" in routes, "ASR WebSocket 路由未注册到主应用"
        assert "/ws/nova" in routes, "NOVA WebSocket 路由未注册到主应用"
        assert "/api/health" in routes, "健康检查路由未注册"
        
        logger.info(f"✓ 应用路由数量: {len(routes)}")
        logger.info("✓ 主应用启动测试通过")
        return True
    except Exception as e:
        logger.error(f"✗ 主应用启动测试失败: {e}")
        return False


def main():
    """运行所有集成测试。"""
    logger.info("=" * 60)
    logger.info("EchoMuse AI 语音模块集成测试")
    logger.info("=" * 60)
    
    tests = [
        ("配置加载", test_config_load),
        ("模块导入", test_module_imports),
        ("服务类结构", test_service_classes),
        ("WebSocket 路由", test_websocket_routes),
        ("协议编解码", test_protocol_encoding),
        ("主应用启动", test_main_app),
    ]
    
    passed = 0
    failed = 0
    
    for name, test_func in tests:
        logger.info(f"\n--- 运行: {name} ---")
        try:
            result = test_func()
            if result:
                passed += 1
                logger.info(f"✓ {name}: 通过")
            else:
                failed += 1
                logger.info(f"✗ {name}: 失败")
        except Exception as e:
            failed += 1
            logger.error(f"✗ {name}: 异常 - {e}")
    
    logger.info("\n" + "=" * 60)
    logger.info(f"测试结果: {passed}/{len(tests)} 通过")
    logger.info("=" * 60)
    
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)