"""Streamlit 前端主程序（阶段 1：缺陷识别演示页）。

启动：在仓库根目录运行
    streamlit run src/frontend/app.py
会自动弹出浏览器窗口（任务栏有图标），不用后台静默跑。

页面功能：选一种缺陷类型 → 生成合成晶圆图 → AI 识别 → 显示图案+结果+解释。
"""
import streamlit as st
import numpy as np

from src.data_ingestion.wafer_loader import DEFECT_CLASSES, generate_synthetic_wafer
from src.agents.diagnosis import DiagnosisAgent
from src.frontend.components.wafer_viz import plot_wafer

st.set_page_config(page_title="芯片良率 · 缺陷识别", layout="wide")
st.title("🔬 智能芯片良率分析平台 · 缺陷识别 Demo")

st.markdown(
    "选一种缺陷类型，AI（CNN 卷积神经网络）会自动生成一张晶圆图并识别它是哪种缺陷模式，"
    "还会给出**置信度**（有多确定）和**人话解释**。"
)

agent = DiagnosisAgent()
pattern = st.selectbox("选择缺陷类型（演示用合成晶圆图）", DEFECT_CLASSES)

if st.button("生成并识别", type="primary"):
    img = generate_synthetic_wafer(pattern)
    with st.spinner("AI 识别中..."):
        res = agent.run(img)

    col1, col2 = st.columns(2)
    with col1:
        st.pyplot(plot_wafer(img))
    with col2:
        st.success(f"识别结果：**{res['pattern']}**")
        st.metric("模型置信度（model_confidence）", f"{res.model_confidence:.1%}")
        st.metric("数据完整度（data_completeness）", f"{res.data_completeness:.1%}")
        st.write(f"风险等级：{res.risk_level}；可自动执行：{res.auto_execution_eligible}")
        st.write(res["explanation"])

        st.markdown("**各类概率**")
        probs = res["probs"]
        st.bar_chart(
            {k: v for k, v in sorted(probs.items(), key=lambda x: -x[1])}
        )

st.caption("阶段 1 MVP · 数据来源：合成晶圆图（格式对齐 WM-811K 9 类缺陷）")
