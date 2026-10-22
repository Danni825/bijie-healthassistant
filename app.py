# -*- coding: utf-8 -*-
"""筑梦健康毕节：GNB12原工作流完整功能的 Streamlit 界面。"""
import base64
from datetime import datetime, timedelta, timezone
import os

import streamlit as st

from backend_client import BackendClient, BackendError, empty_state
from screening import BY_KEY, GROUPS, MANIFEST, MESSAGES, SCHEMA, validate_form
from session_state import apply_chat_result, apply_screening_result, initialize, start_new, start_update
from ui_assets import MOUNTAINS, STYLE
from pdf_export import make_pdf


APP_NAME = "筑梦健康毕节"
st.set_page_config(page_title=APP_NAME + " · 12项心脑血管筛查", page_icon="🌿", layout="centered", initial_sidebar_state="auto")
st.markdown(STYLE, unsafe_allow_html=True)
st.markdown("""<style>
  .st-key-screening_form { background: #fff; border-radius: 20px; }
  .st-key-screening_form label p { font-size: 16px; color: #294A3B; line-height: 1.7; }
  .st-key-screening_form input { font-size: 16px; min-height: 44px; }
  .st-key-screening_form [data-testid="stSelectbox"] [role="combobox"] { min-height: 47px; }
  .st-key-screening_form h3 { color: #285A4C; font-size: 20px; }
  .st-key-screening_form [data-testid="stFormSubmitButton"] button { min-height: 48px; border-radius: 12px; }
  .bj-service-note { color: #637362; font-size: 13px; line-height: 1.8; margin: 8px 0 20px; }
  .bj-page-title { font-size: 24px; font-weight: 700; color: #285A4C; margin-bottom: 10px; }
</style>""", unsafe_allow_html=True)


def setting(name, default=""):
    value = os.environ.get(name)
    if value is None:
        try:
            value = st.secrets.get(name, default)
        except (FileNotFoundError, KeyError):
            value = default
    return str(value).strip()


initialize(st.session_state)
state = st.session_state
if "pending_view" in state:
    state["view"] = state.pop("pending_view")
app_id = setting("YUANQI_APP_ID")
app_key = setting("YUANQI_APP_KEY")
configured = bool(app_id and app_key and app_id != "PASTE_YOUR_WEB_AGENT_APP_ID_HERE" and app_key != "PASTE_YOUR_NEW_APPKEY_HERE")
client = BackendClient(app_id, app_key)

with st.sidebar:
    st.markdown('<div class="bj-brand"><div class="bj-brand-symbol">🌿</div><div class="bj-brand-title">筑梦健康毕节</div><div class="bj-brand-meta">社区居民的健康筛查与科普助手</div></div>', unsafe_allow_html=True)
    st.button("＋  开始新的筛查", key="new_screening", use_container_width=True, on_click=start_new, args=(state,))
    if state["raw_form"]:
        st.button("修改本次资料", key="update_screening", use_container_width=True, on_click=start_update, args=(state,))
    st.radio("请选择服务", ["填写筛查表", "筛查报告", "健康问答"], key="view")
    st.markdown('<div class="bj-side-note"><strong>给自己，也给家人</strong><p>如实填写本次测量与体检信息，<br>让每一次交流更贴近您的情况。</p></div>', unsafe_allow_html=True)
    st.divider()
    st.caption("本页暂存本次填写内容，提交后由健康服务处理。刷新或关闭后，本页内容可能丢失；需要留存时请下载报告。")

mountains_data = base64.b64encode(MOUNTAINS.encode()).decode("ascii")
st.markdown('<div class="bj-topline"><span>毕节社区 · 健康相伴</span></div><section class="bj-hero"><div class="bj-hero-copy"><div class="bj-eyebrow">山间相伴 · 健康同行</div><h1>筑梦健康毕节</h1><p>填写健康信息<br>了解本次研究性筛查结果。</p></div>' + f'<img class="bj-hero-art" src="data:image/svg+xml;base64,{mountains_data}" alt="" aria-hidden="true"></section>', unsafe_allow_html=True)

if configured and not state["backend_checked"]:
    with st.spinner("正在连接健康服务…"):
        try:
            client.capabilities(state["user_id"], MANIFEST["schema_sha256"], MANIFEST["model_sha256"])
        except BackendError as error:
            state["backend_error"] = str(error)
            state["backend_ready"] = False
        else:
            state["backend_error"] = ""
            state["backend_ready"] = True
        state["backend_checked"] = True

if not configured:
    st.info("健康服务尚未配置，请由管理员完成连接配置。您可以先查看表单。")
elif not state["backend_ready"]:
    st.warning(state["backend_error"] or "健康服务暂未就绪，请联系管理员。")
    if st.button("重新连接", key="reconnect"):
        state["backend_checked"] = False
        st.rerun()


def show_notice(status, message):
    if not message:
        return
    if status in {"emergency", "emergency_chat", "service_error", "validation_error"}:
        st.error(message)
    elif status == "completed":
        return  # 正文在报告页显示，避免重复。
    else:
        st.info(message)


