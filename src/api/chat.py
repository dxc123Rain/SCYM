"""统一对话入口（qa 门面）：只负责识别意图、查询和路由。"""
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from src.common.response import success
from src.orchestrator.router import detect_intent, route_query


router = APIRouter(tags=["orchestration"])


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None
    payload: dict[str, Any] = Field(default_factory=dict)


def _dump(value: Any) -> Any:
    return value.model_dump() if hasattr(value, "model_dump") else value


@router.post("/qa")
def qa(req: ChatRequest):
    intent = detect_intent(req.message)
    output = route_query(intent, {**req.payload, "message": req.message})
    return success({"intent": intent, "answer": _dump(output)})


@router.post("/chat")
def chat(req: ChatRequest):
    return qa(req)
