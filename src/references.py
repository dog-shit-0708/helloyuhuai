"""
参考资料模块 - 按需加载余淮人设资料
用LLM做意图识别 + 内容摘要
"""

from pathlib import Path
from typing import Optional

# 项目根目录: src/../ = helloyuhaui/
PROJECT_ROOT = Path(__file__).resolve().parent.parent
REFERENCES_DIR = PROJECT_ROOT / "data" / "reference" / "research"

INDEX = {
    "writings": "01-writings.md",
    "conversations": "02-conversations.md",
    "expression": "03-expression-dna.md",
    "external_views": "04-external-views.md",
    "decisions": "05-decisions.md",
    "timeline": "06-timeline.md",
    "synthesis": "07-framework-synthesis.md",
}

NAME_MAP = {
    "writings": "核心观点与思维模式",
    "conversations": "对话模式与即兴反应",
    "expression": "表达方式与用词风格",
    "external_views": "他人视角",
    "decisions": "决策方式与行为逻辑",
    "timeline": "人物时间线",
    "synthesis": "性格综合分析",
}


def load_raw(name: str) -> Optional[str]:
    filename = INDEX.get(name)
    if not filename:
        return None
    path = REFERENCES_DIR / filename
    if not path.exists():
        return None
    return path.read_text(encoding="utf-8")


def decide_and_load(message: str, history: list, llm_client) -> str:
    """
    按需加载人设资料：LLM先决策要不要查、查什么，再对内容做摘要
    返回压缩后的参考资料文本（或空字符串）
    """

    # ---- Step 1: 决策 ----
    descs = "\n".join([f"- {k}: {v}" for k, v in NAME_MAP.items()])

    decision_prompt = f"""判断用户消息是否需要补充余淮的人设资料来回答。

可用资料：
{descs}

规则：
- 日常闲聊、简单问候 → 返回 "none"
- 涉及余淮性格、观点、说话方式、时间线、决策逻辑、人物关系 → 返回最相关的一到两个资料名，用逗号隔开，比如 "decisions" 或 "expression,timeline"
- 不确定时保守一点，宁少勿多
- 只返回资料名或 "none"
- 注意：用户可能用拼音输入（如 "renshi"=认识, "genggeng"=耿耿, "yuhuai"=余淮），按拼音对应的中文含义来判断

用户消息：{message}"""

    try:
        resp = llm_client.client.chat.completions.create(
            model=llm_client.model,
            messages=[{"role": "user", "content": decision_prompt}],
            max_tokens=30,
            temperature=0,
        )
        decision = resp.choices[0].message.content.strip().lower()
    except Exception:
        return ""

    print(f"[引用决策] 用户: 「{message}」 → LLM判断: {decision}")

    if decision == "none" or not decision:
        return ""

    # 解析返回的名字列表
    needed = [n.strip() for n in decision.replace("，", ",").split(",") if n.strip() in INDEX]
    if not needed:
        return ""

    # ---- Step 2: 摘要 ----
    extra_parts = []
    for name in needed[:2]:  # 最多2份
        raw = load_raw(name)
        if not raw:
            continue

        summary_prompt = f"""以下是余淮人设资料中「{NAME_MAP[name]}」的部分内容。
用户当前问的是：「{message}」
请从中提取跟这个问题最相关的3-5条关键信息，用简洁的要点列出。
不要添加原文没有的内容。

原文：
{raw[:2000]}"""

        try:
            resp2 = llm_client.client.chat.completions.create(
                model=llm_client.model,
                messages=[{"role": "user", "content": summary_prompt}],
                max_tokens=200,
                temperature=0.3,
            )
            summary = resp2.choices[0].message.content.strip()
            extra_parts.append(f"【{NAME_MAP[name]}】\n{summary}")
        except Exception:
            # 摘要失败就截前500字保底
            extra_parts.append(f"【{NAME_MAP[name]}】\n{raw[:500]}")

    if not extra_parts:
        return ""

    return "【人设参考资料·请以此为准】回答人物相关问题必须依据以下资料，资料没有的内容不要瞎编。\n\n" + "\n\n".join(extra_parts)
