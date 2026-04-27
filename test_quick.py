"""
快速测试 - 验证整个流水线能跑通
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))

from src.memory import MemoryStore
from src.role import build_prompt
from src.llm import LLMClient

# 1. 测试记忆模块
print("=" * 50)
print("Step 1: 测试记忆模块")
memory = MemoryStore()
memory.update_user_info_auto("test_user", "我叫周西，是余淮和耿耿的cp粉")
summary = memory.get_user_info_summary("test_user")
print(f"  记忆摘要: {summary}")
assert "周西" in summary, "名字没存上！"
print("  ✓ 记忆模块正常")

# 2. 测试prompt组装
print("\nStep 2: 测试prompt组装")
messages = build_prompt(summary, [], "你好呀余淮，还记得我吗？")
print(f"  消息条数: {len(messages)}")
assert len(messages) >= 2, "prompt太少了"
print("  ✓ prompt组装正常")

# 3. 测试LLM调用
print("\nStep 3: 测试LLM调用")
llm = LLMClient()
response = llm.chat(messages)
print(f"  回复: {response}")
assert response and len(response) > 0, "没有收到回复"
print("  ✓ LLM调用正常")

# 4. 测试完整流程
print("\nStep 4: 测试完整流程")
memory.add_history("test_user", "user", "你好呀余淮，还记得我吗？")
memory.add_history("test_user", "assistant", response)
# 再发一条，看能不能用上记忆
history = memory.get_history("test_user", limit=10)
messages2 = build_prompt(summary, history, "你还记得刚才说的吗？")
response2 = llm.chat(messages2)
print(f"  第二条回复: {response2}")
print("  ✓ 完整流程正常")

print("\n" + "=" * 50)
print("全部测试通过！")
memory.clear_user("test_user")
