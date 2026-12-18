import random
import time
from fastapi import FastAPI
from fastapi.responses import FileResponse

app = FastAPI()

MAX_PLAYERS = 4
HORN_COOLDOWN_SEC = 10

waiting_queue = []   # {"name": "...", "account_id": "...", "joined_at": ..., "ready": False, "volunteer": False}
messages = []        # {"name": "...", "text": "...", "sent_at": ...}
match_history = []   # {"time": ..., "count": ...} (ID非公開・最新10件)
current_match = None # 直近のマッチング成立情報
last_matched_at = None
last_horn_at = 0.0
last_horn_by = ""

ALLOWED_MESSAGES = [
    "よろしくお願いします",
    "まだ待ちますか？",
    "もう少し待ちましょう！",
    "ok",
    "ちょっと待って！",
    "いつでもいいよ！"
]

GAME_MODES = ["ブレイクスルー", "コンクエスト", "ラッシュ"]


def build_status():
    return {
        "waiting_count": len(waiting_queue),
        "max_players": MAX_PLAYERS,
        "members": waiting_queue,
        "messages": messages,
        "match_history": match_history,
        "current_match": current_match,
        "last_matched_at": last_matched_at,
        "last_horn_at": last_horn_at,
        "last_horn_by": last_horn_by,
        "game_modes": GAME_MODES,
    }


def finalize_match(matched_members, message_text):
    global last_matched_at, current_match
    now = time.time()
    last_matched_at = now

    # リーダー決定（立候補者がいればその中から、いなければ全員からランダム）
    volunteers = [m["name"] for m in matched_members if m.get("volunteer")]
    if volunteers:
        leader_name = random.choice(volunteers)
        leader_reason = "立候補"
    else:
        leader_name = random.choice(matched_members)["name"]
        leader_reason = "ランダム"

    current_match = {
        "id": int(now * 1000),
        "matched_at": now,
        "message": message_text,
        "members": matched_members,
        "leader": leader_name,
        "leader_reason": leader_reason,
        "votes": {},          # {"プレイヤー名": "モード名"}
        "decided_mode": None, # 決定したモード
    }

    match_history.insert(0, {
        "time": now,
        "count": len(matched_members)
    })
    if len(match_history) > 10:
        match_history.pop()


@app.get("/")
def home():
    return FileResponse("index.html")


@app.get("/status")
def status():
    return build_status()


@app.get("/join/{player_name}")
def join_match(player_name: str, account_id: str = "未設定"):
    for member in waiting_queue:
        if member["name"] == player_name:
            data = build_status()
            data["status"] = "WAITING"
            data["message"] = f"{player_name} はすでに待機中です"
            return data

    waiting_queue.append({
        "name": player_name,
        "account_id": account_id or "未設定",
        "joined_at": time.time(),
        "ready": False,
        "volunteer": False
    })

    if len(waiting_queue) == MAX_PLAYERS:
        matched_members = waiting_queue.copy()
        waiting_queue.clear()
        finalize_match(matched_members, "🎉 マッチング成立！分隊メンバーが揃いました！")
        data = build_status()
        data["status"] = "MATCHED"
        data["message"] = current_match["message"]
        return data
    else:
        data = build_status()
        data["status"] = "WAITING"
        data["message"] = f"待機中... あと {MAX_PLAYERS - len(waiting_queue)} 人"
        return data


@app.get("/ready/{player_name}")
def toggle_ready(player_name: str):
    for member in waiting_queue:
        if member["name"] == player_name:
            member["ready"] = not member.get("ready", False)
            data = build_status()
            data["status"] = "OK"
            data["ready"] = member["ready"]
            return data

    data = build_status()
    data["status"] = "NOT_FOUND"
    data["message"] = f"{player_name} は待機列にいません"
    return data


@app.get("/volunteer/{player_name}")
def toggle_volunteer(player_name: str):
    for member in waiting_queue:
        if member["name"] == player_name:
            member["volunteer"] = not member.get("volunteer", False)
            data = build_status()
            data["status"] = "OK"
            data["volunteer"] = member["volunteer"]
            return data

    data = build_status()
    data["status"] = "NOT_FOUND"
    data["message"] = f"{player_name} は待機列にいません"
    return data


@app.get("/leave/{player_name}")
def leave_match(player_name: str):
    for member in waiting_queue:
        if member["name"] == player_name:
            waiting_queue.remove(member)
            data = build_status()
            data["status"] = "LEFT"
            data["message"] = f"{player_name} が待機列から抜けました"
            return data

    data = build_status()
    data["status"] = "NOT_FOUND"
    data["message"] = f"{player_name} は待機列にいません"
    return data


@app.get("/start")
def start_now():
    if len(waiting_queue) == 0:
        data = build_status()
        data["status"] = "EMPTY"
        data["message"] = "まだ待機メンバーがいません"
        return data

    matched_members = waiting_queue.copy()
    count = len(matched_members)
    waiting_queue.clear()
    finalize_match(matched_members, f"🚀 {count}人分隊で出発！マッチング成立！")
    data = build_status()
    data["status"] = "MATCHED"
    data["message"] = current_match["message"]
    return data


@app.get("/vote/{player_name}")
def vote_mode(player_name: str, mode: str):
    if current_match is None:
        data = build_status()
        data["status"] = "ERROR"
        data["message"] = "まだマッチングが成立していません"
        return data

    if mode not in GAME_MODES:
        data = build_status()
        data["status"] = "ERROR"
        data["message"] = "無効なモードです"
        return data

    current_match["votes"][player_name] = mode
    data = build_status()
    data["status"] = "OK"
    return data


@app.get("/decide_mode")
def decide_mode():
    if current_match is None:
        data = build_status()
        data["status"] = "ERROR"
        data["message"] = "まだマッチングが成立していません"
        return data

    votes = current_match["votes"]
    if not votes:
        chosen = random.choice(GAME_MODES)
        reason = "投票なし・ランダム"
    else:
        counts = {m: 0 for m in GAME_MODES}
        for v in votes.values():
            if v in counts:
                counts[v] += 1
        max_votes = max(counts.values())
        top_modes = [m for m, c in counts.items() if c == max_votes]
        chosen = random.choice(top_modes)
        reason = "多数決" if len(top_modes) == 1 else "同票のためランダム"

    current_match["decided_mode"] = {"mode": chosen, "reason": reason}
    data = build_status()
    data["status"] = "OK"
    return data


@app.get("/horn/{player_name}")
def ring_horn(player_name: str):
    global last_horn_at, last_horn_by
    now = time.time()
    elapsed = now - last_horn_at
    if elapsed < HORN_COOLDOWN_SEC:
        wait = int(HORN_COOLDOWN_SEC - elapsed) + 1
        data = build_status()
        data["status"] = "COOLDOWN"
        data["message"] = f"クラクションはあと {wait} 秒待ってください"
        return data

    last_horn_at = now
    last_horn_by = player_name
    data = build_status()
    data["status"] = "OK"
    return data


@app.get("/send/{player_name}")
def send_message(player_name: str, text: str):
    if text not in ALLOWED_MESSAGES:
        data = build_status()
        data["status"] = "ERROR"
        data["message"] = "その定型文は送信できません"
        return data

    messages.append({
        "name": player_name,
        "text": text,
        "sent_at": time.time()
    })

    if len(messages) > 5:
        messages.pop(0)

    data = build_status()
    data["status"] = "OK"
    return data
