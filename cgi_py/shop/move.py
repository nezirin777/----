import os
import sys
import time
import math
import sub_def.file_ops as file_ops
from sub_def.file_ops import load_user_full, save_user_full, load_data_atomically, save_data_atomically
from sub_def.utils import print_html, error, redirect, parse_time_or_number
from sub_def.crypto import verify_password

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# シミュレート用都市データ
TOWN_DATA = {
    "normal": {
        "code": "normal",
        "name": "始まりの街",
        "comment": "のどかな基本の街です。",
        "position": "100,100",
        "allowmoney": 0,
        "denymoney": 999999999,
        "allowguild": "",
        "denyguild": "",
        "allowtopcount": 0,
        "denytopcount": 9999,
        "allowfoundation": 0,
        "denyfoundation": 9999999999,
        "onlyguild": "",
        "noguild": "",
        "allowjob": "",
        "denyjob": "",
        "onlyjob": "",
        "nojob": ""
    },
    "subtown": {
        "code": "subtown",
        "name": "商業都市アキンド",
        "comment": "商業が盛んな都市。引越しには一定の資金が必要です。",
        "position": "250,150",
        "allowmoney": 50000,
        "denymoney": 999999999,
        "allowguild": "",
        "denyguild": "",
        "allowtopcount": 0,
        "denytopcount": 9999,
        "allowfoundation": 0,
        "denyfoundation": 9999999999,
        "onlyguild": "",
        "noguild": "",
        "allowjob": "",
        "denyjob": "",
        "onlyjob": "",
        "nojob": ""
    },
    "porttown": {
        "code": "porttown",
        "name": "港町みなと",
        "comment": "海に面した港町。ギルド所属プレイヤーのみが移転できます。",
        "position": "50,300",
        "allowmoney": 0,
        "denymoney": 999999999,
        "allowguild": "",
        "denyguild": "",
        "allowtopcount": 0,
        "denytopcount": 9999,
        "allowfoundation": 0,
        "denyfoundation": 9999999999,
        "onlyguild": "1",
        "noguild": "",
        "allowjob": "",
        "denyjob": "",
        "onlyjob": "",
        "nojob": ""
    }
}

def get_town_distance(pos1_str: str, pos2_str: str) -> int:
    """
    街どうしの距離を計算する (Position: 'X,Y')
    """
    try:
        x1, y1 = map(int, pos1_str.split(","))
        x2, y2 = map(int, pos2_str.split(","))
        return int(math.sqrt((x1 - x2) ** 2 + (y1 - y2) ** 2)) * 5
    except Exception:
        return 100

