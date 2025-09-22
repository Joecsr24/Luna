# Copyright (c) 2025 Bytedance Ltd. and/or its affiliates
# SPDX-License-Identifier: MIT

import base64
import json
import logging
# from typing import Annotated, List, cast
from typing import Annotated, List, cast, Any, Optional, Tuple
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from langchain_core.messages import AIMessageChunk, BaseMessage, ToolMessage
from langgraph.types import Command
from langgraph.store.memory import InMemoryStore
from langgraph.checkpoint.mongodb import AsyncMongoDBSaver
# from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
# from psycopg_pool import AsyncConnectionPool

# from src.config.configuration import get_recursion_limit, get_bool_env, get_str_env
from src.config.configuration import get_recursion_limit, get_bool_env, get_str_env, get_int_env
from src.config.report_style import ReportStyle
from src.config.tools import SELECTED_RAG_PROVIDER
from src.graph.builder import build_graph_with_memory
from src.llms.llm import get_configured_llm_models
from src.podcast.graph.builder import build_graph as build_podcast_graph
from src.ppt.graph.builder import build_graph as build_ppt_graph
from src.prompt_enhancer.graph.builder import build_graph as build_prompt_enhancer_graph
from src.prose.graph.builder import build_graph as build_prose_graph
from src.rag.builder import build_retriever
from src.rag.retriever import Resource
from src.server.chat_request import (
    ChatRequest,
    EnhancePromptRequest,
    GeneratePodcastRequest,
    GeneratePPTRequest,
    GenerateProseRequest,
    TTSRequest,
)
from src.server.config_request import ConfigResponse
from src.server.mcp_request import MCPServerMetadataRequest, MCPServerMetadataResponse
from src.server.mcp_utils import load_mcp_tools
from src.server.rag_request import (
    RAGConfigResponse,
    RAGResourceRequest,
    RAGResourcesResponse,
)
from src.tools import VolcengineTTS
from src.graph.checkpoint import chat_stream_message
from src.utils.json_utils import sanitize_args

logger = logging.getLogger(__name__)

INTERNAL_SERVER_ERROR_DETAIL = "Internal Server Error"

# ===================== 输入校验与截断（A 方案）工具函数开始 =====================

def _safe_truncate(text: str, max_len: int, suffix: str = "…") -> str:
    """
    函数目的:
        安全截断字符串，超长时保留前 max_len 个字符并追加后缀（默认 …）。
    输入参数:
        - text: 需要截断的原始字符串
        - max_len: 允许的最大字符数
        - suffix: 截断后拼接的后缀标记，默认 “…”
    返回值:
        - 截断后的字符串（若未超长则原样返回）
    """
    if not isinstance(text, str):
        return text
    if max_len <= 0:
        return ""
    if len(text) <= max_len:
        return text
    # 预留后缀长度，避免截断后整体超过 max_len
    keep = max(0, max_len - len(suffix))
    return (text[:keep] + suffix) if keep > 0 else suffix


def _get_input_guard_env() -> dict:
    """
    函数目的:
        读取输入校验与截断相关的环境变量，提供默认值，避免散落在业务逻辑中。
    输入参数:
        - 无
    返回值:
        - 包含以下键的字典:
            ENABLE_INPUT_GUARD: 是否启用入参校验与截断（默认 True）
            INPUT_MAX_ITEM_CHARS: 单条文本最大字符数（默认 64000）
            INPUT_MAX_TOTAL_CHARS: 所有文本累计最大字符数（默认 129024）
            INPUT_ALLOW_TRUNCATION: 超限时是否允许截断（默认 True）
            INPUT_TRUNCATE_SUFFIX: 截断后缀（默认 …）
    """
    try:
        enabled = get_bool_env("ENABLE_INPUT_GUARD", True)
    except Exception:
        enabled = True
    try:
        max_item = get_int_env("INPUT_MAX_ITEM_CHARS", 64000)
    except Exception:
        max_item = 64000
    try:
        max_total = get_int_env("INPUT_MAX_TOTAL_CHARS", 129024)
    except Exception:
        max_total = 129024
    try:
        allow_trunc = get_bool_env("INPUT_ALLOW_TRUNCATION", True)
    except Exception:
        allow_trunc = True
    try:
        suffix = get_str_env("INPUT_TRUNCATE_SUFFIX", "…")
    except Exception:
        suffix = "…"

    return {
        "ENABLE_INPUT_GUARD": enabled,
        "INPUT_MAX_ITEM_CHARS": max_item,
        "INPUT_MAX_TOTAL_CHARS": max_total,
        "INPUT_ALLOW_TRUNCATION": allow_trunc,
        "INPUT_TRUNCATE_SUFFIX": suffix,
    }


