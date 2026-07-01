import os
import sys
import time
import random
from sub_def.file_ops import load_system_data, save_system_data, load_user_full, save_user_full, push_log
from sub_def.utils import print_html, error, redirect
from sub_def.item_data import get_item_by_id

PALACE_MISSIONS = [
    {"msg": "いま，我が国の子供たちでハリポタごっこが流行っておるそうだ。", "item_id": 57, "count": 300},
    {"msg": "我が国の民には，もっとおしゃれに気を使って欲しいと思っておる。", "item_id": 68, "count": 50},
    {"msg": "我が国の民には，薬を買う金もない病人がおるのだ。", "item_id": 31, "count": 2000},
    {"msg": "我が国の民には，もっと武術の稽古に励んで欲しいと思っておる。", "item_id": 41, "count": 200},
    {"msg": "我が国の民には，もっと武術の稽古に励んで欲しいと思っておる。", "item_id": 53, "count": 200},
    {"msg": "我が国の民には，もっと武術の稽古に励んで欲しいと思っておる。", "item_id": 47, "count": 200},
]
DENY_POINT = 20000

DIGNITY_TITLES = ["平民", "士爵", "子爵", "伯爵", "侯爵", "公爵", "大公"]
DIGNITY_POINTS = [0, 1, 2, 4, 8, 16, 32]

def get_dignity_level(dignity: int) -> int:
    level = 0
    for idx, pt in enumerate(DIGNITY_POINTS):
        if dignity >= pt:
            level = idx
        else:
            break
    return level

def get_dignity_title(dignity: int) -> str:
    level = get_dignity_level(dignity)
    return DIGNITY_TITLES[level]

def get_dignity_img(dignity: int) -> str:
    level = get_dignity_level(dignity)
    return f"dig{level}"

def palace_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    宮殿画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    user_point = target_user.get("point", target_user.get("rank", 0))
    
    # 門前払い判定
    if user_point < DENY_POINT:
        context = {
            "title": "宮殿",
            "username": username,
            "shopname": target_user.get("shopname", ""),
            "name": target_user.get("name", ""),
            "can_meet": False,
            "deny_point": DENY_POINT,
            "point": user_point
        }
        print_html("palace_view.html", context, cookies_to_set)
        return

    # 国王面会
    system_data = load_system_data()
    evt = system_data.get("evt", 0)
    if not (0 <= evt < len(PALACE_MISSIONS)):
        evt = 0

    mission = PALACE_MISSIONS[evt]
    item_info = get_item_by_id(mission["item_id"])
    item_name = item_info.get("name", "謎のアイテム") if item_info else "謎のアイテム"
    item_scale = item_info.get("scale", "個") if item_info else "個"

    # プレイヤーの所持数
    user_items = target_user.get("item", [])
    user_has_count = 0
    if 0 < mission["item_id"] <= len(user_items):
        user_has_count = user_items[mission["item_id"] - 1]

    dignity_val = target_user.get("dignity", 0)
    dignity_title = get_dignity_title(dignity_val)
    dig_img = get_dignity_img(dignity_val)

    context = {
        "title": "宮殿",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "name": target_user.get("name", ""),
        "can_meet": True,
        "dignity_title": dignity_title,
        "dig_img": dig_img,
        "mission_msg": mission["msg"],
        "need_item_id": mission["item_id"],
        "need_item_name": item_name,
        "need_item_scale": item_scale,
        "need_count": mission["count"],
        "user_has_count": user_has_count,
        "csrf_token": session.get("csrf_token", "")
    }
    print_html("palace_view.html", context, cookies_to_set)

def palace_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    使命達成処理 (POST)
    """
    username = session.get("username")
    msg = ""
    if not username:
        redirect("index.py", cookies_to_set)

    # ロック取得
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR, SYSTEM_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    sys_lock = exLock(SYSTEM_LOCK_DIR)
    
    if not lock.lock() or not sys_lock.lock():
        sys_lock.unlock()
        lock.unlock()
        error("排他ロックの取得に失敗しました。")

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise ValueError("ユーザーデータが見つかりません。")

        user_point = target_user.get("point", target_user.get("rank", 0))
        if user_point < DENY_POINT:
            raise ValueError("国王陛下と面会する名声ポイントが不足しています。")

        system_data = load_system_data()
        evt = system_data.get("evt", 0)
        if not (0 <= evt < len(PALACE_MISSIONS)):
            evt = 0

        mission = PALACE_MISSIONS[evt]
        item_id = mission["item_id"]
        req_count = mission["count"]

        # アイテム所持チェック
        user_items = target_user.get("item", [])
        if len(user_items) < item_id or user_items[item_id - 1] < req_count:
            item_info = get_item_by_id(item_id)
            item_name = item_info.get("name") if item_info else "対象アイテム"
            raise ValueError(f"「{item_name}」が {req_count}個 揃っていません。")

        # 達成処理：アイテム減算、名声加算、次のイベントランダム選出
        user_items[item_id - 1] -= req_count
        target_user["item"] = user_items
        target_user["dignity"] = target_user.get("dignity", 0) + 1

        next_evt = random.randint(0, len(PALACE_MISSIONS) - 1)
        system_data["evt"] = next_evt

        # 保存
        save_user_full(username, target_user)
        save_system_data(system_data)

        # ギルドログなどの全体ログ更新ロジックがあれば追記
        push_log(1, target_user.get("id"), f"{target_user.get('shopname')}が王様の使命を果たしました。爵位が上がりました。")

        dignity_val = target_user.get("dignity", 0)
        dignity_title = get_dignity_title(dignity_val)

        msg = f"王様：あっぱれじゃ<b>{target_user.get('shopname')}</b>の<b>{target_user.get('name')}{dignity_title}</b>よ。<br>依頼の品は確かに受け取ったぞ。爵位経験値を与えよう。"

    except Exception as e:
        error(f"使命達成に失敗しました: {e}")
    finally:
        sys_lock.unlock()
        lock.unlock()

    context = {
        "title": "使命達成",
        "username": username,
        "message": msg
    }
    print_html("palace_success.html", context, cookies_to_set)
