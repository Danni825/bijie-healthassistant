"""通过腾讯云 ADP v2 SSE 调用已发布的 GNB12 工作流。"""
import json
import logging
import re
import time
import uuid
from dataclasses import dataclass

import requests


API_URL = "https://wss.lke.cloud.tencent.com/adp/v2/chat"
REQUEST_MARKER = "__BIJIE_GNB12_REQUEST_V1__"
RESULT_MARKER = "__BIJIE_GNB12_RESULT_V1__"
MAX_EVENT_CHARS = 8_000_000
LOGGER = logging.getLogger(__name__)
ADP_ERRORS = {
    460001: "ADP 密钥校验失败，请检查已发布应用的 AppKey。",
    460010: "ADP 会话已不可用，请开始新的风险评估。",
    460021: "ADP 知识库尚未发布，请联系管理员。",
    460031: "ADP 当前请求较多，请稍后再试。",
    460034: "本次提交的内容超过 ADP 长度限制。请缩短问题或联系管理员检查报告上下文长度。",
    460048: "ADP 应用尚未发布，请联系管理员。",
    460501: "本次输入未通过 ADP 内容检查，请调整后重试。",
    460502: "本次输出未通过 ADP 内容检查，请联系管理员。",
    4505004: "ADP 密钥无效，请检查已发布应用的 AppKey。",
}

RESULTS_BY_MODE = {
    "capabilities": {"capabilities", "protocol_error"},
    "screening": {"validation_error", "not_applicable", "completed", "service_error", "protocol_error"},
    "chat": {"chat", "update_info", "service_error", "protocol_error"},
}


class BackendError(Exception):
    def __init__(self, message, *, end_session=False, code=None):
        super().__init__(message)
        self.end_session = end_session
        self.code = code


@dataclass
class WorkflowResult:
    status: str
    message: str
    state: dict
    metadata: dict


def empty_state():
    return {"screening_completed": False, "patient_context": "", "screening_report": ""}


