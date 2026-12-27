from __future__ import annotations

import re
from typing import Any, TypedDict

from anthropic import Anthropic
from sqlalchemy.orm import Session

from app.config import get_settings
from app.tools import create_ticket, lookup_order, search_knowledge


class AgentState(TypedDict, total=False):
    message: str
    intent: str
    reply: str
    order: dict[str, Any] | None
    article: dict[str, Any] | None
    ticket_id: int | None
    requires_human: bool
    status: str


def classify_intent(state: AgentState) -> AgentState:
    message = state["message"].lower()
    if re.search(r"\b(order|shipment|tracking|track|package|delivered)\b", message):
        intent = "order_lookup"
    elif re.search(r"\b(refund|return|exchange|cancel)\b", message):
        intent = "returns"
    elif re.search(r"\b(ticket|human|agent|speak|representative|escalate)\b", message):
        intent = "human_escalation"
    elif re.search(r"\b(payment|charge|card|invoice|pay)\b", message):
        intent = "payment"
    else:
        intent = "knowledge"
    return {**state, "intent": intent}


def route_intent(state: AgentState) -> str:
    return state["intent"]


def order_node(state: AgentState, db: Session) -> AgentState:
    match = re.search(r"\b(ord[- ]?\d+)\b", state["message"], re.IGNORECASE)
    if not match:
        return {
            **state,
            "reply": "Please share your order ID (for example, ORD-1001).",
            "status": "needs_order_id",
            "requires_human": False,
        }
    order_id = match.group(1).upper().replace(" ", "-")
    order = lookup_order(db, order_id)
    if not order:
        return {
            **state,
            "reply": f"I couldn't find {order_id}. Please verify the order ID.",
            "status": "not_found",
            "requires_human": False,
        }
    reply = (
        f"Order {order['id']} is {order['status']}. "
        f"Total: ${order['total']:.2f}. "
        f"Tracking: {order['tracking_number'] or 'not assigned yet'}."
    )
    return {**state, "order": order, "reply": reply, "status": "resolved", "requires_human": False}


def knowledge_node(state: AgentState) -> AgentState:
    article = search_knowledge(state["message"])
    if not article:
        return {
            **state,
            "reply": "I can help with shipping, returns, refunds, payments, or order status.",
            "status": "needs_detail",
            "requires_human": False,
        }
    return {
        **state,
        "article": article,
        "reply": f"{article['title']}: {article['text']}",
        "status": "resolved",
        "requires_human": False,
    }


def escalation_node(state: AgentState, db: Session, conversation_id: str) -> AgentState:
    ticket = create_ticket(
        db,
        conversation_id=conversation_id,
        subject="Human support escalation",
        description=state["message"],
        category="escalation",
        priority="high",
    )
    return {
        **state,
        "ticket_id": ticket.id,
        "reply": f"I've created escalation ticket #{ticket.id}. A support specialist will follow up.",
        "status": "escalated",
        "requires_human": True,
    }


def build_graph(db: Session, conversation_id: str):
    try:
        from langgraph.graph import END, START, StateGraph
    except ImportError:
        class FallbackGraph:
            def invoke(self, initial_state: AgentState) -> AgentState:
                state = classify_intent(initial_state)
                intent = route_intent(state)
                if intent == "order_lookup":
                    return order_node(state, db)
                if intent == "human_escalation":
                    return escalation_node(state, db, conversation_id)
                return knowledge_node(state)

        return FallbackGraph()

    graph = StateGraph(AgentState)
    graph.add_node("classify", classify_intent)
    graph.add_node("order", lambda state: order_node(state, db))
    graph.add_node("knowledge", knowledge_node)
    graph.add_node("human", lambda state: escalation_node(state, db, conversation_id))

    graph.add_edge(START, "classify")
    graph.add_conditional_edges(
        "classify",
        route_intent,
        {
            "order_lookup": "order",
            "human_escalation": "human",
            "returns": "knowledge",
            "payment": "knowledge",
            "knowledge": "knowledge",
        },
    )
    graph.add_edge("order", END)
    graph.add_edge("knowledge", END)
    graph.add_edge("human", END)
    return graph.compile()


def maybe_claude_reply(message: str, fallback: str) -> str:
    settings = get_settings()
    if not settings.anthropic_api_key:
        return fallback
    try:
        client = Anthropic(api_key=settings.anthropic_api_key)
        response = client.messages.create(
            model=settings.anthropic_model,
            max_tokens=300,
            system="You are a concise customer support assistant. Be helpful and do not claim to perform actions beyond the provided answer.",
            messages=[{"role": "user", "content": f"{message}\n\nTool result/context: {fallback}"}],
        )
        return response.content[0].text if response.content else fallback
    except Exception:
        return fallback
