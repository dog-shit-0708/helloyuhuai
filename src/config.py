"""
配置模块 - 从环境变量或.env文件加载配置
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# 项目根目录
ROOT_DIR = Path(__file__).parent.parent
DATA_DIR = ROOT_DIR / "data"
LOGS_DIR = ROOT_DIR / "logs"
CONFIG_DIR = ROOT_DIR / "config"

# 确保目录存在
for d in [DATA_DIR, LOGS_DIR, CONFIG_DIR]:
    d.mkdir(parents=True, exist_ok=True)

# 加载.env文件
env_path = ROOT_DIR / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    # 尝试从项目根目录加载
    load_dotenv()

# --- LLM 配置 ---
# 默认用DeepSeek（因为你的Hermes有DeepSeek key）
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "deepseek")
LLM_API_KEY = os.getenv("LLM_API_KEY") or os.getenv("DEEPSEEK_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "deepseek-chat")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.deepseek.com")
LLM_MAX_TOKENS = int(os.getenv("LLM_MAX_TOKENS", "2048"))
LLM_TEMPERATURE = float(os.getenv("LLM_TEMPERATURE", "0.8"))

# --- iLink 微信对话开放平台 配置 ---
ILINK_BOT_TOKEN = os.getenv("ILINK_BOT_TOKEN", "")
ILINK_API_BASE = os.getenv("ILINK_API_BASE", "https://ilinkai.weixin.qq.com")

# --- 记忆模块配置 ---
MEMORY_DB_PATH = os.getenv("MEMORY_DB_PATH", str(DATA_DIR / "memory.db"))
MAX_HISTORY_PER_USER = int(os.getenv("MAX_HISTORY_PER_USER", "20"))
TOP_MEMORIES_PER_USER = int(os.getenv("TOP_MEMORIES_PER_USER", "5"))

# 校验关键配置
def check_config():
    """检查必要配置是否到位，返回缺失项列表"""
    missing = []
    if not LLM_API_KEY:
        missing.append("LLM_API_KEY (或 DEEPSEEK_API_KEY)")
    if not ILINK_BOT_TOKEN:
        # iLink token 可选，没有也可以本地测试
        pass
    return missing
