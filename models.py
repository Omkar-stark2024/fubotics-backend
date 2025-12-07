from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime,ForeignKey
from sqlalchemy.orm import declarative_base


Base = declarative_base()


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(80), unique=True, nullable=False)
    password_hash = Column(String(128), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            "id": self.id,
            "username": self.username,
            "created_at": self.created_at.isoformat(),
        }

class Message(Base):
    __tablename__ = "messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sender = Column(String(10))  # 'user' or 'ai'
    text = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)

    # NEW: owner of this message
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "sender": self.sender,
            "text": self.text,
            "created_at": self.created_at.isoformat(),
            # we usually don’t expose user_id to the frontend,
            # so we leave it out here
        }
