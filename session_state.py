# -*- coding: utf-8 -*-
"""会话更新统一在这里处理，修改资料时不继续使用旧报告。"""
import uuid
from backend_client import empty_state
from presentation import FORM_VIEW, REPORT_VIEW, view_name


def initialize(state):
    defaults = {"user_id": str(uuid.uuid4()), "workflow_state": empty_state(), "report": "", "messages": [], "raw_form": {}, "form_revision": 0, "view": FORM_VIEW, "backend_ready": False, "backend_checked": False, "backend_error": "", "blocked": False, "last_notice": "", "last_status": ""}
    if state.get("app_edition") != "GNB12-V1":
        for key in list(state):
            if key in defaults or key == "pending_view" or key.startswith("screening_"):
                del state[key]
        state["app_edition"] = "GNB12-V1"
    for key, value in defaults.items():
        if key not in state:
            state[key] = value
    # 在创建 radio 控件前迁移旧菜单值，保留本次资料和有效报告。
    state["view"] = view_name(state["view"])
    if "pending_view" in state:
        state["pending_view"] = view_name(state["pending_view"])


def start_new(state):
    state["user_id"] = str(uuid.uuid4())
    state["workflow_state"] = empty_state()
    state["report"] = ""
    state["messages"] = []
    state["raw_form"] = {}
    state["form_revision"] += 1
    state["blocked"] = False
    state["last_notice"] = ""
    state["last_status"] = ""
    state["pending_view"] = FORM_VIEW


def start_update(state):
    state["workflow_state"] = empty_state()
    state["report"] = ""
    state["messages"] = []
    state["blocked"] = False
    state["last_notice"] = "已打开本次资料，请修改后重新提交健康信息进行风险评估。"
    state["last_status"] = "update_info"
    state["pending_view"] = FORM_VIEW


def apply_screening_result(state, result, raw):
    state["raw_form"] = dict(raw)
    state["last_status"] = result.status
    state["last_notice"] = result.message
    if result.status == "completed" and result.state.get("screening_completed") is True:
        state["workflow_state"] = dict(result.state)
        state["report"] = result.state["screening_report"]
        state["messages"] = []
        state["pending_view"] = REPORT_VIEW
    else:
        # 提交失败、模型不适用均不能保留此前成功报告。
        state["workflow_state"] = empty_state()
        state["report"] = ""


def apply_chat_result(state, result, question):
    if result.status == "update_info":
        start_update(state)
        state["last_notice"] = result.message
    else:
        state["messages"].extend([{"role": "user", "content": question}, {"role": "assistant", "content": result.message}])
        state["last_status"] = result.status
        if result.state.get("screening_completed") is True:
            state["workflow_state"] = dict(result.state)
