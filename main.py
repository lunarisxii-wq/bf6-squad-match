import time
from fastapi import FastAPI
from fastapi.responses import FileResponse

app = FastAPI()

MAX_PLAYERS = 4
waiting_queue = []   # {"name": "...", "account_id": "...", "joined_at": ..., "ready": False}
messages = []        # {"name": "...", "text": "...", "sent_at": ...}
last_matched_at = None  # 最後にマッチングが成立した時刻

ALLOWED_MESSAGES = [
    "よろしくお願いします",
    "まだ待ちますか？",
    "もう少し待ちましょう！",
    "ok",
    "ちょっと待って！",
    "いつでもいいよ！"
]

@app.get("/")
def home():
    return FileResponse("index.html")

@app.get("/status")
def status():
    return {
        "waiting_count": len(waiting_queue),
        "max_players": MAX_PLAYERS,
        "members": waiting_queue,
        "messages": messages,
        "last_matched_at": last_matched_at
    }

@app.get("/join/{player_name}")
def join_match(player_name: str, account_id: str = "未設定"):
    global last_matched_at
    for member in waiting_queue:
        if member["name"] == player_name:
            return {
                "status": "WAITING",
                "message": f"{player_name} はすでに待機中です",
                "waiting_count": len(waiting_queue),
                "members": waiting_queue,
                "messages": messages,
                "last_matched_at": last_matched_at
            }

    waiting_queue.append({
        "name": player_name,
        "account_id": account_id,
        "joined_at": time.time(),
        "ready": False
    })

    if len(waiting_queue) == MAX_PLAYERS:
        matched_members = waiting_queue.copy()
        waiting_queue.clear()
        last_matched_at = time.time()
        return {
            "status": "MATCHED",
            "message": "🎉 マッチング成立！分隊メンバーが揃いました！",
            "members": matched_members,
            "messages": messages,
            "last_matched_at": last_matched_at
        }
    else:
        return {
            "status": "WAITING",
            "message": f"待機中... あと {MAX_PLAYERS - len(waiting_queue)} 人",
            "waiting_count": len(waiting_queue),
            "members": waiting_queue,
            "messages": messages,
            "last_matched_at": last_matched_at
        }

@app.get("/ready/{player_name}")
def toggle_ready(player_name: str):
    for member in waiting_queue:
        if member["name"] == player_name:
            member["ready"] = not member.get("ready", False)
            return {
                "status": "OK",
                "ready": member["ready"],
                "members": waiting_queue,
                "messages": messages,
                "last_matched_at": last_matched_at
            }

    return {
        "status": "NOT_FOUND",
        "message": f"{player_name} は待機列にいません",
        "members": waiting_queue,
        "messages": messages,
        "last_matched_at": last_matched_at
    }

@app.get("/leave/{player_name}")
def leave_match(player_name: str):
    for member in waiting_queue:
        if member["name"] == player_name:
            waiting_queue.remove(member)
            return {
                "status": "LEFT",
                "message": f"{player_name} が待機列から抜けました",
                "waiting_count": len(waiting_queue),
                "members": waiting_queue,
                "messages": messages,
                "last_matched_at": last_matched_at
            }

    return {
        "status": "NOT_FOUND",
        "message": f"{player_name} は待機列にいません",
        "waiting_count": len(waiting_queue),
        "members": waiting_queue,
        "messages": messages,
        "last_matched_at": last_matched_at
    }

@app.get("/start")
def start_now():
    global last_matched_at
    if len(waiting_queue) == 0:
        return {
            "status": "EMPTY",
            "message": "まだ待機メンバーがいません",
            "waiting_count": 0,
            "members": [],
            "messages": messages,
            "last_matched_at": last_matched_at
        }

    matched_members = waiting_queue.copy()
    count = len(matched_members)
    waiting_queue.clear()
    last_matched_at = time.time()
    return {
        "status": "MATCHED",
        "message": f"🚀 {count}人分隊で出発！マッチング成立！",
        "members": matched_members,
        "messages": messages,
        "last_matched_at": last_matched_at
    }

@app.get("/send/{player_name}")
def send_message(player_name: str, text: str):
    if text not in ALLOWED_MESSAGES:
        return {
            "status": "ERROR",
            "message": "その定型文は送信できません",
            "messages": messages
        }

    messages.append({
        "name": player_name,
        "text": text,
        "sent_at": time.time()
    })

    if len(messages) > 5:
        messages.pop(0)

    return {
        "status": "OK",
        "messages": messages
    }