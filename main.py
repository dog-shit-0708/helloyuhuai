#!/usr/bin/env python3
"""
Hello 余淮 - 最小MVP主入口
一个基于记忆的陪伴角色对话机器人

运行方式：
  python main.py              本地交互模式（打字聊天）
  python main.py --weixin     微信模式（对接iLink，需要先扫码登录）
  python main.py --weixin --login  微信模式，强制重新扫码登录

流程：
  用户消息 → 查记忆（自动提取信息）→ 拼prompt → 调LLM → 记对话 → 回复
"""

import sys
import time
import re
from pathlib import Path

# 添加项目根目录到Python路径
ROOT_DIR = Path(__file__).parent
sys.path.insert(0, str(ROOT_DIR))

from src.config import check_config, LOGS_DIR
from src.memory import MemoryStore
from src.role import build_prompt
from src.llm import LLMClient
from src.ilink_adapter import iLinkAdapter
from src.references import decide_and_load


class HelloYuHuai:
    """主逻辑类"""

    def __init__(self):
        # 检查配置
        missing = check_config()
        if missing:
            print(f"[!] 缺少必要配置: {', '.join(missing)}")
            print(f"[!] 请创建 .env 文件，参考 .env.example")
            print()
            # 没有API key也能启动，但聊不了天

        self.memory = MemoryStore()
        self.llm = LLMClient()
        self.ilink = iLinkAdapter()

        self.user_id = "default_user"
        print("[✓] 余淮机器人已启动")

    def process_message(self, user_id: str, message: str) -> str:
        """
        处理一条用户消息，返回回复
        """
        if not message.strip():
            return "..."

        # Step 1: 自动提取并存储用户信息
        self.memory.update_user_info_auto(user_id, message)

        # Step 2: 记录用户消息
        self.memory.add_history(user_id, "user", message)

        # Step 3: 获取用户信息和对话历史
        user_info = self.memory.get_user_info_summary(user_id)
        history = self.memory.get_history(user_id, limit=10)

        # Step 4: 按需加载人设参考资料（让LLM判断要不要查）
        extra_context = decide_and_load(message, history, self.llm)

        # Step 5: 组装prompt
        messages = build_prompt(user_info, history, message, extra_context)

        # Step 6: 调用LLM
        response = self.llm.chat(messages)

        # 过滤括号动作描述，兜底
        response = re.sub(r'[（(][^）)]{1,30}[）)]', '', response).strip()
        # 去掉开头的标点残留
        response = re.sub(r'^[，。！？、\s]+', '', response).strip()

        # Step 7: 记录回复
        self.memory.add_history(user_id, "assistant", response)

        return response

    def run_interactive(self):
        """本地交互模式"""
        print()
        print("=" * 50)
        print("  你好，我是余淮。来吧，聊点有意思的。")
        print("  输入 /quit 退出，/clear 清空记忆")
        print("=" * 50)
        print()

        while True:
            try:
                user_input = input("你 > ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\n\n走了啊？下次再聊。")
                break

            if not user_input:
                continue

            if user_input == "/quit":
                print("走了啊？下次再聊。")
                break
            elif user_input == "/clear":
                user_id = input("要清除哪个用户的记忆？(直接回车清默认) > ").strip()
                uid = user_id or self.user_id
                self.memory.clear_user(uid)
                print(f"已清除 {uid} 的记忆")
                continue
            elif user_input == "/info":
                summary = self.memory.get_user_info_summary(self.user_id)
                print(f"[记忆概览]\n{summary or '暂无记忆'}\n")
                continue

            response = self.process_message(self.user_id, user_input)
            print(f"\n余淮 > {response}\n")


    def run_weixin(self):
        """微信对接模式"""
        import sys

        force_login = "--login" in sys.argv

        # 从环境变量读取 iLink base_url（默认 https://ilinkai.weixin.qq.com）
        from src.config import ILINK_API_BASE
        self.ilink.base_url = ILINK_API_BASE

        # 登录
        if force_login or not self.ilink.load_account("weixin"):
            if not self.ilink.login("weixin"):
                print("[!] 微信登录失败")
                return

        # 启动主循环
        self.ilink.run_main_loop(self.process_message)


def main():
    import sys
    bot = HelloYuHuai()

    if "--weixin" in sys.argv:
        bot.run_weixin()
    else:
        bot.run_interactive()


if __name__ == "__main__":
    main()
