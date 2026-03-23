from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.dependencies import get_db
from app.api.schemas.chat import ChatRequest, ChatResponse
from app.services.chat import process_chat_message

router = APIRouter(prefix="/chat", tags=["chat"])


@router.get("")
async def get():
    return {
        "message": "Olá, eu sou o assistente de otimização de rotas. Em breve poderei ajudá-lo com informações sobre entregas e insumos.",
    }


@router.post("", response_model=ChatResponse)
async def post(request: ChatRequest, db: AsyncSession = Depends(get_db)):
    return await process_chat_message(
        db=db,
        user_input=request.message.strip(),
        history_raw=request.history,
    )
