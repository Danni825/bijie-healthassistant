# -*- coding: utf-8 -*-
"""元器完整工作流API适配。凭证仅从调用方传入，不记录请求正文。"""
import json
import logging
import re
import time
import uuid
from dataclasses import dataclass

import requests


API_URL = "https://yuanqi.tencent.com/openapi/v1/agent/chat/completions"
REQUEST_MARKER = "__BIJIE_GNB12_REQUEST_V1__"
RESULT_MARKER = "__BIJIE_GNB12_RESULT_V1__"
STATUSES = {"capabilities", "validation_error", "not_applicable", "completed", "service_error", "chat", "update_info", "protocol_error"}
CLIENT_REVISION = "gnb12-sse-v1"
LOGGER = logging.getLogger(__name__)
MAX_STREAM_CHARS = 1_000_000


class BackendError(Exception):
    def __init__(self, message, end_session=False):
        super().__init__(message)
        self.end_session = end_session


@dataclass
class WorkflowResult:
    status: str
    message: str
    state: dict
    metadata: dict


def _headers(response):
    return {str(key).lower(): value for key, value in (getattr(response, "headers", None) or {}).items()}


def _safe_identifier(value, secret):
    """只允许错误码/请求编号；不输出服务端自由文本、表单或报告。"""
    if isinstance(value, bool) or not isinstance(value, (str, int)):
        return ""
    value = str(value)
    if secret and secret in value:
        return ""
    return value if re.fullmatch(r"[A-Za-z0-9_.:-]{1,160}", value) else ""


def _error_details(body, headers, secret):
    candidates = [body] if isinstance(body, dict) else []
    for _ in range(3):
        additions = []
        for candidate in candidates:
            for key in ("error", "Error", "response", "Response", "data"):
                child = candidate.get(key)
                if isinstance(child, dict) and all(child is not item for item in candidates + additions):
                    additions.append(child)
        if not additions:
            break
        candidates.extend(additions)
    code = ""
    request_id = ""
    messages = []
    for candidate in candidates:
        for key in ("code", "Code", "error_code", "errorCode"):
            value = _safe_identifier(candidate.get(key), secret)
            if value and value != "0" and not code:
                code = value
        for key in ("request_id", "requestId", "RequestId", "trace_id", "traceId", "TraceId", "id"):
            value = _safe_identifier(candidate.get(key), secret)
            if value and not request_id:
                request_id = value
        for key in ("message", "Message", "msg", "error_description"):
            value = candidate.get(key)
            if isinstance(value, str):
                messages.append(value[:3000].lower())
    for key in ("x-request-id", "x-tc-requestid", "request-id", "x-trace-id", "trace-id"):
        value = _safe_identifier(headers.get(key), secret)
        if value:
            request_id = value
            break
    # 根据已知错误词分类，只记录分类结果，绝不记录原始message。
    text = " ".join(messages) + " " + code.lower()
    category = "unspecified"
    for label, terms in (
        ("model_unavailable", ("模型已下线", "model retired", "model offline", "modelnotfound")),
        ("timeout", ("timeout", "timed out", "超时")),
        ("authorization", ("unauthorized", "invalid api key", "authentication", "鉴权", "认证失败")),
        ("quota", ("quota", "insufficient", "余额不足", "配额", "额度不足")),
        ("model_call_failed", ("nodeerr.llmfail", "大模型请求失败")),
        ("workflow_failed", ("nodeerr.", "workflow", "工作流")),
    ):
        if any(term in text for term in terms):
            category = label
            break
    return {"provider_code": code, "provider_request_id": request_id, "category": category}


def _check_choice(choice):
    if not isinstance(choice, dict):
        raise BackendError("服务未返回有效的结果，请联系管理员检查发布状态。")
    moderation = str(choice.get("moderation_level", ""))
    if moderation == "1":
        raise BackendError("服务要求结束本次会话，请开始新的筛查。", end_session=True)
    if moderation == "2" or choice.get("finish_reason") == "sensitive":
        raise BackendError("本次内容未能返回，请调整问题后重试。")
    if choice.get("finish_reason") == "tool_fail":
        raise BackendError("健康服务调用工具时遇到问题，本次没有确认预测结果。")


def _sse_events(response, deadline):
    # SSE按UTF-8解码，避免requests对未声明charset的中文文本使用其他编码。
    response.encoding = "utf-8"
    data = []
    event_chars = 0
    for raw_line in response.iter_lines(chunk_size=1024, decode_unicode=True):
        if time.monotonic() > deadline:
            raise requests.Timeout()
        try:
            line = raw_line.decode("utf-8") if isinstance(raw_line, bytes) else raw_line
        except UnicodeDecodeError:
            raise BackendError("服务返回的数据编码异常，本次没有确认生成有效报告。") from None
        if not isinstance(line, str):
            raise BackendError("服务返回的数据格式异常，本次没有确认生成有效报告。")
        line = line.rstrip("\r").lstrip("\ufeff")
        if not line:
            if data:
                yield "\n".join(data)
                data, event_chars = [], 0
        elif line.startswith("data:"):
            value = line[5:]
            if value.startswith(" "):
                value = value[1:]
            data.append(value)
            event_chars += len(value)
            if event_chars > MAX_STREAM_CHARS:
                raise BackendError("服务返回的数据过长，本次没有确认生成有效报告。")
        # 注释/心跳以及event、id、retry等字段不属于报告正文。
    if data:
        yield "\n".join(data)