def _message_text_length_and_truncate_inplace(msg: dict, max_item: int, allow_trunc: bool, suffix: str, thread_id: str) -> int:
    """
    函数目的:
        计算单条消息中“文本型内容”的字符数，并在必要时对该消息内的文本内容做就地截断（不改变消息结构）。
    输入参数:
        - msg: 单条消息字典，期望包含键 role/content
        - max_item: 单条文本的最大字符数
        - allow_trunc: 是否允许截断
        - suffix: 截断后缀
        - thread_id: 线程ID，用于日志定位
    返回值:
        - 该消息内“文本型内容”的累计字符数（截断后重新统计）
    说明:
        - 当 content 为 str 时：按需截断 msg["content"]
        - 当 content 为 list[dict|str] 时：仅处理其中 text 字段或纯字符串项
        - 其他类型不做处理
    """
    content = msg.get("content", "")
    total_len = 0
    # 处理字符串内容
    if isinstance(content, str):
        original_len = len(content)
        if original_len > max_item and allow_trunc:
            truncated = _safe_truncate(content, max_item, suffix)
            msg["content"] = truncated
            logger.warning(
                f"[input-guard] single message truncated (str). thread={thread_id}, role={msg.get('role','')}, "
                f"original_len={original_len}, new_len={len(truncated)}, max_item={max_item}"
            )
        total_len += len(msg.get("content", ""))
        return total_len

    # 处理列表内容（多模态/富文本）
    if isinstance(content, list):
        # 用 enumerate 可就地修改
        for idx, part in enumerate(content):
            if isinstance(part, dict):
                # 优先识别常见文本字段
                part_type = part.get("type", "")
                if part_type in ("text", "input_text", "plain_text", "markdown"):
                    text_val = part.get("text", "")
                    if isinstance(text_val, str):
                        original_len = len(text_val)
                        if original_len > max_item and allow_trunc:
                            part["text"] = _safe_truncate(text_val, max_item, suffix)
                            logger.warning(
                                f"[input-guard] single message truncated (list.text). thread={thread_id}, role={msg.get('role','')}, "
                                f"original_len={original_len}, new_len={len(part['text'])}, max_item={max_item}"
                            )
                        total_len += len(part.get("text", ""))
                else:
                    # 其他类型（如图片）不计入文本长度
                    pass
            elif isinstance(part, str):
                original_len = len(part)
                if original_len > max_item and allow_trunc:
                    content[idx] = _safe_truncate(part, max_item, suffix)
                    logger.warning(
                        f"[input-guard] single message truncated (list.str). thread={thread_id}, role={msg.get('role','')}, "
                        f"original_len={original_len}, new_len={len(content[idx])}, max_item={max_item}"
                    )
                total_len += len(content[idx])
            else:
                # 其他类型不计入文本长度
                pass
        return total_len

    # 其他类型不计入文本长度
    return total_len


