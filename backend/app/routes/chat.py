from app.schemas.chat import ChatRequest, ChatResponse
from app.llm import LLMService
from fastapi import APIRouter

router = APIRouter(prefix="/chat", tags=["chat"])
llm_service = LLMService()


@router.get("")
async def get():
    return {
        "message": "Olá, eu sou o assistente de otimização de rotas. Em breve poderei ajudá-lo com informações sobre entregas e insumos.",
    }


@router.post("", response_model=ChatResponse)
async def post(request: ChatRequest):
    user_input = request.message
    response = llm_service.generate_llm_response(user_input)
    return ChatResponse(reply=response)