def _read_stream(response, deadline, diagnostic):
    parts = []
    total_chars = 0
    finished = False
    role = "assistant"
    for data in _sse_events(response, deadline):
        if data.strip() == "[DONE]":
            finished = True
            break
        try:
            event = json.loads(data)
        except (ValueError, TypeError):
            raise BackendError("服务返回的数据格式异常，本次没有确认生成有效报告。") from None
        if not isinstance(event, dict):
            raise BackendError("服务返回的数据格式异常，本次没有确认生成有效报告。")
        # 保留请求编号供日志使用；不把正文写入日志。
        diagnostic["body"] = event
        for key in ("request_id", "requestId", "RequestId", "id"):
            if event.get(key):
                diagnostic["request_id"] = event[key]
                break
        if event.get("error") or (isinstance(event.get("Response"), dict) and event["Response"].get("Error")):
            raise BackendError("健康服务执行失败，本次没有确认生成有效报告，请稍后重试。")
        choices = event.get("choices")
        if choices is None:
            if event.get("code") not in (None, 0, "0"):
                raise BackendError("健康服务执行失败，本次没有确认生成有效报告，请稍后重试。")
            continue  # 心跳和用量统计事件可以没有choices。
        if not isinstance(choices, list):
            raise BackendError("服务返回的数据格式异常，本次没有确认生成有效报告。")
        for choice in choices:
            _check_choice(choice)
            delta = choice.get("delta", {})
            if delta is None:
                delta = {}
            if not isinstance(delta, dict):
                raise BackendError("服务返回的数据格式异常，本次没有确认生成有效报告。")
            if choice.get("index", delta.get("index", 0)) != 0:
                continue
            _check_choice(delta)
            if delta.get("role"):
                role = delta["role"]
            if role != "assistant" or delta.get("tool_call_id"):
                continue  # 工具输出不作为最终报告，即使里面有相同的协议前缀。
            if choice.get("finish_reason") == "length" or delta.get("finish_reason") == "length":
                raise BackendError("服务返回的报告被截断，本次没有确认生成完整报告。")
            if choice.get("finish_reason") == "stop" or delta.get("finish_reason") == "stop":
                finished = True
            content = delta.get("content")
            if content is None:
                continue
            if not isinstance(content, str):
                raise BackendError("服务返回的数据格式异常，本次没有确认生成有效报告。")
            parts.append(content)
            total_chars += len(content)
            if total_chars > MAX_STREAM_CHARS:
                raise BackendError("服务返回的数据过长，本次没有确认生成有效报告。")
    if not finished:
        raise BackendError("服务连接中断，本次没有确认生成完整报告，请稍后重试。")
    return parse_result("".join(parts))


def empty_state():
    return {"screening_completed": False, "patient_context": "", "screening_report": ""}


def encode_request(mode, query="", form=None, state=None, history=None):
    if mode not in {"capabilities", "screening", "chat"}:
        raise ValueError("不支持的请求类型")
    envelope = {"version": 1, "mode": mode, "query": query}
    if mode == "screening":
        if not isinstance(form, dict) or any(not isinstance(v, str) for v in form.values()):
            raise ValueError("表单必须保留原始字符串值")
        envelope["form"] = dict(form)
    elif mode == "chat":
        if not isinstance(state, dict) or state.get("screening_completed") is not True:
            raise ValueError("请先完成本次筛查")
        envelope["state"] = {k: state.get(k, default) for k, default in empty_state().items()}
        envelope["history"] = list(history or [])
    return REQUEST_MARKER + "\n" + json.dumps(envelope, ensure_ascii=False, allow_nan=False)


def parse_result(content):
    if not isinstance(content, str):
        raise BackendError("服务没有返回可识别的筛查结果，请联系管理员。")
    markers = list(re.finditer(r"(?m)^" + re.escape(RESULT_MARKER) + r"\r?\n", content))
    if not markers:
        raise BackendError("当前服务尚未返回适配版工作流结果，请联系管理员完成服务配置。")
    try:
        payload = json.loads(content[markers[-1].end():].strip())
        if type(payload.get("version")) is not int or payload.get("version") != 1 or payload.get("status") not in STATUSES:
            raise ValueError
        message = payload.get("message", "")
        if not isinstance(message, str):
            raise ValueError
        state = payload.get("state", empty_state())
        if not isinstance(state, dict):
            raise ValueError
        completed = state.get("screening_completed", False)
        if not isinstance(completed, bool):
            raise ValueError
        context = state.get("patient_context", "")
        report = state.get("screening_report", "")
        if not isinstance(context, str) or not isinstance(report, str):
            raise ValueError
        if payload["status"] == "completed" and (not completed or not context or not report):
            raise ValueError
        if completed and (not context or not report):
            raise ValueError
    except (ValueError, TypeError, KeyError, AttributeError):
        raise BackendError("服务结果不完整，本次没有确认生成有效报告，请稍后重试或联系管理员。") from None
    return WorkflowResult(payload["status"], message, {"screening_completed": completed, "patient_context": context, "screening_report": report}, payload)