def _apply_input_guard(messages: List[dict], thread_id: str) -> List[dict]:
    """
    函数目的:
        对请求 messages 做最小化输入校验与截断，防止下游 LLM 提供商（如 DashScope）出现 400 invalid_parameter_error（长度范围 [1,129024]）。
    输入参数:
        - messages: 来自前端/调用方的消息数组（元素包含 role, content）
        - thread_id: 用于日志定位
    返回值:
        - 校验并可能就地截断后的消息数组；如不合法则抛出 HTTPException(400)
    行为细则:
        1) 拒绝空消息数组；
        2) 拒绝最后一条消息的“文本型内容”长度为 0；
        3) 对每条消息的“文本型内容”进行单条长度限制，必要时截断；
        4) 对累计文本长度进行总量限制：
           - 若允许截断，则尝试对“最后一条消息”的文本进行二次截断；
           - 如无法在不破坏结构的前提下满足限额，则抛出 400。
    """
    cfg = _get_input_guard_env()
    if not cfg.get("ENABLE_INPUT_GUARD", True):
        return messages

    if not messages:
        logger.warning(f"[input-guard] reject empty messages. thread={thread_id}")
        raise HTTPException(status_code=400, detail="messages should not be empty")

    max_item = int(cfg.get("INPUT_MAX_ITEM_CHARS", 64000))
    max_total = int(cfg.get("INPUT_MAX_TOTAL_CHARS", 129024))
    allow_trunc = bool(cfg.get("INPUT_ALLOW_TRUNCATION", True))
    suffix = str(cfg.get("INPUT_TRUNCATE_SUFFIX", "…"))

    # 逐条统计长度（并按需截断）
    total_len = 0
    for msg in messages:
        total_len += _message_text_length_and_truncate_inplace(
            msg, max_item=max_item, allow_trunc=allow_trunc, suffix=suffix, thread_id=thread_id
        )

    # 校验最后一条消息文本有效性
    last = messages[-1]
    last_len_after = _message_text_length_and_truncate_inplace(
        last, max_item=max_item, allow_trunc=False, suffix=suffix, thread_id=thread_id
    )
    if last_len_after <= 0:
        logger.warning(f"[input-guard] reject empty last message content. thread={thread_id}")
        raise HTTPException(status_code=400, detail="last message content should not be empty")

    # 总量限制（如有需要尝试对最后一条消息进行二次截断）
    if total_len > max_total:
        logger.warning(
            f"[input-guard] total length overflow. thread={thread_id}, total_len={total_len}, max_total={max_total}"
        )
        if not allow_trunc:
            raise HTTPException(status_code=400, detail="total content length exceeds limit")

        # 仅在 content 为 str 时进行二次截断（简化且不破坏结构），否则直接报错
        last_content = last.get("content", "")
        if isinstance(last_content, str):
            # 计算需要压缩到的长度
            allowed_for_last = max_total - (total_len - len(last_content))
            if allowed_for_last <= 0:
                raise HTTPException(status_code=400, detail="total content length exceeds limit and cannot be truncated safely")
            truncated = _safe_truncate(last_content, allowed_for_last, suffix)
            logger.warning(
                f"[input-guard] last message secondary truncate (str). thread={thread_id}, "
                f"original_len={len(last_content)}, new_len={len(truncated)}, allowed_for_last={allowed_for_last}"
            )
            last["content"] = truncated
        else:
            # 为避免破坏多模态结构，这里选择直接报错，后续可扩展更细致的 list 截断策略
            raise HTTPException(status_code=400, detail="total content length exceeds limit (unsupported content structure for truncation)")

    return messages

# ===================== 输入校验与截断（A 方案）工具函数结束 =====================

app = FastAPI(
    title="DeerFlow API",
    description="API for Deer",
    version="0.1.0",
)

# Add CORS middleware
# It's recommended to load the allowed origins from an environment variable
# for better security and flexibility across different environments.
allowed_origins_str = get_str_env("ALLOWED_ORIGINS", "http://localhost:3000")
allowed_origins = [origin.strip() for origin in allowed_origins_str.split(",")]

logger.info(f"Allowed origins: {allowed_origins}")

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,  # Restrict to specific origins
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],  # Use the configured list of methods
    allow_headers=["*"],  # Now allow all headers, but can be restricted further
)
in_memory_store = InMemoryStore()
graph = build_graph_with_memory()


@app.post("/api/chat/stream")
async def chat_stream(request: ChatRequest):
    # Check if MCP server configuration is enabled
    mcp_enabled = get_bool_env("ENABLE_MCP_SERVER_CONFIGURATION", False)

    # Validate MCP settings if provided
    if request.mcp_settings and not mcp_enabled:
        raise HTTPException(
            status_code=403,
            detail="MCP server configuration is disabled. Set ENABLE_MCP_SERVER_CONFIGURATION=true to enable MCP features.",
        )

    thread_id = request.thread_id
    if thread_id == "__default__":
        thread_id = str(uuid4())

    # 对 messages 进行入参校验与截断
    try:
        guarded_messages = _apply_input_guard(request.model_dump().get("messages", []), thread_id)
    except HTTPException:
        # 直接抛出给 FastAPI 处理
        raise
    except Exception as e:
        logger.error(f"[input-guard] unexpected error: {e}")
        raise HTTPException(status_code=400, detail="invalid messages")

    return StreamingResponse(
        _astream_workflow_generator(
            # request.model_dump()["messages"],
            guarded_messages,
            thread_id,
            request.resources,
            request.max_plan_iterations,
            request.max_step_num,
            request.max_search_results,
            request.auto_accepted_plan,
            request.interrupt_feedback,
            request.mcp_settings if mcp_enabled else {},
            request.enable_background_investigation,
            request.report_style,
            request.enable_deep_thinking,
        ),
        media_type="text/event-stream",
    )


