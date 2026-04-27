"""
记忆模块 - 用本地JSON文件存储用户信息和对话历史
简单够用，不需要装数据库
"""

import json
import time
import re
from pathlib import Path
from typing import Optional
from src.config import DATA_DIR


class MemoryStore:
    """
    用户记忆存储
    每个用户一个JSON文件，结构：
    {
        "user_id": "wx_xxx",
        "info": {
            "name": "周西",
            "preferences": ["喜欢物理", "cp粉"],
            "important_events": [
                {"time": 1700000000, "content": "她说自己在做AI项目"}
            ]
        },
        "history": [
            {"role": "user", "content": "你好", "time": 1700000000},
            {"role": "assistant", "content": "嘿，你好", "time": 1700000001}
        ]
    }
    """

    def __init__(self, data_dir: str = str(DATA_DIR)):
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._cache = {}  # 内存缓存，减少IO

    def _user_path(self, user_id: str) -> Path:
        return self.data_dir / f"{user_id}.json"

    def _load_user(self, user_id: str) -> dict:
        """加载用户数据"""
        if user_id in self._cache:
            return self._cache[user_id]

        path = self._user_path(user_id)
        if path.exists():
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            data = {
                "user_id": user_id,
                "info": {},
                "history": []
            }
        self._cache[user_id] = data
        return data

    def _save_user(self, user_id: str):
        """保存用户数据到磁盘"""
        if user_id in self._cache:
            path = self._user_path(user_id)
            with open(path, "w", encoding="utf-8") as f:
                json.dump(self._cache[user_id], f, ensure_ascii=False, indent=2)

    def add_history(self, user_id: str, role: str, content: str):
        """添加一条对话历史"""
        data = self._load_user(user_id)
        data["history"].append({
            "role": role,
            "content": content,
            "time": int(time.time())
        })
        # 限制历史长度
        if len(data["history"]) > 100:
            data["history"] = data["history"][-100:]
        self._save_user(user_id)

    def get_history(self, user_id: str, limit: int = 10) -> list:
        """获取最近N条对话历史"""
        data = self._load_user(user_id)
        return data["history"][-limit:]

    def update_user_info(self, user_id: str, key: str, value):
        """更新用户个人信息"""
        data = self._load_user(user_id)
        data["info"][key] = {
            "value": value,
            "time": int(time.time())
        }
        self._save_user(user_id)

    def update_user_info_auto(self, user_id: str, message: str):
        """
        自动从用户消息中提取个人信息
        规则：
        1. "我叫XX" → 记名字
        2. "我是XX" → 记身份/角色
        3. "我XX" 且带情感词 → 记重要事件
        """
        data = self._load_user(user_id)

        # 提取名字：我叫XXX / 我是XXX
        name_match = re.search(r'我\s*(?:叫|是)\s*(\S{1,6})', message)
        if name_match:
            name = name_match.group(1)
            if len(name) >= 2:  # 至少两个字才记
                data["info"]["name"] = {
                    "value": name,
                    "time": int(time.time())
                }

        # 提取情感事件：带情感词的消息
        emotion_words = [
            "难过", "开心", "压力", "焦虑", "累", "烦",
            "喜欢", "讨厌", "担心", "害怕", "感动", "生气"
        ]
        for word in emotion_words:
            if word in message:
                if "important_events" not in data["info"]:
                    data["info"]["important_events"] = []
                data["info"]["important_events"].append({
                    "time": int(time.time()),
                    "content": message[:100]  # 存前100字
                })
                # 保留最近20条
                data["info"]["important_events"] = data["info"]["important_events"][-20:]
                break

        self._save_user(user_id)

    def get_user_info_summary(self, user_id: str) -> str:
        """生成用户信息摘要（给LLM看的文本）"""
        data = self._load_user(user_id)
        info = data.get("info", {})

        if not info:
            return ""

        parts = []

        if "name" in info:
            parts.append(f"用户名叫{info['name']['value']}")

        # 其他自定义信息
        custom_keys = [k for k in info.keys() if k not in ("name", "important_events")]
        for k in custom_keys:
            v = info[k]
            if isinstance(v, dict) and "value" in v:
                parts.append(f"{k}: {v['value']}")

        # 重要事件摘要
        if "important_events" in info and info["important_events"]:
            recent = info["important_events"][-3:]  # 最近3条
            parts.append("TA最近提到的重要事情：")
            for evt in recent:
                parts.append(f"- {evt['content']}")

        return "\n".join(parts)

    def clear_user(self, user_id: str):
        """清除某个用户的所有数据"""
        path = self._user_path(user_id)
        if path.exists():
            path.unlink()
        if user_id in self._cache:
            del self._cache[user_id]
