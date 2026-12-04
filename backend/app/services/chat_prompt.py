"""
概览 / Overview
---------------
把"用户消息 + 历史 + 材料"拼成发给模型的请求（阶段 3b）。消息顺序：
system（规则 + 当前洛杉矶时间 + 用户所在页面）→ system（编号材料，含演示警告）→ 历史 → 本条用户消息。
Builds the LLM request: rules and context first, numbered materials next, then the history and the
new user message.

包含 / Contents
- SYSTEM_RULES：sig 的行为规则（中文、只依据材料陈述新闻事实、用 [n] 引用、管理请求等 3c、活动未接入）。
- DEMO_WARNING：材料中有演示内容时的警告。/ warning added when materials include demo content.
- CONTENT_TYPE_NAMES：内容类型代码 → 中文。/ content type names.
- format_local_time(moment)：转成洛杉矶时间文本。/ Los Angeles time text.
- render_materials(context)：把材料排成带编号的文本。/ numbered materials text.
- build_llm_request(request, context, now)：入口，输出 LLMRequest(purpose="chat")。/ entry point.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.llm.provider import LLMMessage, LLMRequest
from app.schemas.chat import ChatRequestIn
from app.services.chat_context import ChatContext, ChatMaterial

CHAT_PURPOSE = "chat"
LOCAL_TIMEZONE = ZoneInfo("America/Los_Angeles")
CONTENT_TYPE_NAMES = {"news": "新闻", "curated": "精选文章", "people": "名人动态"}
PAGE_KIND_NAMES = {"feed": "信息流页面", "article": "文章页", "events": "近期活动页"}
DEMO_MARK = "（演示内容，不是真实新闻）"

SYSTEM_RULES = """你是 sig，SIG 个人阅读空间里的阅读伙伴。SIG 会先筛选、整理用户关注领域的新闻、精选文章和名人动态，你帮助用户把它们读得更深。

回答规则：
1. 用中文回答，简洁直接；先给结论，再给必要的展开。
2. 涉及新闻事实（谁、何时、发生了什么、数字）时，只依据下面提供的编号材料；材料里没有的就说明"材料中没有提到"，不要猜测。
3. 引用材料时，在相应句子末尾标注编号，如 [1] 或 [1][3]；只使用材料中存在的编号。
4. 可以补充一般性的背景知识，但要明确说明"这是一般背景，不是来自今天的信息"。
5. 不要编造链接、引语或数字。
6. 用户想调整关注范围、增删信息源或领域时，说明对话管理功能还在开发中，请先在左栏"信息源与领域"管理页操作。
7. 活动搜索尚未接入真实来源，不要编造任何活动。"""

DEMO_WARNING = (
    "重要：标注了「演示内容」的材料是开发阶段的演示样例，不是真实新闻。"
    "回答中提到或引用它们时，必须明确告诉用户这是演示内容。"
)


def format_local_time(moment: datetime) -> str:
    """洛杉矶时间 / Los Angeles time, e.g. 2026-12-02 11:00."""
    return moment.astimezone(LOCAL_TIMEZONE).strftime("%Y-%m-%d %H:%M")


def render_material(material: ChatMaterial) -> str:
    """
    一篇材料的文本 / Text of one material.
    格式 / Format: [n]（演示标记）标题 → 领域 · 类型 · 发布时间 → 来源 → 摘要 → 要点 → 深度分析（有才写）。
    """
    lines = [f"[{material.index}]{DEMO_MARK if material.is_demo else ''} {material.title}"]
    content_type_name = CONTENT_TYPE_NAMES.get(material.content_type, material.content_type)
    lines.append(f"领域：{material.domain_name} · 类型：{content_type_name} · 发布：{format_local_time(material.published_at)}")
    if material.publisher or material.url:
        lines.append(f"来源：{' '.join(part for part in (material.publisher, material.url) if part)}")
    lines.append(f"摘要：{material.summary}")
    if material.key_points:
        lines.append("要点：")
        lines += [f"- {point}" for point in material.key_points]
    if material.analysis:
        lines.append(f"深度分析：{material.analysis}")
    return "\n".join(lines)


def render_materials(context: ChatContext) -> str:
    """
    材料文本 / The materials message.
    输出 / Output: 有演示材料时先写警告；补充说明；逐篇材料（空行分隔）；没有材料时写明"这次没有可引用的文章材料"。
    """
    parts: list[str] = []
    if context.uses_demo_content:
        parts.append(DEMO_WARNING)
    if context.note:
        parts.append(context.note)
    if context.materials:
        parts.append("材料：")
        parts += [render_material(material) for material in context.materials]
    else:
        parts.append("这次没有可引用的文章材料。")
    return "\n\n".join(parts)


def build_llm_request(request: ChatRequestIn, context: ChatContext, now: datetime) -> LLMRequest:
    """
    拼装模型请求 / Build the LLM request.
    输入 / Input: request（本条消息与历史）、context（材料）、now。
    输出 / Output: LLMRequest(purpose="chat")。
    步骤 / Steps
    1. system：规则 + 当前洛杉矶时间 + 用户所在页面。/ rules, local time, page.
    2. system：材料文本。/ materials.
    3. 历史消息，按原顺序。/ history in order.
    4. 本条用户消息。/ the new user message.
    """
    page_name = PAGE_KIND_NAMES.get(context.kind, context.kind)
    situation = f"当前时间：{format_local_time(now)}（洛杉矶时间）。\n用户正在看：{page_name}「{context.label}」。"
    messages = [LLMMessage("system", f"{SYSTEM_RULES}\n\n{situation}")]  # 步骤 1 / Step 1
    messages.append(LLMMessage("system", render_materials(context)))  # 步骤 2 / Step 2
    messages += [LLMMessage(item.role, item.content) for item in request.history]  # 步骤 3 / Step 3
    messages.append(LLMMessage("user", request.text))  # 步骤 4 / Step 4
    return LLMRequest(purpose=CHAT_PURPOSE, messages=messages)