def _process_tool_call_chunks(tool_call_chunks):
    """Process tool call chunks and sanitize arguments."""
    chunks = []
    for chunk in tool_call_chunks:
        chunks.append(
            {
                "name": chunk.get("name", ""),
                "args": sanitize_args(chunk.get("args", "")),
                "id": chunk.get("id", ""),
                "index": chunk.get("index", 0),
                "type": chunk.get("type", ""),
            }
        )
    return chunks


def _get_agent_name(agent, message_metadata):
    """Extract agent name from agent tuple."""
    agent_name = "unknown"
    if agent and len(agent) > 0:
        agent_name = agent[0].split(":")[0] if ":" in agent[0] else agent[0]
    else:
        agent_name = message_metadata.get("langgraph_node", "unknown")
    return agent_name


def _create_event_stream_message(
    message_chunk, message_metadata, thread_id, agent_name
):
    """Create base event stream message."""
    event_stream_message = {
        "thread_id": thread_id,
        "agent": agent_name,
        "id": message_chunk.id,
        "role": "assistant",
        "checkpoint_ns": message_metadata.get("checkpoint_ns", ""),
        "langgraph_node": message_metadata.get("langgraph_node", ""),
        "langgraph_path": message_metadata.get("langgraph_path", ""),
        "langgraph_step": message_metadata.get("langgraph_step", ""),
        "content": message_chunk.content,
    }

    # Add optional fields
    if message_chunk.additional_kwargs.get("reasoning_content"):
        event_stream_message["reasoning_content"] = message_chunk.additional_kwargs[
            "reasoning_content"
        ]

    if message_chunk.response_metadata.get("finish_reason"):
        event_stream_message["finish_reason"] = message_chunk.response_metadata.get(
            "finish_reason"
        )

    return event_stream_message


def _create_interrupt_event(thread_id, event_data):
    """Create interrupt event.

    Args:
        thread_id (str): 会话线程 ID，用于在事件流中标识当前对话线程。
        event_data (dict): 来自 graph astream 的事件数据，可能包含 "__interrupt__" 键，其值通常为包含中断对象的列表。

    Returns:
        dict: 规范化后的 SSE 事件字典（由 _make_event 封装），事件类型为 "interrupt"。

    说明:
        线上报错为 `'Interrupt' object has no attribute 'ns'`，说明中断对象在不同版本/实现下字段可能不同。
        这里对 id 与 content 提取逻辑进行了兼容性处理：优先读取 `.ns`，
        若无则尝试 `.id/.identifier/.name/.key`，再退化到字典键，最终回退为随机 uuid。
    """
    # 原始实现（因线上报错已不再安全，保留为注释以便回溯）：
    # return _make_event(
    #     "interrupt",
    #     {
    #         "thread_id": thread_id,
    #         "id": event_data["__interrupt__"][0].ns[0],
    #         "role": "assistant",
    #         "content": event_data["__interrupt__"][0].value,
    #         "finish_reason": "interrupt",
    #         "options": [
    #             {"text": "Edit plan", "value": "edit_plan"},
    #             {"text": "Start research", "value": "accepted"},
    #         ],
    #     },
    # )

    # 兼容性提取 "__interrupt__" 列表与首个中断对象
    try:
        interrupts = event_data.get("__interrupt__", []) if isinstance(event_data, dict) else []
    except Exception:
        interrupts = []
    interrupt_obj = interrupts[0] if interrupts else None

    # 提取中断 ID，尽可能兼容不同字段/形态
    interrupt_id = None
    if interrupt_obj is not None:
        # 1) 尝试属性 ns（兼容旧实现/单测）
        ns_attr = getattr(interrupt_obj, "ns", None)
        if ns_attr:
            try:
                if isinstance(ns_attr, (list, tuple)) and len(ns_attr) > 0:
                    interrupt_id = str(ns_attr[0])
                else:
                    interrupt_id = str(ns_attr)
            except Exception:
                interrupt_id = str(ns_attr)
        # 2) 常见替代属性
        if not interrupt_id:
            for attr_name in ("id", "identifier", "name", "key"):
                val = getattr(interrupt_obj, attr_name, None)
                if val:
                    interrupt_id = str(val)
                    break
        # 3) 若对象为 dict，尝试常见键
        if not interrupt_id and isinstance(interrupt_obj, dict):
            for key in ("ns", "id", "identifier", "name", "key"):
                if key in interrupt_obj and interrupt_obj[key] is not None:
                    val = interrupt_obj[key]
                    if key == "ns" and isinstance(val, (list, tuple)) and len(val) > 0:
                        interrupt_id = str(val[0])
                    else:
                        interrupt_id = str(val)
                    break
    # 4) 兜底：随机 uuid，保证事件可继续流转
    if not interrupt_id:
        interrupt_id = f"interrupt--{uuid4().hex}"

    # 提取内容（content）
    content_val = None
    if interrupt_obj is not None:
        content_val = getattr(interrupt_obj, "value", None)
        if content_val is None and isinstance(interrupt_obj, dict):
            content_val = interrupt_obj.get("value")
    if content_val is None:
        content_val = ""

    payload = {
        "thread_id": thread_id,
        "id": interrupt_id,
        "role": "assistant",
        "content": content_val,
        "finish_reason": "interrupt",
        "options": [
            {"text": "Edit plan", "value": "edit_plan"},
            {"text": "Start research", "value": "accepted"},
        ],
    }
    return _make_event("interrupt", payload)