if state["view"] == "填写筛查表":
    st.markdown('<div class="bj-page-title">' + SCHEMA["title"].removesuffix("（研究验证）") + '</div>', unsafe_allow_html=True)
    st.markdown('<div class="bj-service-note">共12项，请按本次情况填写；示例没有预填。未知病史请先核实，不要代选“否”。</div>', unsafe_allow_html=True)
    show_notice(state["last_status"], state["last_notice"])
    if state["workflow_state"]["screening_completed"]:
        st.info("本次已生成报告。若测量信息有变化，请点击「修改本次资料」后重新筛查。")
    else:
        st.caption("本问卷用于当前心脑血管疾病患病风险识别，不能用于诊断或预测未来发病。")
        values = {}
        with st.form("screening_form", clear_on_submit=False, enter_to_submit=False):
            for group_index, (group_name, keys) in enumerate(GROUPS, 1):
                st.markdown(f"### {group_index:02d} · {group_name}")
                columns = st.columns(2, gap="medium")
                for index, key in enumerate(keys):
                    field = BY_KEY[key]
                    widget_key = f"screening_{state['form_revision']}_{key}"
                    if widget_key not in state:
                        state[widget_key] = state["raw_form"].get(key, "")
                    with columns[index % len(columns)]:
                        if field["type"] == "single_choice":
                            options = field["options"]
                            labels = {item["value"]: item["label"] for item in options}
                            values[key] = st.selectbox(field["label"], options=list(labels), format_func=lambda value, labels=labels: labels[value], key=widget_key)
                        else:
                            values[key] = st.text_input(field["label"], placeholder=field.get("placeholder", ""), key=widget_key)
                if group_index != len(GROUPS):
                    st.divider()
            submitted = st.form_submit_button("提交筛查信息", type="primary", use_container_width=True, disabled=not state["backend_ready"] or state["blocked"])
        if submitted:
            checked = validate_form(values)
            state["raw_form"] = checked["raw"]
            # 开始新的提交时立即撤销旧结果。
            state["workflow_state"] = empty_state()
            state["report"] = ""
            state["last_notice"] = ""
            state["last_status"] = checked["status"]
            if checked["status"] != "ready":
                state["last_notice"] = "\n".join(f"{i + 1}. {text}" for i, text in enumerate(checked["errors"]))
                show_notice(state["last_status"], state["last_notice"])
            else:
                try:
                    with st.spinner("正在计算心脑血管疾病患病风险结果、检索依据并生成报告，请稍候…"):
                        result = client.call(state["user_id"], "screening", query="提交本次12项心脑血管疾病研究性筛查信息", form=checked["raw"])
                except BackendError as error:
                    state["blocked"] = error.end_session
                    state["last_status"] = "service_error"
                    state["last_notice"] = str(error)
                    st.error(str(error))
                else:
                    apply_screening_result(state, result, checked["raw"])
                    if result.status == "completed":
                        st.rerun()
                    show_notice(result.status, result.message)

elif state["view"] == "筛查报告":
    st.markdown('<div class="bj-page-title">本次筛查报告</div>', unsafe_allow_html=True)
    if state["workflow_state"]["screening_completed"] and state["report"]:
        st.markdown(state["report"])
        timestamp = datetime.now(timezone(timedelta(hours=8))).strftime("%Y%m%d-%H%M%S")
        st.download_button("下载本次报告", data=make_pdf("# 筑梦健康毕节\n\n" + state["report"], title="筑梦健康毕节-筛查报告"), file_name=f"筑梦健康毕节-筛查报告-{timestamp}.pdf", mime="application/pdf", use_container_width=True)
    else:
        st.info("当前尚无有效报告，请先完成筛查。")
        show_notice(state["last_status"], state["last_notice"])

else:
    st.markdown('<div class="bj-page-title">和健康助手聊一聊</div>', unsafe_allow_html=True)
    can_chat = state["backend_ready"] and state["workflow_state"]["screening_completed"] and not state["blocked"]
    if not state["workflow_state"]["screening_completed"]:
        st.info("请先填写筛查表并生成本次报告，再结合报告进行交流。")
    elif not state["messages"]:
        with st.chat_message("assistant", avatar="🌿"):
            st.markdown("本次报告已准备好。您可以询问报告含义、饮食、活动或日常健康管理；如果资料填错了，也可以直接告诉我。")
    for message in state["messages"]:
        with st.chat_message(message["role"], avatar="🌿" if message["role"] == "assistant" else None):
            st.markdown(message["content"])
    if state["last_status"] == "emergency_chat" and state["messages"]:
        st.error(state["messages"][-1]["content"])
    question = st.chat_input("输入您想了解的问题…", disabled=not can_chat, max_chars=3000)
    if question and question.strip() and can_chat:
        question = question.strip()
        with st.chat_message("user"):
            st.markdown(question)
        try:
            with st.spinner("正在查找相关依据并整理回答…"):
                result = client.call(state["user_id"], "chat", query=question, state=state["workflow_state"], history=state["messages"])
        except BackendError as error:
            state["blocked"] = error.end_session
            st.error(str(error))
        else:
            if result.status in {"chat", "emergency_chat", "update_info", "fallback"}:
                apply_chat_result(state, result, question)
                st.rerun()
            else:
                show_notice(result.status, result.message)
    if state["messages"]:
        conversation = "# 筑梦健康毕节 · 对话记录\n\n" + "\n\n".join("## " + ("我" if m["role"] == "user" else "健康助手") + "\n\n" + m["content"] for m in state["messages"])
        st.download_button("下载对话记录", data=make_pdf(conversation, title="筑梦健康毕节-对话记录"), file_name="筑梦健康毕节-对话记录.pdf", mime="application/pdf")
    if state["blocked"]:
        st.warning("本次会话已结束，请点击「开始新的筛查」。")

st.markdown('<div class="bj-footer">筑梦健康毕节 · 关心身边每一份健康</div>', unsafe_allow_html=True)
