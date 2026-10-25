# -*- coding: utf-8 -*-
"""界面名称与旧菜单迁移；不修改模型输入或工作流状态字段。"""
APP_NAME = "健康毕节"
FORM_VIEW = "健康信息填写"
REPORT_VIEW = "风险评估报告"
CHAT_VIEW = "健康管理咨询"
VIEWS = (FORM_VIEW, REPORT_VIEW, CHAT_VIEW)
_OLD_VIEWS = {
    "填写筛查表": FORM_VIEW,
    "填写健康信息": FORM_VIEW,
    "健康信息采集": FORM_VIEW,
    "筛查报告": REPORT_VIEW,
    "健康问答": CHAT_VIEW,
    "健康管理问答": CHAT_VIEW,
}


def view_name(value):
    value = _OLD_VIEWS.get(value, value)
    return value if value in VIEWS else FORM_VIEW


def display_text(text):
    """只统一旧名称；保留居民事实、数值、结论及报告章节。"""
    return (text.replace("筑梦健康毕节", APP_NAME)
                .replace("筛查报告", REPORT_VIEW)
                .replace("健康信息采集", FORM_VIEW)
                .replace("填写筛查表", FORM_VIEW)
                .replace("健康管理问答", CHAT_VIEW)
                .replace("健康问答", CHAT_VIEW)
                .replace("开始新的筛查", "开始新的风险评估"))
