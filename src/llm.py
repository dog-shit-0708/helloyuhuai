"""
LLM调用模块 - 调用大模型API生成回复
支持DeepSeek（默认）/ OpenAI / 兼容接口
"""

import json
import time
from typing import Optional
from openai import OpenAI
from src.config import (
    LLM_API_KEY, LLM_BASE_URL, LLM_MODEL,
    LLM_MAX_TOKENS, LLM_TEMPERATURE
)


class LLMClient:
    """大模型调用客户端"""

    def __init__(self):
        if not LLM_API_KEY:
            raise ValueError("LLM_API_KEY 未设置！请在.env文件中配置")

        self.client = OpenAI(
            api_key=LLM_API_KEY,
            base_url=LLM_BASE_URL,
        )
        self.model = LLM_MODEL
        self.max_tokens = 50  # 单条回复最多50 tokens
        self.temperature = 0.1  # 接近0，减少随机性

    def chat(self, messages: list) -> str:
        """
        发送聊天请求，返回回复文本
        messages: OpenAI格式的消息列表
        [
            {"role": "system", "content": "..."},
            {"role": "user", "content": "..."},
            {"role": "assistant", "content": "..."},
        ]
        """
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                max_tokens=self.max_tokens,
                temperature=self.temperature,
            )
            return response.choices[0].message.content

        except Exception as e:
            return f"（小爷我脑子卡壳了，出错信息：{str(e)}）"

    def set_model(self, model: str):
        """切换模型"""
        self.model = model
