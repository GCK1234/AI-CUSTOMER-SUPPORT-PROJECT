from sqlalchemy.orm import Session

from app.models import Order, Ticket


KNOWLEDGE_BASE = [
    {
        "title": "Return policy",
        "text": "Items can be returned within 30 days in original condition. Refunds are processed within 5-7 business days.",
        "keywords": ["return", "refund", "exchange", "cancel"],
    },
    {
        "title": "Shipping",
        "text": "Standard shipping takes 3-5 business days. Expedited shipping takes 1-2 business days.",
        "keywords": ["shipping", "delivery", "tracking", "where", "arrive"],
    },
    {
        "title": "Payment",
        "text": "We accept major cards, PayPal, and digital wallets. Failed payments can be retried in the account checkout.",
        "keywords": ["payment", "card", "charge", "pay", "invoice"],
    },
]


def seed_orders(db: Session) -> None:
    if db.query(Order).count() == 0:
        db.add_all(
            [
                Order(
                    id="ORD-1001",
                    customer_name="Alex Morgan",
                    status="Shipped",
                    total=129.98,
                    items=[{"name": "Wireless Headphones", "quantity": 1}],
                    tracking_number="TRACK1001",
                ),
                Order(
                    id="ORD-1002",
                    customer_name="Jamie Lee",
                    status="Processing",
                    total=64.50,
                    items=[{"name": "Travel Backpack", "quantity": 1}],
                    tracking_number=None,
                ),
            ]
        )
        db.commit()


def lookup_order(db: Session, order_id: str) -> dict | None:
    order = db.get(Order, order_id.upper())
    if not order:
        return None
    return {
        "id": order.id,
        "customer_name": order.customer_name,
        "status": order.status,
        "total": order.total,
        "items": order.items,
        "tracking_number": order.tracking_number,
    }


def search_knowledge(query: str) -> dict | None:
    words = set(query.lower().replace("?", "").split())
    best = None
    best_score = 0
    for article in KNOWLEDGE_BASE:
        score = len(words.intersection(set(article["keywords"])))
        if score > best_score:
            best = article
            best_score = score
    return best


def create_ticket(
    db: Session,
    conversation_id: str,
    subject: str,
    description: str,
    category: str = "general",
    priority: str = "normal",
) -> Ticket:
    ticket = Ticket(
        conversation_id=conversation_id,
        subject=subject,
        description=description,
        category=category,
        priority=priority,
        status="open",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket
