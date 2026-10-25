# 健康毕节 · GNB12网页

配套工作流：Community_CMMAgent_Streamlit_GNB12_V1。依据最新GNB12附件制作，12项字段，Streamlit收集资料和展示，元器执行原GNB、知识路由、检索、报告复核及后续问答。

先在“网页专用”元器智能体导入并正式发布配套工作流，恢复工具2的原路由密钥，核对四个模型位置和八个知识检索节点。完整操作见外层“先看这里-逐步部署.md”。

将本目录内的文件按原目录结构上传仓库；`.streamlit/config.toml` 必须位于 `.streamlit` 文件夹中，Main file path为`app.py`。关键Python文件全部同级，两个原校验文件gnb_qc.py及gnb_eligibility.py必须一起上传。

Streamlit Cloud → Settings → Secrets：

```toml
YUANQI_APP_ID = "网页专用智能体appid"
YUANQI_APP_KEY = "同一智能体的有效appkey"
```

只有这两项网页密钥配置。原GNB已在元器代码节点内，route服务密钥在元器工具2内。

本地启动：

```powershell
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

本地运行可将secrets.toml.example复制为`.streamlit/secrets.toml`后填写；该真实文件已列入.gitignore。

网页默认所有字段为空，示例只是格式提示。升级为GNB12时会清空旧32项会话暂存，需保存的旧报告先下载。

提交时完整调用原GNB、检索、生成与复核。报告只是当前患病状态识别的研究验证结果，不能替代诊疗或作为未来发病概率。

发生错误时，在Cloud Logs搜索`BIJIE_GNB12_API_ERROR`，根据页面排查编号找到同一行；该日志不会写入原始表单、报告或API Key。连接检查成功并不表示知识库和模型已经完成线上验收。

依赖元器的本版是过渡方案。腾讯公告2026年11月9日停止元器服务及API，持续使用需要迁移后端：[停服公告](https://yuanqi.tencent.com/cl/service-discontinuation)、[迁移指引](https://yuanqi.tencent.com/cl/adp-guide)。


## 本次界面更新

界面统一为白底黑字，酒红色用于边框与选中状态；菜单为“健康信息填写 / 风险评估报告 / 健康管理咨询”。
首页使用本地图片 `health-bijie-heart-brain.jpg`。图片字样由显示视窗隐藏，原始图片文件未改动。
PDF 中的品牌、报告名称与网页一致，继续使用仓库内已有的两份中文字体。
此次保留原 12 项校验、模型标识、API 协议、报告内容和会话处理规则。
原始字段文件里的技术名称用于工作流匹配，不要为了修改页面文字而编辑字段或哈希。
