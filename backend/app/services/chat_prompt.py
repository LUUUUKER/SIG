"""
概览 / Overview
---------------
把"用户消息 + 历史 + 材料"拼成发给模型的请求（阶段 3b）。消息顺序：
system（规则 + 当前洛杉矶时间 + 用户所在页面）→ system（编号材料，含演示警告）→ system（管理清单，3c-1）→
历史 → 本条用户消息；有管理清单时同时提供 7 个管理工具。
Builds the LLM request: rules and context first, numbered materials next, the management snapshot
(3c-1, together with the management tools), then the history and the new user message.

包含 / Contents
- SYSTEM_RULES：sig 的行为规则（中文、只依据材料陈述新闻事实、用 [n] 引用、用工具提出管理修改并等用户确认、活动未接入）。
- DEMO_WARNING：材料中有演示内容时的警告。/ warning added when materials include demo content.
- CONTENT_TYPE_NAMES：内容类型代码 → 中文。/ content type names.
- format_local_time(moment)：转成洛杉矶时间文本。/ Los Angeles time text.
- render_materials(context)：把材料排成带编号的文本。/ numbered materials text.
- build_llm_request(request, context, now, snapshot=None)：入口，输出 LLMRequest(purpose="chat")；给了清单就附上清单与工具。
  entry point; a snapshot adds the snapshot message and the tools.
"""

from datetime import datetime
from zoneinfo import ZoneInfo

from app.llm.provider import LLMMessage, LLMRequest
from app.schemas.chat import ChatRequestIn
from app.services.chat_context import ChatContext, ChatMaterial
from app.services.chat_management import ManagementSnapshot, render_snapshot
from app.services.chat_tools import MANAGEMENT_TOOLS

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
6. 用户想新建、修改、归档、恢复领域，或新建、修改、删除信息源时，调用对应的工具提出修改，并用一两句话说明你准备做什么。修改要等用户在确认卡上点"确认执行"后才生效，不要说"已经完成"。只能使用管理清单里的 D / S 编号。新建信息源的网址必须是用户亲自给出的，用户没给就请他提供，不要自己猜。调整领域顺序、管理收藏夹请用户在页面上操作。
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


def build_llm_request(
    request: ChatRequestIn, context: ChatContext, now: datetime, snapshot: ManagementSnapshot | None = None
) -> LLMRequest:
    """
    拼装模型请求 / Build the LLM request.
    输入 / Input: request（本条消息与历史）、context（材料）、now、snapshot（管理清单，可省略）。
    输出 / Output: LLMRequest(purpose="chat")；有清单时 tools 为 7 个管理工具。/ tools set when a snapshot is given.
    步骤 / Steps
    1. system：规则 + 当前洛杉矶时间 + 用户所在页面。/ rules, local time, page.
    2. system：材料文本。/ materials.
    3. system：管理清单（有才加）。/ the management snapshot, if any.
    4. 历史消息，按原顺序。/ history in order.
    5. 本条用户消息。/ the new user message.
    """
    page_name = PAGE_KIND_NAMES.get(context.kind, context.kind)
    situation = f"当前时间：{format_local_time(now)}（洛杉矶时间）。\n用户正在看：{page_name}「{context.label}」。"
    messages = [LLMMessage("system", f"{SYSTEM_RULES}\n\n{situation}")]  # 步骤 1 / Step 1
    messages.append(LLMMessage("system", render_materials(context)))  # 步骤 2 / Step 2
    if snapshot is not None:
        messages.append(LLMMessage("system", render_snapshot(snapshot)))  # 步骤 3 / Step 3
    messages += [LLMMessage(item.role, item.content) for item in request.history]  # 步骤 4 / Step 4
    messages.append(LLMMessage("user", request.text))  # 步骤 5 / Step 5
    tools = list(MANAGEMENT_TOOLS) if snapshot is not None else []
    return LLMRequest(purpose=CHAT_PURPOSE, messages=messages, tools=tools)