class BackendClient:
    def __init__(self, app_id, app_key, url=API_URL, read_timeout=600):
        self.app_id = app_id
        self.app_key = app_key
        self.url = url
        self.read_timeout = read_timeout

    def _record_failure(self, error, response, diagnostic, mode, started, phase, failure_type=""):
        reference = uuid.uuid4().hex[:12]
        details = _error_details(diagnostic.get("body"), _headers(response), self.app_key)
        if not details["provider_request_id"]:
            details["provider_request_id"] = _safe_identifier(diagnostic.get("request_id"), self.app_key)
        record = {
            "client_revision": CLIENT_REVISION,
            "reference": reference,
            "mode": mode,
            "phase": phase,
            "http_status": getattr(response, "status_code", None),
            "elapsed_seconds": round(max(0, time.monotonic() - started), 1),
            "response_format": diagnostic.get("format", "unknown"),
            "failure_type": failure_type,
            **details,
        }
        LOGGER.warning("BIJIE_GNB12_API_ERROR %s", json.dumps(record, ensure_ascii=True))
        error.args = (str(error) + f"（排查编号：{reference}）",)
        return error

    def call(self, user_id, mode, *, query="", form=None, state=None, history=None):
        # 最近19轮通过协议信封显式传给工作流，避免把传输JSON作为模型对话历史。
        recent = list(history or [])[-38:]
        if len(recent) % 2 or any(not isinstance(m,dict) or not isinstance(m.get("content"),str) or m.get("role") != ("user" if i % 2 == 0 else "assistant") for i, m in enumerate(recent)):
            raise BackendError("对话记录不完整，请开始新的筛查。")
        encoded = encode_request(mode, query=query, form=form, state=state, history=recent)
        messages = [{"role": "user", "content": [{"type": "text", "text": encoded}]}]
        # 完整工作流可能需数分钟：开启SSE接收，避免非流式等待整份报告。
        # 每次操作只发送一次请求；失败后不自动重复预测。
        use_stream = mode != "capabilities"
        started = time.monotonic()
        response = None
        diagnostic = {}
        phase = "waiting_headers"
        try:
            response = requests.post(
                self.url,
                headers={"Content-Type": "application/json", "Authorization": "Bearer " + self.app_key, "X-Source": "openapi", "Accept": "text/event-stream" if use_stream else "application/json"},
                json={"assistant_id": self.app_id, "user_id": user_id, "stream": use_stream, "messages": messages},
                timeout=(10, min(self.read_timeout, 35) if mode == "capabilities" else self.read_timeout),
                allow_redirects=False,
                stream=use_stream,
            )
            phase = "http_response"
            if response.status_code != 200:
                try:
                    diagnostic["body"] = response.json()
                    diagnostic["format"] = "json"
                except (ValueError, TypeError):
                    diagnostic["format"] = "non_json"
            if response.status_code in (401, 403):
                raise BackendError("服务连接未获授权，请联系管理员检查应用凭证。")
            if response.status_code == 429:
                raise BackendError("当前请求较多或服务额度不足，请稍后再试。")
            if response.status_code != 200:
                raise BackendError(f"健康服务暂时不可用（HTTP {response.status_code}），请稍后再试。")
            content_type = str(_headers(response).get("content-type", "")).lower()
            if "text/event-stream" in content_type or (use_stream and "json" not in content_type):
                phase = "reading_stream"
                diagnostic["format"] = "sse"
                return _read_stream(response, started + self.read_timeout, diagnostic)
            phase = "reading_json"
            diagnostic["format"] = "json"
            try:
                body = response.json()
                diagnostic["body"] = body
                choice = body["choices"][0]
            except (ValueError, KeyError, IndexError, TypeError):
                raise BackendError("服务未返回有效的结果，请联系管理员检查发布状态。") from None
            _check_choice(choice)
            message = choice.get("message", {})
            phase = "validating_result"
            return parse_result(message.get("content") if isinstance(message, dict) else None)
        except requests.Timeout:
            error = BackendError("服务等待超时。本次结果尚未确认，请稍后重试。")
            raise self._record_failure(error, response, diagnostic, mode, started, phase, "timeout") from None
        except requests.RequestException:
            error = BackendError("健康服务连接中断，本次结果尚未确认，请稍后重试。")
            raise self._record_failure(error, response, diagnostic, mode, started, phase, "connection") from None
        except BackendError as error:
            raise self._record_failure(error, response, diagnostic, mode, started, phase) from None
        finally:
            if response is not None:
                response.close()

    def capabilities(self, user_id, schema_sha256, model_sha256):
        result = self.call(user_id, "capabilities")
        if result.status != "capabilities" or result.metadata.get("field_count") != 12 or result.metadata.get("model_sha256") != model_sha256 or result.metadata.get("schema_sha256") != schema_sha256:
            raise BackendError("网页与工作流版本尚未匹配，请联系管理员检查部署版本。")
        return result
