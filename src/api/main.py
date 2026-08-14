"""FastAPI 应用入口（API 主程序）。

启动：在仓库根目录运行  uvicorn src.api.main:app --reload
访问：http://127.0.0.1:8000/docs  （自带接口文档页面）
"""
from fastapi import FastAPI

from src.api.defect import router as defect_router
from src.api.agents import router as agents_router
from src.api.chat import router as chat_router
from src.config import log

app = FastAPI(
    title="SCYM 智能芯片良率分析平台 API",
    description="多 Agent 芯片良率分析与异常诊断平台接口",
    version="0.2.0",
)

# 注册各 Agent 的路由（router，一组接口的合集）
app.include_router(defect_router)
app.include_router(agents_router, prefix="/api/v1")
app.include_router(chat_router, prefix="/api/v1")


@app.get("/health")
def health():
    """健康检查（Health Check）：确认服务活着。"""
    return {"code": 0, "msg": "ok", "data": {"status": "up", "version": "0.2.0"}, "decision_metrics": None}


@app.on_event("startup")
def _startup():
    log.info("SCYM API 启动")
