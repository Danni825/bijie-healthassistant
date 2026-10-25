# -*- coding: utf-8 -*-
"""页面样式和本地图片。原图保持原样；SVG 视窗仅隐藏下方的图片文字。"""
import base64
from pathlib import Path

_IMAGE_DATA = base64.b64encode(Path(__file__).with_name("health-bijie-heart-brain.jpg").read_bytes()).decode("ascii")
HERO_SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="200 155 630 565">'
            '<image width="1024" height="1024" href="data:image/jpeg;base64,' + _IMAGE_DATA + '"/>'
            '</svg>')

STYLE = """<style>
/* 健康毕节：白底黑字，酒红色只用于边框、选中态与装饰。 */
:root {
  --bj-accent: #79063f;
  --bj-accent-soft: #fbf3f7;
  --bj-border: #e3e5e8;
  --bj-text: #000000;
}
.stApp, [data-testid="stAppViewContainer"], [data-testid="stSidebar"],
[data-testid="stHeader"] { background: #ffffff !important; }
html, body, button, input, textarea, select, p, label {
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif;
}
[data-testid="stAppViewContainer"] h1,
[data-testid="stAppViewContainer"] h2,
[data-testid="stAppViewContainer"] h3,
[data-testid="stAppViewContainer"] p,
[data-testid="stAppViewContainer"] label,
[data-testid="stAppViewContainer"] input,
[data-testid="stAppViewContainer"] textarea,
[data-testid="stAppViewContainer"] button,
[data-testid="stAppViewContainer"] [role="combobox"],
[data-testid="stSidebar"] p,
[data-testid="stSidebar"] label,
[data-testid="stSidebar"] button { color: var(--bj-text) !important; }
input::placeholder, textarea::placeholder { color: #000000 !important; opacity: 1 !important; }
[data-testid="stSidebar"] { border-right: 1px solid var(--bj-border); }

.bj-brand { padding: 0 0 23px; }
.bj-brand-title { color: #000000; font-size: 27px; font-weight: 700; }
.bj-brand-meta { color: #000000; font-size: 14px; line-height: 1.8; margin-top: 8px; }
.bj-side-note { background: #ffffff; color: #000000; border: 1px solid var(--bj-border);
  border-left: 3px solid var(--bj-accent); border-radius: 14px; padding: 18px; margin: 22px 0 8px; }
.bj-side-note strong { color: #000000; font-size: 16px; }
.bj-side-note p { color: #000000; font-size: 14px; line-height: 1.9; margin: 8px 0 0; }
.bj-topline, .bj-topline span { color: #000000 !important; font-size: 13px; margin-bottom: 18px; }
.bj-hero { position: relative; display: grid; grid-template-columns: minmax(0, 1fr) 250px;
  align-items: center; gap: 20px; min-height: 246px; padding: 28px 30px;
  border: 1px solid #e4d9de; border-left: 5px solid var(--bj-accent);
  border-radius: 20px; background: #ffffff; margin-bottom: 28px; overflow: hidden; }
.bj-hero-copy { min-width: 0; }
.bj-eyebrow { color: #000000; font-size: 13px; margin: 0 0 14px; }
.bj-hero h1 { color: #000000 !important; font-size: clamp(32px, 3.5vw, 44px);
  font-weight: 700; line-height: 1.35; padding: 0; margin: 0 0 15px; }
.bj-hero p { color: #000000; font-size: 17px; line-height: 1.8; margin: 0; }
.bj-hero-art { display: block; position: static; width: 100%; height: 205px; object-fit: contain; }
.bj-page-title { color: #000000; font-size: 25px; font-weight: 700; line-height: 1.6;
  border-left: 4px solid var(--bj-accent); padding-left: 14px; margin: 0 0 12px; }
.bj-service-note, .bj-footer { color: #000000 !important; line-height: 1.8; }
.bj-service-note { font-size: 14px; margin: 8px 0 20px; }
.bj-footer { font-size: 12px; text-align: center; margin: 24px 0 8px; }
[data-testid="stForm"] { background: #ffffff; border: 1px solid var(--bj-border);
  border-radius: 16px; padding: 20px; }
[data-testid="stForm"] h3 { color: #000000; font-size: 21px; }
[data-testid="stForm"] label p { color: #000000; font-size: 16px; line-height: 1.7; }
[data-testid="stTextInput"] input,
[data-testid="stSelectbox"] [role="combobox"] { min-height: 46px; background: #f8f9fa; }
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) {
  background: var(--bj-accent-soft); border-left: 3px solid var(--bj-accent); border-radius: 0 7px 7px 0;
}
.st-key-new_screening button,
[data-testid="stFormSubmitButton"] button,
.stDownloadButton button { min-height: 46px; border: 1px solid var(--bj-accent);
  border-radius: 10px; background: var(--bj-accent-soft); color: #000000 !important; }
.st-key-new_screening button:hover,
[data-testid="stFormSubmitButton"] button:hover,
.stDownloadButton button:hover { border-color: var(--bj-accent); background: #f5e7ee; }
button:focus-visible, input:focus-visible, textarea:focus-visible {
  outline: 2px solid #79063f66 !important; outline-offset: 2px;
}
[data-testid="stChatMessage"] { background: #ffffff; border: 1px solid var(--bj-border);
  border-radius: 16px; padding: 18px; }
[data-testid="stChatInput"] { background: #ffffff; border-color: #cdb4c1; border-radius: 14px; }
button[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] button {
  display: inline-flex !important; align-items: center; justify-content: center;
  width: auto !important; height: auto !important; min-height: 44px; padding: 8px 12px !important;
  border: 1px solid #dbc6d0; border-radius: 8px; background: #ffffff; color: #000000 !important;
}
button[data-testid="stExpandSidebarButton"] > *,
[data-testid="stSidebarCollapseButton"] button > * { display: none !important; }
button[data-testid="stExpandSidebarButton"]::after,
[data-testid="stSidebarCollapseButton"] button::after { color: #000000; font-size: 15px; font-weight: 600; line-height: 1.4; }
button[data-testid="stExpandSidebarButton"]::after { content: "展开功能菜单"; }
[data-testid="stSidebarCollapseButton"] button::after { content: "收起功能菜单"; }
@media(max-width:760px) {
  .bj-hero { grid-template-columns: 1fr; min-height: 0; gap: 14px; padding: 24px 22px; }
  .bj-hero-art { width: 190px; height: 175px; margin-left: auto; opacity: 1; }
  .bj-hero h1 { font-size: 32px; }
  .bj-hero p { font-size: 16px; }
  [data-testid="stForm"] { padding: 14px; }
}

.block-container { max-width: 1200px; padding: 5rem 2.1rem 2rem; }
[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] { padding-top: 1.75rem; }
[data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"],
[data-testid="stCaptionContainer"] p, [data-testid="stMarkdownContainer"] li,
[data-testid="stMarkdownContainer"] a, [data-testid="stMarkdownContainer"] h4,
[data-testid="stWidgetLabel"], [data-baseweb="select"] span,
[data-baseweb="popover"], [data-baseweb="popover"] li { color: #000000 !important; }
[data-testid="stCaptionContainer"] { opacity: 1 !important; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { padding: 9px 10px; margin: 0; border-left: 3px solid transparent; }
[data-testid="stSidebar"] [data-testid="stRadio"] label p { font-size: 16px; }
.bj-form-heading { display: flex; align-items: center; gap: 12px; margin: 2px 0 14px; }
.bj-step { display: inline-flex; align-items: center; justify-content: center; min-width: 34px; height: 34px;
  border-radius: 9px; background: #fbf3f7; border: 1px solid #eee0e7; color: #000000; font-size: 16px; }
[data-testid="stSidebarCollapseButton"] { visibility: visible !important; }
button[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] button { white-space: nowrap; }
button[data-testid="stExpandSidebarButton"]:hover, [data-testid="stSidebarCollapseButton"] button:hover { background: #fbf3f7; }
[data-testid="stBottomBlockContainer"] { max-width: 1200px; padding-left: 2.1rem; padding-right: 2.1rem; }
@media(max-width:760px) {
  .block-container { padding: 5rem 1rem 1rem; }
  [data-testid="stBottomBlockContainer"] { padding-left: 1rem; padding-right: 1rem; }
  .bj-page-title { font-size: 22px; }
  [data-testid="stForm"] h3 { font-size: 19px; }
}
@media print {
  button[data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapseButton"] { display: none !important; }
}


/* 顶部工具栏为固定定位：正文预留空间，避免第一行汉字被遮住。 */
.bj-topline, .bj-topline span { line-height: 1.7; overflow: visible; }

/* 首页标题仅作展示；隐藏 Streamlit 自动添加的标题定位链接。 */
.bj-hero [data-testid="stHeaderActionElements"],
.bj-hero a[href^="#"] { display: none !important; }

</style>"""