def encode_request(mode, query="", form=None, state=None, history=None):
    if mode not in RESULTS_BY_MODE:
        raise ValueError("不支持的请求类型")
    envelope = {"version": 1, "mode": mode, "query": query}
    if mode == "screening":
        if not isinstance(form, dict) or any(not isinstance(value, str) for value in form.values()):
            raise ValueError("表单必须保留原始字符串值")
        envelope["form"] = form
    elif mode == "chat":
        if not isinstance(state, dict) or state.get("screening_completed") is not True:
            raise ValueError("请先完成本次筛查")
        envelope["state"] = {key: state.get(key, default) for key, default in empty_state().items()}
        # 原 GNB12 工作流从该字段恢复最近 19 轮对话。
        recent = list(history or [])[-38:]
        if len(recent) % 2 or any(
            not isinstance(item, dict) or not isinstance(item.get("content"), str)
            or item.get("role") != ("user" if index % 2 == 0 else "assistant")
            for index, item in enumerate(recent)
        ):
            raise BackendError("对话记录不完整，请开始新的风险评估。")
        envelope["history"] = recent
    return REQUEST_MARKER + "\n" + json.dumps(envelope, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def parse_result(content, mode):
    if not re.match(r"^" + re.escape(RESULT_MARKER) + r"\r?\n", content):
        raise BackendError("ADP 未返回适配版工作流结果，请检查单工作流设置与发布版本。")
    try:
        payload = json.loads(content.split("\n", 1)[1])
        status = payload["status"]
        message = payload["message"]
        if type(payload["version"]) is not int or payload["version"] != 1 or status not in RESULTS_BY_MODE[mode]:
            raise ValueError
        if not isinstance(message, str) or not message.strip():
            raise ValueError
        state = payload.get("state", empty_state())
        completed = state["screening_completed"]
        context = state["patient_context"]
        report = state["screening_report"]
        if type(completed) is not bool or not isinstance(context, str) or not isinstance(report, str):
            raise ValueError
        if completed and (not context.strip() or not report.strip()):
            raise ValueError
        if status == "completed" and (not completed or message != report):
            raise ValueError
    except (KeyError, TypeError, ValueError):
        raise BackendError("ADP 返回的工作流结果不完整或与本次操作不匹配。") from None
    return WorkflowResult(status, message, {
        "screening_completed": completed, "patient_context": context, "screening_report": report,
    }, payload)


def sse_events(response, deadline):
    """按 SSE 事件边界拼接 data 行。"""
    response.encoding = "utf-8"
    name = ""
    data = []
    size = 0
    for line in response.iter_lines(chunk_size=1024, decode_unicode=True):
        if time.monotonic() > deadline:
            raise requests.Timeout
        line = line.lstrip("\ufeff")
        if not line:
            if data:
                yield name, "\n".join(data)
            name, data, size = "", [], 0
            continue
        field, _, value = line.partition(":")
        if value.startswith(" "):
            value = value[1:]
        if field == "event":
            name = value
        elif field == "data":
            size += len(value) + 1
            if size > MAX_EVENT_CHARS:
                raise BackendError("ADP 响应过长，本次结果尚未确认。")
            data.append(value)


def read_result(response, deadline, mode, conversation_id):
    completed = None
    for name, data in sse_events(response, deadline):
        if data == "[DONE]":
            break
        # 处理错误和完成事件。工作流中间结果、工具输出和模型思考不进入网页。
        if name and name not in {"error", "response.completed"}:
            continue
        event = json.loads(data)
        if not isinstance(event, dict):
            raise ValueError
        kind = event.get("Type", name)
        if kind == "error" or name == "error":
            error = event.get("Error")
            code = error.get("Code") if isinstance(error, dict) else None
            if type(code) is not int:
                code = None
            detail = ADP_ERRORS.get(code, "ADP 执行失败，请在控制台检查本次调用记录。")
            raise BackendError(detail, end_session=code == 460010, code=code)
        if kind == "response.completed":
            completed = event.get("Response")

    if not isinstance(completed, dict):
        raise BackendError("ADP 连接结束时未收到完整的工作流响应。")
    if completed.get("Role") != "assistant" or completed.get("Status") != "success":
        raise BackendError("ADP 未确认本轮执行成功，请在控制台检查调试记录。")
    if completed.get("ConversationId") != conversation_id:
        raise BackendError("ADP 返回的会话标识与本次请求不一致。")
    replies = []
    for message in completed.get("Messages") or []:
        if message.get("Type") == "reply" and message.get("Status") == "success":
            reply = "".join(
                block["Text"] for block in message.get("Contents") or []
                if block.get("Type") in {"text", "json_text"} and isinstance(block.get("Text"), str)
            ).lstrip("\ufeff\r\n ")
            if reply.startswith(RESULT_MARKER):
                replies.append(reply)
    if len(replies) != 1:
        raise BackendError("ADP 应返回一条工作流协议结果，请检查回复节点与发布版本。")
    return parse_result(replies[0], mode)


class BackendClient:
    def __init__(self, app_key, read_timeout=600):
        self.app_key = app_key
        self.read_timeout = read_timeout

    def call(self, user_id, mode, *, query="", form=None, state=None, history=None):
        request_id = str(uuid.uuid4())
        request = {
            "RequestId": request_id,
            "ConversationId": user_id,
            "VisitorId": user_id,
            "UserId": user_id,
            "AppKey": self.app_key,
            "Contents": [{"Type": "text", "Text": encode_request(mode, query, form, state, history)}],
            "Stream": "enable",
        }
        timeout = min(self.read_timeout, 35) if mode == "capabilities" else self.read_timeout
        deadline = time.monotonic() + timeout
        http_status = None
        error = None
        try:
            # 每次操作发送一次请求，避免重复执行筛查。
            with requests.post(
                API_URL, json=request, headers={"Accept": "text/event-stream"},
                timeout=(10, timeout), stream=True, allow_redirects=False,
            ) as response:
                http_status = response.status_code
                if http_status in (401, 403):
                    raise BackendError("ADP 调用未获授权，请检查已发布应用的 AppKey。")
                if http_status == 429:
                    raise BackendError("ADP 当前请求较多或服务额度不足，请稍后再试。")
                if http_status != 200:
                    raise BackendError(f"ADP 请求失败（HTTP {http_status}）。")
                if "text/event-stream" not in response.headers.get("Content-Type", "").lower():
                    raise BackendError("ADP 未返回 SSE，请检查应用发布与调用设置。")
                return read_result(response, deadline, mode, user_id)
        except BackendError as failure:
            error = failure
        except requests.Timeout:
            error = BackendError("等待 ADP 响应超时，本次结果尚未确认。")
        except requests.RequestException:
            error = BackendError("ADP 连接中断，本次结果尚未确认。")
        except (ValueError, TypeError, KeyError, AttributeError):
            error = BackendError("ADP 响应格式异常，本次结果尚未确认。")
        # 不记录服务端自由文本、表单、报告或密钥。
        LOGGER.warning("ADP request_id=%s mode=%s http_status=%s code=%s",
                       request_id, mode, http_status, error.code if type(error.code) is int else "-")
        raise BackendError(f"{error}（请求编号 {request_id}）", end_session=error.end_session) from None

    def capabilities(self, schema_sha256, model_sha256):
        result = self.call(str(uuid.uuid4()), "capabilities")
        if (result.status != "capabilities" or result.metadata.get("field_count") != 12
                or result.metadata.get("schema_sha256") != schema_sha256
                or result.metadata.get("model_sha256") != model_sha256):
            raise BackendError("网页与工作流版本未匹配，请确认 ADP 已发布 GNB12 工作流。")
        return result