def get_move_town_time(target_user: dict, dist: int) -> int:
    """
    移動に要する時間（秒数）を計算
    basetime = 距離 * 60 (秒)
    アイテム等の所持状況による追加時間
    """
    basetime = dist * 60
    # アイテム価格総額 / 100 を加算
    from sub_def.item_data import get_item_by_id
    item_penalty = 0
    user_items = target_user.get("item", [])
    for idx, qty in enumerate(user_items):
        if qty > 0:
            item_info = get_item_by_id(idx + 1)
            if item_info:
                price = item_info.get("price", 0)
                item_penalty += price * qty
    
    return basetime + (item_penalty // 100)

def check_move_conditions(target_user: dict, current_town: dict, target_town: dict, now: int) -> list[str]:
    """
    移転条件のバリデーション。満たさない条件のメッセージリストを返す。
    """
    warnings = []
    
    # 1. 移転間隔チェック (10日 = 864000秒)
    last_move = target_user.get("_so_move_in", 0)
    if now - last_move < 864000:
        days_left = math.ceil((864000 - (now - last_move)) / 86400)
        warnings.append(f"以前の移転から間隔が不足しています（あと約 {days_left} 日必要です）")
        
    # 2. 資金チェック (allowmoney, denymoney)
    total_money = target_user.get("money", 0) + target_user.get("moneystock", 0)
    allow_money = target_town.get("allowmoney")
    if allow_money and total_money < allow_money:
        warnings.append(f"資金が不足しています（必要: {allow_money}円以上、現在: {total_money}円）")
        
    deny_money = target_town.get("denymoney")
    if deny_money and total_money > deny_money:
        warnings.append(f"資金が上限を超えています（必要: {deny_money}円以下、現在: {total_money}円）")
        
    # 3. ギルドチェック (onlyguild, noguild)
    user_guild = target_user.get("guild", 0)
    has_guild = user_guild > 0
    if target_town.get("onlyguild") and not has_guild:
        warnings.append("この街への移転にはギルドへの所属が必要です")
    if target_town.get("noguild") and has_guild:
        warnings.append("この街への移転にはギルドに所属していない必要があります")
        
    # 4. 開業期間チェック (allowfoundation, denyfoundation)
    foundation_time = target_user.get("foundation", now)
    foundation_age = now - foundation_time
    allow_found = target_town.get("allowfoundation")
    if allow_found and foundation_age < allow_found:
        warnings.append(f"店舗の開業期間が不足しています（必要: {allow_found // 3600}時間以上）")
        
    deny_found = target_town.get("denyfoundation")
    if deny_found and foundation_age > deny_found:
        warnings.append(f"店舗の開業期間が上限を超えています（必要: {deny_found // 3600}時間以下）")
        
    # 5. 職業チェック (onlyjob, nojob, allowjob, denyjob)
    user_job = target_user.get("job", "")
    has_job = user_job != ""
    if target_town.get("onlyjob") and not has_job:
        warnings.append("この街への移転には特定の職業についている必要があります")
    if target_town.get("nojob") and has_job:
        warnings.append("この街への移転には特定の職業についていない必要があります")
        
    allow_job = target_town.get("allowjob", "")
    if allow_job and user_job not in allow_job.split(","):
        warnings.append(f"この街へは指定された職業のみ移転可能です（必要: {allow_job}）")
        
    deny_job = target_town.get("denyjob", "")
    if deny_job and user_job in deny_job.split(","):
        warnings.append(f"この街へは指定された職業では移転できません（禁止: {deny_job}）")

    return warnings

def move_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    移転先候補都市の一覧表示 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    # 現在の街コード (なければ 'normal')
    curr_code = target_user.get("town_code", "normal")
    curr_town = TOWN_DATA.get(curr_code, TOWN_DATA["normal"])

    town_list = []
    for code, t in TOWN_DATA.items():
        if code != curr_code:
            # 距離の計算
            dist = get_town_distance(curr_town["position"], t["position"])
            town_list.append({
                "code": code,
                "name": t["name"],
                "comment": t["comment"],
                "dist": dist
            })

    context = {
        "title": "他の街へ引越し",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "curr_town_name": curr_town["name"],
        "towns": town_list,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("move_list.html", context, cookies_to_set)

def move_form_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    移転条件確認・移転入力フォーム (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    dest_code = FORM.get("towncode")
    if not dest_code or dest_code not in TOWN_DATA:
        error("無効な街が指定されました。")

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    curr_code = target_user.get("town_code", "normal")
    curr_town = TOWN_DATA.get(curr_code, TOWN_DATA["normal"])
    dest_town = TOWN_DATA[dest_code]

    now = int(time.time())
    dist = get_town_distance(curr_town["position"], dest_town["position"])
    movetime = get_move_town_time(target_user, dist)

    # 条件チェック
    warnings = check_move_conditions(target_user, curr_town, dest_town, now)
    can_move = len(warnings) == 0

    context = {
        "title": f"{dest_town['name']} への移転手続",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "dest_code": dest_code,
        "dest_name": dest_town["name"],
        "comment": dest_town["comment"],
        "dist": dist,
        "movetime_str": f"{movetime // 3600}時間 {(movetime % 3600) // 60}分" if movetime >= 60 else f"{movetime}秒",
        "warnings": warnings,
        "can_move": can_move,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("move_form.html", context, cookies_to_set)

def move_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    アトミックな移転実行処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    dest_code = FORM.get("towncode")
    password = FORM.get("pass", "").strip()

    if not dest_code or dest_code not in TOWN_DATA:
        error("移転先の街が指定されていません。")

    if not password:
        error("パスワードを入力してください。")

    # ロック取得してデータ更新
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    if not lock.lock():
        error("排他ロックの取得に失敗しました。")

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise ValueError("ユーザーデータが見つかりません。")

        # パスワード検証
        if not verify_password(password, target_user.get("pass", "")):
            raise ValueError("パスワードが正しくありません。")

        curr_code = target_user.get("town_code", "normal")
        if curr_code == dest_code:
            raise ValueError("既にその街に所属しています。")

        curr_town = TOWN_DATA.get(curr_code, TOWN_DATA["normal"])
        dest_town = TOWN_DATA[dest_code]

        now = int(time.time())
        dist = get_town_distance(curr_town["position"], dest_town["position"])
        movetime = get_move_town_time(target_user, dist)

        # 条件の再検証
        warnings = check_move_conditions(target_user, curr_town, dest_town, now)
        if warnings:
            raise ValueError("移転条件を満たしていません: " + ", ".join(warnings))

        # 手紙データの破棄 (to_deleted = True に設定)
        letter_json_path = file_ops.LETTER_JSON_PATH
        letter_lock_dir = file_ops.LETTER_LOCK_DIR
        
        user_id = target_user.get("id")
        
        # 手紙データのアトミックなロードと更新
        letter_data = load_data_atomically(letter_json_path, letter_lock_dir)
        if letter_data:
            letters = letter_data.get("letters", [])
            updated = False
            for l in letters:
                if str(l.get("to_id")) == str(user_id) and not l.get("to_deleted", False):
                    l["to_deleted"] = True
                    updated = True
            if updated:
                save_data_atomically(letter_data, letter_json_path, letter_lock_dir)

        # 街情報の更新と行動時間ペナルティ
        target_user["town_code"] = dest_code
        target_user["_so_move_in"] = now
        # 移動に必要な時間を行動時間に加算 (available time を消費するため、timeタイムスタンプを進める)
        target_user["time"] = target_user.get("time", now) + movetime

        # 保存
        save_user_full(username, target_user)

    except Exception as e:
        error(f"移転処理に失敗しました: {e}")
    finally:
        lock.unlock()

    context = {
        "title": "移転完了",
        "username": username,
        "message": f"「{dest_town['name']}」への移転手続きが完了しました。<br>移動に伴い {movetime // 60}分 経営時間を消費しました。"
    }
    print_html("move_success.html", context, cookies_to_set)
