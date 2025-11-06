


from fastapi import FastAPI, Request # type: ignore 
import requests# type: ignore 
from datetime import datetime# type: ignore 
import json, os
from sqlalchemy import create_engine, Column, String, Integer, DateTime, Text # type: ignore
from sqlalchemy.orm import sessionmaker, declarative_base # type: ignore


app = FastAPI()


BOT_TOKEN = os.getenv("BOT_TOKEN")
if not BOT_TOKEN:
    raise ValueError("❌ BOT_TOKEN environment variable not set!")
API_URL = f"https://api.telegram.org/bot{BOT_TOKEN}"

ADMIN_CHAT_ID = 6903102587


# ------------------------
# Database setup
# ------------------------

# Determine base directory of your app
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Choose writable location dynamically
if os.access("/data", os.W_OK):  # works only if /data is writable (e.g. Docker)
    DATA_DIR = "/data"
else:
    DATA_DIR = os.path.join(BASE_DIR, "data")


os.makedirs(DATA_DIR, exist_ok=True)

DB_PATH = os.path.join(DATA_DIR, "database.db")




engine = create_engine(f"sqlite:///{DB_PATH}", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()

class UserChat(Base):
    __tablename__ = "user_chats"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, unique=True, index=True)
    chat_id = Column(Integer, nullable=False)


class ChatMessage(Base):
    __tablename__ = "chat_history"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True)
    role = Column(String)
    content = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)


Base.metadata.create_all(bind=engine)

# ------------------------
# Helpers
# ------------------------
def save_chat_id(username, chat_id):
    session = SessionLocal()
    user = session.query(UserChat).filter_by(username=username).first()
    if not user:
        user = UserChat(username=username, chat_id=chat_id)
        session.add(user)
    else:
        user.chat_id = chat_id
    session.commit()
    session.close()


def save_message(username, role, content):
    session = SessionLocal()
    msg = ChatMessage(username=username, role=role, content=content)
    session.add(msg)
    session.commit()
    session.close()


def get_messages(username):
    session = SessionLocal()
    msgs = (
        session.query(ChatMessage)
        .filter_by(username=username)
        .order_by(ChatMessage.timestamp.asc())
        .all()
    )
    session.close()
    return [
        {"role": m.role, "content": m.content, "timestamp": m.timestamp.isoformat()}
        for m in msgs
    ]



# # store mapping: username -> chat_id
# user_chat_ids = {}
# # store chat history per user
# chat_history = {}

# app_clients = {}  # username -> Streamlit client connection or queue



# ----------------------
# Telegram webhook
# ----------------------
@app.post("/webhook")
async def telegram_webhook(request: Request):
    data = await request.json()
    message = data.get("message", {})
    #print("Webhook update:", data)

    if not message:
        return {"ok": True}

    text = message.get("text", "")
    chat = message.get("chat", {})
    user = message.get("from", {})
    chat_id = chat.get("id")
    username = user.get("username", str(chat_id))

    # ✅ Save chat_id only if it's not admin
    if chat_id != ADMIN_CHAT_ID:
        save_chat_id(username, chat_id)
    # Admin replies like: "username: message"
    if chat_id == ADMIN_CHAT_ID and ":" in text:
        try:
            target_user, reply_text = text.split(":", 1)
            target_user, reply_text = target_user.strip(), reply_text.strip()
            save_message(target_user, "admin", reply_text)
            requests.post(
                f"{API_URL}/sendMessage",
                json={"chat_id": ADMIN_CHAT_ID, "text": f"✅ Mensaje Enviado '{target_user}'."},
            )
        except Exception:
            requests.post(
                f"{API_URL}/sendMessage",
                json={"chat_id": ADMIN_CHAT_ID, "text": "⚠️ Formato Invalido. Uso: username: tu mensaje"},
            )
        return {"ok": True}

    return {"ok": True}

    # # --- ADMIN reply case --- 
    # if chat_id == ADMIN_CHAT_ID and ":" in text:
    #     # Split into username and message
    #     try:
    #         target_user, reply_text = text.split(":", 1)
    #         target_user = target_user.strip()
    #         reply_text = reply_text.strip()

    #         if target_user and reply_text:
    #             # ✅ Save message to chat history
    #             chat_history.setdefault(target_user, []).append({
    #                 "role": "admin",
    #                 "content": reply_text,
    #                 "timestamp": datetime.utcnow().isoformat()
    #             })
    #             save_json(HISTORY_FILE, chat_history)

    #             # Confirm to admin
    #             requests.post(f"{API_URL}/sendMessage", json={
    #                 "chat_id": ADMIN_CHAT_ID,
    #                 "text": f"✅ Reply stored for user '{target_user}'."
    #             })
    #         else:
    #             raise ValueError("Empty username or message.")
    #     except ValueError:
    #         requests.post(f"{API_URL}/sendMessage", json={
    #             "chat_id": ADMIN_CHAT_ID,
    #             "text": "⚠️ Invalid format. Use: username: your message"
    #         })
    #     return {"ok": True}

    # return {"ok": True}

    

# ----------------------
# Send message endpoint
# ----------------------
@app.post("/send-message")
async def send_message(request: Request):
    """
    Called by Streamlit frontend.
    Sends message from client to admin (Telegram).
    """
    data = await request.json()
    username = data.get("username")
    text = data.get("text")

    #print(data)
    if not username or not text:
        return {"error": "Missing username or text"}

    # save client message
    # chat_history.setdefault(username, []).append({
    #     "role": "user",
    #     "content": text,
    #     "timestamp": datetime.utcnow().isoformat()
    # })

    # save_json(HISTORY_FILE, chat_history)

    save_message(username, "user", text)

    # Send to admin via Telegram
    # We need the admin chat_id; let's assume you only have one admin
    # You can create a variable ADMIN_CHAT_ID after sending a test message to the bot

    # First message (notification)
    notif_msg = (
        #f"📩 Nuevo Mensaje de @{username}:\n"
        f"{text}\n\n"
        #f"🔁 Responde copiando el mensaje de abajo y enviandolo reemplazando <Mensaje> por tu mensaje"
    )
    
    

    # Second message (reply template)
    #reply_template = f"/reply {username} <Mensaje>"
    reply_template = f"{username}: <mensaje>"


    message_to_admin = f"New message from {username}:\n{text}"

    try:
        requests.post(f"{API_URL}/sendMessage", json={
            "chat_id": ADMIN_CHAT_ID,
            "text": notif_msg
        })

        # Send second message
        requests.post(f"{API_URL}/sendMessage", json={
            "chat_id": ADMIN_CHAT_ID,
            "text": reply_template
        })
        # requests.post(f"{API_URL}/sendMessage", json={
        #     "chat_id": ADMIN_CHAT_ID,
        #     "text": message_to_admin
        # })
    except Exception as e:
        print("Error sending message to admin:", e)

    return {"ok": True}


@app.get("/get-messages")
async def get_messages_endpoint(username: str):
    return get_messages(username)


# @app.get("/get-messages")
# async def get_messages(username: str):
#     """Client polls this periodically to read full chat or new replies."""
#     return chat_history.get(username, [])