def _process_initial_messages(message, thread_id):
    """Process initial messages and yield formatted events."""
    json_data = json.dumps(
        {
            "thread_id": thread_id,
            "id": "run--" + message.get("id", uuid4().hex),
            "role": "user",
            "content": message.get("content", ""),
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    chat_stream_message(
        thread_id, f"event: message_chunk\ndata: {json_data}\n\n", "none"
    )


async def _process_message_chunk(message_chunk, message_metadata, thread_id, agent):
    """Process a single message chunk and yield appropriate events."""
    agent_name = _get_agent_name(agent, message_metadata)
    event_stream_message = _create_event_stream_message(
        message_chunk, message_metadata, thread_id, agent_name
    )

    if isinstance(message_chunk, ToolMessage):
        # Tool Message - Return the result of the tool call
        event_stream_message["tool_call_id"] = message_chunk.tool_call_id
        yield _make_event("tool_call_result", event_stream_message)
    elif isinstance(message_chunk, AIMessageChunk):
        # AI Message - Raw message tokens
        if message_chunk.tool_calls:
            # AI Message - Tool Call
            event_stream_message["tool_calls"] = message_chunk.tool_calls
            event_stream_message["tool_call_chunks"] = message_chunk.tool_call_chunks
            event_stream_message["tool_call_chunks"] = _process_tool_call_chunks(
                message_chunk.tool_call_chunks
            )
            yield _make_event("tool_calls", event_stream_message)
        elif message_chunk.tool_call_chunks:
            # AI Message - Tool Call Chunks
            event_stream_message["tool_call_chunks"] = _process_tool_call_chunks(
                message_chunk.tool_call_chunks
            )
            yield _make_event("tool_call_chunks", event_stream_message)
        else:
            # AI Message - Raw message tokens
            yield _make_event("message_chunk", event_stream_message)


async def _stream_graph_events(
    graph_instance, workflow_input, workflow_config, thread_id
):
    """Stream events from the graph and process them."""
    try:
        async for agent, _, event_data in graph_instance.astream(
            workflow_input,
            config=workflow_config,
            stream_mode=["messages", "updates"],
            subgraphs=True,
        ):
            try:
                if isinstance(event_data, dict):
                    if "__interrupt__" in event_data:
                        yield _create_interrupt_event(thread_id, event_data)
                    continue

                message_chunk, message_metadata = cast(
                    tuple[BaseMessage, dict[str, any]], event_data
                )

                async for event in _process_message_chunk(
                    message_chunk, message_metadata, thread_id, agent
                ):
                    yield event
            except Exception as e:
                logger.error(f"Error processing event data: {e}")
                # Send error event but continue processing
                error_event = _make_event("error", {
                    "thread_id": thread_id,
                    "error": "Event processing error",
                    "message": str(e)
                })
                yield error_event
    except Exception as e:
        logger.error(f"Error in graph streaming: {e}")
        # Send final error event and close stream
        try:
            error_event = _make_event("error", {
                "thread_id": thread_id,
                "error": "Graph streaming error",
                "message": str(e)
            })
            yield error_event
        except Exception as json_error:
            logger.error(f"Error creating final error event: {json_error}")
            # Fallback to simple string response
            yield f"event: error\ndata: {{\"error\": \"Graph streaming failed\"}}\n\n"


async def _astream_workflow_generator(
    messages: List[dict],
    thread_id: str,
    resources: List[Resource],
    max_plan_iterations: int,
    max_step_num: int,
    max_search_results: int,
    auto_accepted_plan: bool,
    interrupt_feedback: str,
    mcp_settings: dict,
    enable_background_investigation: bool,
    report_style: ReportStyle,
    enable_deep_thinking: bool,
):
    try:
        # Process initial messages
        for message in messages:
            if isinstance(message, dict) and "content" in message:
                _process_initial_messages(message, thread_id)

        # Prepare workflow input
        workflow_input = {
            "messages": messages,
            "plan_iterations": 0,
            "final_report": "",
            "current_plan": None,
            "observations": [],
            "auto_accepted_plan": auto_accepted_plan,
            "enable_background_investigation": enable_background_investigation,
            "research_topic": messages[-1]["content"] if messages else "",
        }

        if not auto_accepted_plan and interrupt_feedback:
            resume_msg = f"[{interrupt_feedback}]"
            if messages:
                resume_msg += f" {messages[-1]['content']}"
            workflow_input = Command(resume=resume_msg)

        # Prepare workflow config
        workflow_config = {
            "thread_id": thread_id,
            "resources": resources,
            "max_plan_iterations": max_plan_iterations,
            "max_step_num": max_step_num,
            "max_search_results": max_search_results,
            "mcp_settings": mcp_settings,
            "report_style": report_style.value,
            "enable_deep_thinking": enable_deep_thinking,
            "recursion_limit": get_recursion_limit(),
        }

        checkpoint_saver = get_bool_env("LANGGRAPH_CHECKPOINT_SAVER", False)
        checkpoint_url = get_str_env("LANGGRAPH_CHECKPOINT_DB_URL", "")
        # Handle checkpointer if configured
        connection_kwargs = {
            "autocommit": True,
            "row_factory": "dict_row",
            "prepare_threshold": 0,
        }
        if checkpoint_saver and checkpoint_url != "":
            if checkpoint_url.startswith("postgresql://"):
                try:
                    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
                    from psycopg_pool import AsyncConnectionPool
                    
                    logger.info("start async postgres checkpointer.")
                    async with AsyncConnectionPool(
                        checkpoint_url, kwargs=connection_kwargs
                    ) as conn:
                        checkpointer = AsyncPostgresSaver(conn)
                        await checkpointer.setup()
                        graph.checkpointer = checkpointer
                        graph.store = in_memory_store
                        async for event in _stream_graph_events(
                            graph, workflow_input, workflow_config, thread_id
                        ):
                            yield event
                except ImportError as e:
                    logger.error(f"PostgreSQL dependencies not available: {e}")
                    logger.info("Falling back to in-memory storage without checkpointing")
                    async for event in _stream_graph_events(
                        graph, workflow_input, workflow_config, thread_id
                    ):
                        yield event
                except Exception as e:
                    logger.error(f"Error with PostgreSQL checkpointer: {e}")
                    # Send error event and close stream properly
                    error_event = _make_event("error", {
                        "thread_id": thread_id,
                        "error": "Database connection error",
                        "message": str(e)
                    })
                    yield error_event
                    return

            if checkpoint_url.startswith("mongodb://"):
                try:
                    logger.info("start async mongodb checkpointer.")
                    async with AsyncMongoDBSaver.from_conn_string(
                        checkpoint_url
                    ) as checkpointer:
                        graph.checkpointer = checkpointer
                        graph.store = in_memory_store
                        async for event in _stream_graph_events(
                            graph, workflow_input, workflow_config, thread_id
                        ):
                            yield event
                except Exception as e:
                    logger.error(f"Error with MongoDB checkpointer: {e}")
                    # Send error event and close stream properly
                    error_event = _make_event("error", {
                        "thread_id": thread_id,
                        "error": "Database connection error",
                        "message": str(e)
                    })
                    yield error_event
                    return
        else:
            # Use graph without MongoDB checkpointer
            async for event in _stream_graph_events(
                graph, workflow_input, workflow_config, thread_id
            ):
                yield event
    except Exception as e:
        logger.error(f"Error in workflow generator: {e}")
        # Send error event and close stream properly
        try:
            error_event = _make_event("error", {
                "thread_id": thread_id,
                "error": "Workflow execution error",
                "message": str(e)
            })
            yield error_event
        except Exception as json_error:
            logger.error(f"Error creating error event: {json_error}")
            # Fallback to simple string response
            yield f"event: error\ndata: {{\"error\": \"Internal server error\"}}\n\n"


def _make_event(event_type: str, data: dict[str, any]):
    if data.get("content") == "":
        data.pop("content")
    # Ensure JSON serialization with proper encoding
    try:
        json_data = json.dumps(data, ensure_ascii=False)

        finish_reason = data.get("finish_reason", "")
        chat_stream_message(
            data.get("thread_id", ""),
            f"event: {event_type}\ndata: {json_data}\n\n",
            finish_reason,
        )

        return f"event: {event_type}\ndata: {json_data}\n\n"
    except (TypeError, ValueError) as e:
        logger.error(f"Error serializing event data: {e}")
        # Return a safe error event
        error_data = json.dumps({"error": "Serialization failed"}, ensure_ascii=False)
        return f"event: error\ndata: {error_data}\n\n"


@app.post("/api/tts")
async def text_to_speech(request: TTSRequest):
    """Convert text to speech using volcengine TTS API."""
    app_id = get_str_env("VOLCENGINE_TTS_APPID", "")
    if not app_id:
        raise HTTPException(status_code=400, detail="VOLCENGINE_TTS_APPID is not set")
    access_token = get_str_env("VOLCENGINE_TTS_ACCESS_TOKEN", "")
    if not access_token:
        raise HTTPException(
            status_code=400, detail="VOLCENGINE_TTS_ACCESS_TOKEN is not set"
        )

    try:
        cluster = get_str_env("VOLCENGINE_TTS_CLUSTER", "volcano_tts")
        voice_type = get_str_env("VOLCENGINE_TTS_VOICE_TYPE", "BV700_V2_streaming")

        tts_client = VolcengineTTS(
            appid=app_id,
            access_token=access_token,
            cluster=cluster,
            voice_type=voice_type,
        )
        # Call the TTS API
        result = tts_client.text_to_speech(
            text=request.text[:1024],
            encoding=request.encoding,
            speed_ratio=request.speed_ratio,
            volume_ratio=request.volume_ratio,
            pitch_ratio=request.pitch_ratio,
            text_type=request.text_type,
            with_frontend=request.with_frontend,
            frontend_type=request.frontend_type,
        )

        if not result["success"]:
            raise HTTPException(status_code=500, detail=str(result["error"]))

        # Decode the base64 audio data
        audio_data = base64.b64decode(result["audio_data"])

        # Return the audio file
        return Response(
            content=audio_data,
            media_type=f"audio/{request.encoding}",
            headers={
                "Content-Disposition": (
                    f"attachment; filename=tts_output.{request.encoding}"
                )
            },
        )

    except Exception as e:
        logger.exception(f"Error in TTS endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=INTERNAL_SERVER_ERROR_DETAIL)


@app.post("/api/podcast/generate")
async def generate_podcast(request: GeneratePodcastRequest):
    try:
        report_content = request.content
        print(report_content)
        workflow = build_podcast_graph()
        final_state = workflow.invoke({"input": report_content})
        audio_bytes = final_state["output"]
        return Response(content=audio_bytes, media_type="audio/mp3")
    except Exception as e:
        logger.exception(f"Error occurred during podcast generation: {str(e)}")
        raise HTTPException(status_code=500, detail=INTERNAL_SERVER_ERROR_DETAIL)


@app.post("/api/ppt/generate")
async def generate_ppt(request: GeneratePPTRequest):
    try:
        report_content = request.content
        print(report_content)
        workflow = build_ppt_graph()
        final_state = workflow.invoke({"input": report_content})
        generated_file_path = final_state["generated_file_path"]
        with open(generated_file_path, "rb") as f:
            ppt_bytes = f.read()
        return Response(
            content=ppt_bytes,
            media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        )
    except Exception as e:
        logger.exception(f"Error occurred during ppt generation: {str(e)}")
        raise HTTPException(status_code=500, detail=INTERNAL_SERVER_ERROR_DETAIL)


@app.post("/api/prose/generate")
async def generate_prose(request: GenerateProseRequest):
    try:
        sanitized_prompt = request.prompt.replace("\r\n", "").replace("\n", "")
        logger.info(f"Generating prose for prompt: {sanitized_prompt}")
        workflow = build_prose_graph()
        events = workflow.astream(
            {
                "content": request.prompt,
                "option": request.option,
                "command": request.command,
            },
            stream_mode="messages",
            subgraphs=True,
        )
        return StreamingResponse(
            (f"data: {event[0].content}\n\n" async for _, event in events),
            media_type="text/event-stream",
        )
    except Exception as e:
        logger.exception(f"Error occurred during prose generation: {str(e)}")
        raise HTTPException(status_code=500, detail=INTERNAL_SERVER_ERROR_DETAIL)


@app.post("/api/prompt/enhance")
async def enhance_prompt(request: EnhancePromptRequest):
    try:
        sanitized_prompt = request.prompt.replace("\r\n", "").replace("\n", "")
        logger.info(f"Enhancing prompt: {sanitized_prompt}")

        # Convert string report_style to ReportStyle enum
        report_style = None
        if request.report_style:
            try:
                # Handle both uppercase and lowercase input
                style_mapping = {
                    "ACADEMIC": ReportStyle.ACADEMIC,
                    "POPULAR_SCIENCE": ReportStyle.POPULAR_SCIENCE,
                    "NEWS": ReportStyle.NEWS,
                    "SOCIAL_MEDIA": ReportStyle.SOCIAL_MEDIA,
                }
                report_style = style_mapping.get(
                    request.report_style.upper(), ReportStyle.ACADEMIC
                )
            except Exception:
                # If invalid style, default to ACADEMIC
                report_style = ReportStyle.ACADEMIC
        else:
            report_style = ReportStyle.ACADEMIC

        workflow = build_prompt_enhancer_graph()
        final_state = workflow.invoke(
            {
                "prompt": request.prompt,
                "context": request.context,
                "report_style": report_style,
            }
        )
        return {"result": final_state["output"]}
    except Exception as e:
        logger.exception(f"Error occurred during prompt enhancement: {str(e)}")
        raise HTTPException(status_code=500, detail=INTERNAL_SERVER_ERROR_DETAIL)


@app.post("/api/mcp/server/metadata", response_model=MCPServerMetadataResponse)
async def mcp_server_metadata(request: MCPServerMetadataRequest):
    """Get information about an MCP server."""
    # Check if MCP server configuration is enabled
    if not get_bool_env("ENABLE_MCP_SERVER_CONFIGURATION", False):
        raise HTTPException(
            status_code=403,
            detail="MCP server configuration is disabled. Set ENABLE_MCP_SERVER_CONFIGURATION=true to enable MCP features.",
        )

    try:
        # Set default timeout with a longer value for this endpoint
        timeout = 300  # Default to 300 seconds for this endpoint

        # Use custom timeout from request if provided
        if request.timeout_seconds is not None:
            timeout = request.timeout_seconds

        # Load tools from the MCP server using the utility function
        tools = await load_mcp_tools(
            server_type=request.transport,
            command=request.command,
            args=request.args,
            url=request.url,
            env=request.env,
            headers=request.headers,
            timeout_seconds=timeout,
        )

        # Create the response with tools
        response = MCPServerMetadataResponse(
            transport=request.transport,
            command=request.command,
            args=request.args,
            url=request.url,
            env=request.env,
            headers=request.headers,
            tools=tools,
        )

        return response
    except Exception as e:
        logger.exception(f"Error in MCP server metadata endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=INTERNAL_SERVER_ERROR_DETAIL)


@app.get("/api/rag/config", response_model=RAGConfigResponse)
async def rag_config():
    """Get the config of the RAG."""
    return RAGConfigResponse(provider=SELECTED_RAG_PROVIDER)


@app.get("/api/rag/resources", response_model=RAGResourcesResponse)
async def rag_resources(request: Annotated[RAGResourceRequest, Query()]):
    """Get the resources of the RAG."""
    retriever = build_retriever()
    if retriever:
        return RAGResourcesResponse(resources=retriever.list_resources(request.query))
    return RAGResourcesResponse(resources=[])


@app.get("/api/config", response_model=ConfigResponse)
async def config():
    """Get the config of the server."""
    return ConfigResponse(
        rag=RAGConfigResponse(provider=SELECTED_RAG_PROVIDER),
        models=get_configured_llm_models(),
    )
