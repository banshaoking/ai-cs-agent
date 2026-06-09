"""核心 Agent 调度逻辑 - 技能路由 + 多模态处理 + Agent Loop"""
import json
import base64
from openai import AsyncOpenAI
from typing import Optional
from skills import KnowledgeBaseSkill, TicketSkill
import config


class CustomerServiceAgent:
    """
    智能客服 Agent

    核心设计：Agent Loop 模式
    1. 将用户消息 + 技能定义发给 LLM
    2. LLM 决定：直接回复 or 调用技能
    3. 如果调用技能 → 执行技能 → 将结果回传 LLM → 重复步骤 2
    4. 直到 LLM 不再调用任何技能，返回最终回复
    """

    def __init__(self):
        self.client = AsyncOpenAI(
            api_key=config.OPENAI_API_KEY,
            base_url=config.OPENAI_BASE_URL,
        )
        self.model = config.OPENAI_MODEL

        # 初始化技能实例
        self.knowledge_skill = KnowledgeBaseSkill(
            persist_dir=config.CHROMA_PERSIST_DIR
        )
        self.ticket_skill = TicketSkill(
            db_path=config.TICKET_DB_PATH
        )

        # 注册技能表：name → (skill实例, 执行方法)
        self._skill_registry = {
            "search_knowledge": self.knowledge_skill,
            "create_ticket": self.ticket_skill,
        }

        # 传给 LLM 的工具定义（OpenAI function calling 格式）
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "search_knowledge",
                    "description": "从知识库中检索与用户问题相关的答案。当用户询问产品信息、常见问题、使用指南、功能说明时调用此技能。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {
                                "type": "string",
                                "description": "用于语义检索的关键词或问题，尽量具体"
                            }
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "create_ticket",
                    "description": "创建人工客服工单。当下列情况出现时调用：知识库检索后仍无法解答、问题需要人工介入处理、用户明确要求转人工或创建工单。",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "title": {
                                "type": "string",
                                "description": "工单标题，一句话概括用户问题"
                            },
                            "description": {
                                "type": "string",
                                "description": "问题的详细描述，包含用户反馈的所有信息和已尝试的解决方案"
                            },
                            "priority": {
                                "type": "string",
                                "enum": ["low", "medium", "high"],
                                "description": "优先级：low=一般咨询, medium=需要尽快处理, high=紧急问题"
                            }
                        },
                        "required": ["title", "description", "priority"]
                    }
                }
            }
        ]

    async def init(self):
        """异步初始化（创建数据库表等）"""
        await self.ticket_skill.init_db()
        print("[Agent] 智能客服 Agent 初始化完成")

    def _build_messages(
        self,
        user_message: str,
        image_base64: Optional[str] = None,
        history: list = None
    ) -> list:
        """构建发给 LLM 的消息列表"""
        messages = [{"role": "system", "content": config.SYSTEM_PROMPT}]

        # 添加历史对话（最多保留最近 10 轮）
        if history:
            trimmed = history[-20:] if len(history) > 20 else history
            messages.extend(trimmed)

        # 构建用户消息（多模态 or 纯文本）
        if image_base64:
            user_content = [
                {
                    "type": "text",
                    "text": user_message or "请分析这张图片中的内容，如果涉及问题请帮我解决。"
                },
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/jpeg;base64,{image_base64}"
                    }
                }
            ]
            messages.append({"role": "user", "content": user_content})
        else:
            messages.append({"role": "user", "content": user_message})

        return messages

    async def _execute_skill(self, func_name: str, func_args: dict, image_base64: Optional[str] = None) -> str:
        """执行指定技能并返回结果字符串"""
        skill = self._skill_registry.get(func_name)
        if not skill:
            return f"错误：未知技能 '{func_name}'"

        try:
            if func_name == "search_knowledge":
                return await skill.execute(
                    query=func_args.get("query", "")
                )
            elif func_name == "create_ticket":
                return await skill.execute(
                    title=func_args.get("title", "用户咨询"),
                    description=func_args.get("description", ""),
                    priority=func_args.get("priority", "medium"),
                    image_url="用户上传了图片" if image_base64 else None
                )
            else:
                return f"错误：技能 '{func_name}' 未实现执行逻辑"
        except Exception as e:
            return f"技能执行出错：{str(e)}"

    async def chat(
        self,
        user_message: str,
        image_base64: Optional[str] = None,
        history: list = None
    ) -> dict:
        """
        处理用户消息的主入口 — Agent Loop 模式

        返回:
            {
                "reply": str,
                "skills_used": list[str],   # 本次用到的所有技能
                "image_analyzed": bool
            }
        """
        messages = self._build_messages(user_message, image_base64, history)
        skills_used = []

        # ===== Agent Loop：最多循环 5 轮防止死循环 =====
        for turn in range(5):
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                tools=self.tools,
                tool_choice="auto",
                max_tokens=2000,
            )

            assistant_msg = response.choices[0].message

            # LLM 没有调用任何技能 → 循环结束，这就是最终回复
            if not assistant_msg.tool_calls:
                final_reply = assistant_msg.content or "抱歉，我暂时无法回答您的问题。"
                break

            # LLM 调用了技能 → 逐个执行
            # 先把 assistant 消息（含 tool_calls）加入 messages
            messages.append(assistant_msg)

            # 执行每个 tool_call 并回传结果
            for tool_call in assistant_msg.tool_calls:
                func_name = tool_call.function.name
                func_args = json.loads(tool_call.function.arguments)

                print(f"[Agent] Turn {turn + 1} | 调用技能: {func_name} | 参数: {func_args}")

                # 执行技能
                skill_result = await self._execute_skill(func_name, func_args, image_base64)

                # 记录使用的技能
                skill_label = {"search_knowledge": "知识库检索", "create_ticket": "工单创建"}.get(func_name, func_name)
                if skill_label not in skills_used:
                    skills_used.append(skill_label)

                # 将技能结果作为 tool message 回传给 LLM
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": skill_result,
                })

            # 继续循环，让 LLM 根据技能结果决定下一步
        else:
            # 循环 5 轮仍未结束，强制返回
            final_reply = "处理过程较复杂，我已记录您的问题，建议创建工单由人工处理。"

        return {
            "reply": final_reply,
            "skills_used": skills_used,
            "image_analyzed": image_base64 is not None,
        }
