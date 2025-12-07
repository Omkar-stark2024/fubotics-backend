import os
import jwt
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from groq import Groq
from werkzeug.security import generate_password_hash, check_password_hash

from models import Base, Message, User


load_dotenv()

app = Flask(__name__)
CORS(app)

DATABASE_URL = "sqlite:///chat.db"
engine = create_engine(DATABASE_URL, echo=False)
Base.metadata.create_all(engine)
SessionLocal = sessionmaker(bind=engine)

GROQ_API_KEY = os.getenv("GROQ_API_KEY")
client = Groq(api_key=GROQ_API_KEY)
JWT_SECRET = os.getenv("JWT_SECRET", "dev-secret-change-me")
JWT_EXPIRES_MINUTES = 60 * 24  # 1 day


def create_token(user_id, username):
    payload = {
        "user_id": user_id,
        "username": username,
        "exp": datetime.utcnow() + timedelta(minutes=JWT_EXPIRES_MINUTES),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def get_current_user():
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        return None

    token = auth_header.split(" ", 1)[1].strip()
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=["HS256"])
        return payload  # contains user_id and username
    except jwt.InvalidTokenError:
        return None

def generate_ai_reply(user_message: str) -> str:
    if not GROQ_API_KEY:
        return "Groq API is not configured yet. Please set GROQ_API_KEY in .env."

    try:
        response = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[
                {"role": "system", "content": "You are a friendly AI assistant."},
                {"role": "user", "content": user_message},
            ],
            max_tokens=200,
            temperature=0.7,
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        print("Groq API error:", e)
        return "Sorry, there was an error contacting the AI service."

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    session = SessionLocal()
    try:
        existing = session.query(User).filter_by(username=username).first()
        if existing:
            return jsonify({"error": "Username already taken"}), 400

        user = User(
            username=username,
            password_hash=generate_password_hash(password),
        )
        session.add(user)
        session.commit()

        token = create_token(user.id, user.username)
        return jsonify(
            {
                "message": "Registration successful",
                "token": token,
                "username": user.username,
            }
        )
    finally:
        session.close()


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json() or {}
    username = (data.get("username") or "").strip()
    password = (data.get("password") or "").strip()

    if not username or not password:
        return jsonify({"error": "username and password are required"}), 400

    session = SessionLocal()
    try:
        user = session.query(User).filter_by(username=username).first()
        if not user or not check_password_hash(user.password_hash, password):
            return jsonify({"error": "Invalid username or password"}), 401

        token = create_token(user.id, user.username)
        return jsonify({"message": "Login successful", "token": token, "username": user.username})
    finally:
        session.close()


@app.route("/api/messages", methods=["GET"])
def get_messages():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    session = SessionLocal()
    try:
        msgs = (
            session.query(Message)
            .filter(Message.user_id == user["user_id"])
            .order_by(Message.created_at.asc())
            .all()
        )
        return jsonify([m.to_dict() for m in msgs])
    finally:
        session.close()


@app.route("/api/messages", methods=["POST"])
def post_message():
    user = get_current_user()
    if not user:
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json()
    if not data or "text" not in data:
        return jsonify({"error": "text field required"}), 400

    user_text = data["text"].strip()
    if not user_text:
        return jsonify({"error": "text cannot be empty"}), 400

    session = SessionLocal()
    try:
        # Save user message
        user_msg = Message(
            sender="user",
            text=user_text,
            user_id=user["user_id"],  # <-- link to owner
        )
        session.add(user_msg)
        session.commit()

        # AI reply
        ai_text = generate_ai_reply(user_text)

        ai_msg = Message(
            sender="ai",
            text=ai_text,
            user_id=user["user_id"],  # <-- same owner
        )
        session.add(ai_msg)
        session.commit()

        # Return this user's history only
        msgs = (
            session.query(Message)
            .filter(Message.user_id == user["user_id"])
            .order_by(Message.created_at.asc())
            .all()
        )
        return jsonify([m.to_dict() for m in msgs])
    except Exception as e:
        session.rollback()
        print("Error:", e)
        return jsonify({"error": "Internal server error"}), 500
    finally:
        session.close()



@app.route("/", methods=["GET"])
def health():
    return "Fubotics Software & AI Assignment Backend (Groq) is running."


if __name__ == "__main__":
    app.run(debug=True)
