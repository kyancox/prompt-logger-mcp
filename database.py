from datetime import datetime, timedelta

from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, ForeignKey, text
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

DATABASE_URL = "sqlite:///prompts.db"

engine = create_engine(DATABASE_URL)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


def configure(db_url: str):
    """Reconfigure the database engine and session factory. Used by tests."""
    global engine, SessionLocal
    engine = create_engine(db_url)
    SessionLocal = sessionmaker(bind=engine)


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(Integer, primary_key=True)
    topic = Column(String, nullable=False)
    source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    prompts = relationship("Prompt", back_populates="conversation", order_by="Prompt.prompt_index")


class Prompt(Base):
    __tablename__ = "prompts"

    id = Column(Integer, primary_key=True)
    conversation_id = Column(Integer, ForeignKey("conversations.id"), nullable=False)
    content = Column(Text, nullable=False)
    prompt_index = Column(Integer, nullable=False)
    model_name = Column(String, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    conversation = relationship("Conversation", back_populates="prompts")


def init_db():
    Base.metadata.create_all(engine)
    with engine.connect() as conn:
        try:
            conn.execute(text("ALTER TABLE prompts ADD COLUMN model_name TEXT"))
            conn.commit()
        except Exception:
            pass  # column already exists


def find_matching_topic(topic: str, hours: int = 48) -> Conversation | None:
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    with SessionLocal() as session:
        return (
            session.query(Conversation)
            .filter(Conversation.topic == topic, Conversation.created_at >= cutoff)
            .order_by(Conversation.updated_at.desc())
            .first()
        )


def get_recent_topics(hours: int = 48) -> list[dict]:
    cutoff = datetime.utcnow() - timedelta(hours=hours)
    with SessionLocal() as session:
        conversations = (
            session.query(Conversation)
            .filter(Conversation.created_at >= cutoff)
            .order_by(Conversation.updated_at.desc())
            .all()
        )
        return [
            {"id": c.id, "topic": c.topic, "source": c.source, "updated_at": c.updated_at.isoformat()}
            for c in conversations
        ]


def get_recent_topics_for_source(source: str, limit: int = 10) -> list[dict]:
    with SessionLocal() as session:
        conversations = (
            session.query(Conversation)
            .filter(Conversation.source == source)
            .order_by(Conversation.updated_at.desc())
            .limit(limit)
            .all()
        )
        return [
            {"id": c.id, "topic": c.topic, "prompt_count": len(c.prompts), "updated_at": c.updated_at.isoformat()}
            for c in conversations
        ]


def get_conversation_status(topic: str, hours: int = 48) -> dict:
    existing = find_matching_topic(topic, hours=hours)
    if not existing:
        return {"exists": False, "last_prompt_index": 0, "last_prompts": []}

    conv_id = existing.id
    conv_topic = existing.topic

    with SessionLocal() as session:
        last_prompts = (
            session.query(Prompt)
            .filter(Prompt.conversation_id == conv_id)
            .order_by(Prompt.prompt_index.desc())
            .limit(5)
            .all()
        )
        return {
            "exists": True,
            "conversation_id": conv_id,
            "topic": conv_topic,
            "last_prompt_index": last_prompts[0].prompt_index if last_prompts else 0,
            "last_prompts": [
                {"index": p.prompt_index, "content": p.content[:100]}
                for p in reversed(last_prompts)
            ],
        }


def save_conversation(topic: str, source: str | None, messages: list[str], model_name: str | None = None) -> dict:
    with SessionLocal() as session:
        conversation = Conversation(topic=topic, source=source)
        session.add(conversation)
        session.flush()

        for i, message in enumerate(messages, start=1):
            prompt = Prompt(
                conversation_id=conversation.id,
                content=message,
                prompt_index=i,
                model_name=model_name,
            )
            session.add(prompt)

        session.commit()
        return {
            "conversation_id": conversation.id,
            "topic": topic,
            "last_prompt_index": len(messages),
        }


def append_to_conversation(conversation_id: int, messages: list[str], model_name: str | None = None) -> dict:
    with SessionLocal() as session:
        conversation = session.query(Conversation).get(conversation_id)
        if not conversation:
            raise ValueError(f"Conversation {conversation_id} not found")

        last_index = (
            session.query(Prompt.prompt_index)
            .filter(Prompt.conversation_id == conversation_id)
            .order_by(Prompt.prompt_index.desc())
            .first()
        )
        start_index = (last_index[0] + 1) if last_index else 1

        for i, message in enumerate(messages, start=start_index):
            prompt = Prompt(
                conversation_id=conversation_id,
                content=message,
                prompt_index=i,
                model_name=model_name,
            )
            session.add(prompt)

        conversation.updated_at = datetime.utcnow()
        session.commit()
        last_idx = start_index + len(messages) - 1
        return {
            "conversation_id": conversation_id,
            "topic": conversation.topic,
            "last_prompt_index": last_idx,
        }


def save_single_prompt(topic: str, source: str | None, message: str, model_name: str | None = None) -> dict:
    with SessionLocal() as session:
        existing = find_matching_topic(topic)
        if existing:
            return append_to_conversation(existing.id, [message], model_name=model_name)

        conversation = Conversation(topic=topic, source=source)
        session.add(conversation)
        session.flush()

        prompt = Prompt(
            conversation_id=conversation.id,
            content=message,
            prompt_index=1,
            model_name=model_name,
        )
        session.add(prompt)
        session.commit()
        return {
            "conversation_id": conversation.id,
            "topic": topic,
            "last_prompt_index": prompt.prompt_index,
        }


def get_prompts(limit: int = 10, offset: int = 0, topic: str | None = None) -> list[dict]:
    with SessionLocal() as session:
        query = (
            session.query(Prompt, Conversation.topic)
            .join(Conversation)
        )
        if topic:
            query = query.filter(Conversation.topic == topic)

        results = (
            query.order_by(Prompt.timestamp.desc())
            .offset(offset)
            .limit(limit)
            .all()
        )
        return [
            {
                "id": p.id,
                "conversation_topic": t,
                "content": p.content,
                "prompt_index": p.prompt_index,
                "timestamp": p.timestamp.isoformat(),
            }
            for p, t in results
        ]


def search_prompts(query: str, limit: int = 10) -> list[dict]:
    with SessionLocal() as session:
        results = (
            session.query(Prompt, Conversation.topic)
            .join(Conversation)
            .filter(Prompt.content.like(f"%{query}%"))
            .order_by(Prompt.timestamp.desc())
            .limit(limit)
            .all()
        )
        return [
            {
                "id": p.id,
                "conversation_topic": t,
                "content": p.content,
                "prompt_index": p.prompt_index,
                "timestamp": p.timestamp.isoformat(),
            }
            for p, t in results
        ]
