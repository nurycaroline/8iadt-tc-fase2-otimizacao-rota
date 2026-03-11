from app.schemas.chat import ChatRequest, ChatResponse
from fastapi import APIRouter

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("")
async def get():
    return {
        "message": "Olá, eu sou o assistente de otimização de rotas. Em breve poderei ajudá-lo com informações sobre entregas e insumos.",
    }


@router.post("", response_model=ChatResponse)
async def post(request: ChatRequest):
    reply = f"Você disse: {request.message}"
    return ChatResponse(reply=reply)
