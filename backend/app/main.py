from __future__ import annotations

import uuid

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.agent import build_graph, maybe_claude_reply
from app.database import Base, engine, get_db
from app.models import Conversation, Ticket
from app.schemas import (
    ChatRequest,
    ChatResponse,
    OrderResponse,
    TicketCreate,
    TicketResponse,
)
from app.tools import create_ticket, lookup_order, seed_orders


Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Agentic AI Customer Support",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup() -> None:
    from app.database import SessionLocal

    db = SessionLocal()
    try:
        seed_orders(db)
    finally:
        db.close()


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "agentic-support"}


@app.post("/api/chat", response_model=ChatResponse)
def chat(request: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
    conversation_id = request.conversation_id or str(uuid.uuid4())
    conversation = db.get(Conversation, conversation_id)
    if not conversation:
        conversation = Conversation(id=conversation_id, messages=[], state={})
        db.add(conversation)
        db.commit()
        db.refresh(conversation)

    graph = build_graph(db, conversation_id)
    state = graph.invoke({"message": request.message})
    fallback = state["reply"]
    reply = maybe_claude_reply(request.message, fallback)

    messages = list(conversation.messages or [])
    messages.append({"role": "user", "content": request.message})
    messages.append({"role": "assistant", "content": reply})
    conversation.messages = messages[-40:]
    conversation.state = dict(state)
    db.add(conversation)
    db.commit()

    return ChatResponse(
        conversation_id=conversation_id,
        reply=reply,
        intent=state["intent"],
        status=state["status"],
        requires_human=state["requires_human"],
        state=dict(state),
    )


@app.get("/api/orders/{order_id}", response_model=OrderResponse)
def get_order(order_id: str, db: Session = Depends(get_db)) -> OrderResponse:
    order = lookup_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return OrderResponse(**order)


@app.post("/api/tickets", response_model=TicketResponse)
def create_support_ticket(
    request: TicketCreate,
    db: Session = Depends(get_db),
) -> TicketResponse:
    if db.get(Conversation, request.conversation_id) is None:
        raise HTTPException(status_code=404, detail="Conversation not found")

    ticket = create_ticket(
        db,
        conversation_id=request.conversation_id,
        subject=request.subject,
        description=request.description,
        category=request.category,
        priority=request.priority,
    )
    return TicketResponse.model_validate(ticket)


@app.get("/api/tickets", response_model=list[TicketResponse])
def list_tickets(db: Session = Depends(get_db)) -> list[TicketResponse]:
    tickets = db.query(Ticket).order_by(Ticket.created_at.desc()).all()
    return [TicketResponse.model_validate(ticket) for ticket in tickets]


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: str, db: Session = Depends(get_db)) -> dict:
    conversation = db.get(Conversation, conversation_id)
    if not conversation:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {
        "conversation_id": conversation.id,
        "messages": conversation.messages,
        "state": conversation.state,
    }
