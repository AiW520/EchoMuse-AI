
""" 检查配置加载问题
"""
import sys
import os
from pathlib import Path

print("当前工作目录:", Path.cwd())
print()

# 添加后端到路径
sys.path.insert(0, 'D:/Develop/EchoMuseAI/backend')

print("切换到后端目录...")
os.chdir('D:/Develop/EchoMuseAI/backend')

print("当前工作目录:", Path.cwd())
print()

# 检查 .env 文件
env_file = Path('.env')
print(".env 文件存在:", env_file.exists())
if env_file.exists():
    print(".env 内容:")
    with open(env_file, 'r', encoding='utf-8') as f:
        print(f.read())
    print()

# 读取配置
from app.core.config import settings
print("=== 配置检查 ===")
print(f"DOUBAO_ASR_API_KEY: {settings.DOUBAO_ASR_API_KEY[:10] + '...' if settings.DOUBAO_ASR_API_KEY else '未配置'}")
print(f"LLM_API_KEY: {settings.LLM_API_KEY[:10] + '...' if settings.LLM_API_KEY else '未配置'}")
print(f"AMAP_API_KEY: {settings.AMAP_API_KEY[:10] + '...' if settings.AMAP_API_KEY else '未配置'}")
print()
print("配置读取完成!")

