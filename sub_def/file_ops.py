import os
import json
import tempfile
import re
from typing import Any
import sys

# プロジェクトルートの exLock をインポートできるようにパスを通す
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from exLock import exLock

def save_data_atomically(data: Any, file_path: str, lock_dir: str) -> None:
    """
    一時ファイルを経由してデータをアトミックにJSON保存する。
    """
    lock = exLock(lock_dir)
    if not lock.lock():
        raise RuntimeError(f"Lock acquisition failed for directory: {lock_dir}")

    try:
        dir_path = os.path.dirname(file_path)
        if dir_path:
            os.makedirs(dir_path, exist_ok=True)

        temp_file_path: str | None = None
        try:
            # 同一ディレクトリ内に一時ファイルを生成
            with tempfile.NamedTemporaryFile(
                mode="w", dir=dir_path, prefix=".tmp_", suffix=".json", delete=False, encoding="utf-8"
            ) as temp_file:
                json.dump(data, temp_file, ensure_ascii=False, indent=2)
                temp_file.flush()
                # 確実にディスクに書き込む
                os.fsync(temp_file.fileno())
                temp_file_path = temp_file.name

            # アトミックに置き換え
            os.replace(temp_file_path, file_path)
        except Exception as e:
            if temp_file_path and os.path.exists(temp_file_path):
                os.remove(temp_file_path)
            raise e
    finally:
        lock.unlock()

def load_data_atomically(file_path: str, lock_dir: str) -> Any:
    """
    一時ファイル置換によるアトミック書き込みを前提とし、ロック競合を避けるため
    読み込み時はロックを取得せずに安全にデータをロードする。
    """
    try:
        if not os.path.exists(file_path):
            return None
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return None

def parse_legacy_play_cgi(file_path: str) -> dict:
    """
    既存の Perl 版 play.cgi（Shift-JIS）を読み込み、Python 辞書オブジェクトにパースする。
    """
    if not os.path.exists(file_path):
        raise FileNotFoundError(f"Legacy file not found: {file_path}")

    with open(file_path, "r", encoding="cp932", errors="replace") as f:
        lines = [line.rstrip("\r\n") for line in f]

    if not lines:
        raise ValueError("Empty legacy play data")

    idx = 0
    lasttime = float(lines[idx])
    idx += 1

    # 2行目: people, nextid, blockip, taxrate, state
    line2 = lines[idx].split(",")
    idx += 1
    people = int(line2[0]) if line2[0].isdigit() else 0
    nextid = int(line2[1]) if line2[1].isdigit() else 1
    blockip = line2[2] if len(line2) > 2 else ""
    taxrate = float(line2[3]) if len(line2) > 3 and line2[3] else 0.0
    dt_state = line2[4] if len(line2) > 4 else ""

    # state パース
    state_vals = dt_state.split(":")
    state_names = ["leader", "money", "in", "out", "develop", "devem", "safety", "safem", "army", "robina", "robinb"]
    state = {}
    for i, name in enumerate(state_names):
        val = state_vals[i] if i < len(state_vals) else "0"
        try:
            if "." in val:
                state[name] = float(val)
            else:
                state[name] = int(val)
        except ValueError:
            state[name] = val

    # 3行目: wholestore (商品在庫数など)
    wholestore = [int(v) if v.isdigit() else v for v in lines[idx].split(",")]
    idx += 1

    # 4行目: event
    event_vals = lines[idx].split(",")
    idx += 1
    event = {}
    for i in range(0, len(event_vals) - 1, 2):
        event[event_vals[i]] = event_vals[i+1]

    # 5行目: town (があれば。なければ '//')
    town = {}
    if lines[idx] != '//':
        town_vals = lines[idx].split(",")
        idx += 1
        for i in range(0, len(town_vals) - 1, 2):
            town[town_vals[i]] = town_vals[i+1]

    # '//' 行までスキップ
    while idx < len(lines) and lines[idx] != '//':
        idx += 1
    if idx < len(lines) and lines[idx] == '//':
        idx += 1

    # ユーザーデータ
    users = []
    dt_index_names = [
        "id", "lastlogin", "name", "shopname", "pass", "money", "time", "rank", "showcasecount", 
        "comment", "saleyesterday", "saletoday", "costyesterday", "rankingcount", "remoteaddr", 
        "dignity", "rankingyesterday", "paytoday", "payyesterday", "profitstock", "taxmode", 
        "costtoday", "drmoney", "taxyesterday", "trush", "taxtoday", "guild", "blocklogin", 
        "nocheckip", "foundation", "job", "icon"
    ]

    while idx < len(lines):
        if not lines[idx]:
            idx += 1
            continue

        user_line1 = lines[idx].split(",")
        idx += 1

        user_data = {}
        for i, name in enumerate(dt_index_names):
            val = user_line1[i] if i < len(user_line1) else ""
            # 型変換
            if name in ("id", "lastlogin", "money", "time", "rank", "showcasecount", "saleyesterday", "saletoday", 
                        "costyesterday", "rankingcount", "dignity", "paytoday", "payyesterday", "profitstock", 
                        "taxmode", "costtoday", "drmoney", "taxyesterday", "trush", "taxtoday", "guild", 
                        "blocklogin", "nocheckip", "foundation", "icon"):
                try:
                    user_data[name] = int(val)
                except ValueError:
                    user_data[name] = val
            else:
                user_data[name] = val

        # ユーザーデータ2行目
        if idx < len(lines):
            user_line2 = lines[idx].split(":")
            idx += 1

            # 7つのコロン区切りフィールド
            # 0: showcase
            showcase_raw = user_line2[0].split(",") if len(user_line2) > 0 and user_line2[0] else []
            user_data["showcase"] = [int(v) if v.isdigit() else v for v in showcase_raw]

            # 1: price
            price_raw = user_line2[1].split(",") if len(user_line2) > 1 and user_line2[1] else []
            user_data["price"] = [int(v) if v.isdigit() else v for v in price_raw]

            # 2: item
            item_raw = user_line2[2].split(",") if len(user_line2) > 2 and user_line2[2] else []
            user_data["item"] = [int(v) if v.isdigit() else v for v in item_raw]

            # 3: itemyesterday
            itemyesterday_raw = user_line2[3].split(",") if len(user_line2) > 3 and user_line2[3] else []
            user_data["itemyesterday"] = {}
            for i in range(0, len(itemyesterday_raw) - 1, 2):
                user_data["itemyesterday"][itemyesterday_raw[i]] = int(itemyesterday_raw[i+1]) if itemyesterday_raw[i+1].isdigit() else itemyesterday_raw[i+1]

            # 4: itemtoday
            itemtoday_raw = user_line2[4].split(",") if len(user_line2) > 4 and user_line2[4] else []
            user_data["itemtoday"] = {}
            for i in range(0, len(itemtoday_raw) - 1, 2):
                user_data["itemtoday"][itemtoday_raw[i]] = int(itemtoday_raw[i+1]) if itemtoday_raw[i+1].isdigit() else itemtoday_raw[i+1]

            # 5: exp
            exp_raw = user_line2[5].split(",") if len(user_line2) > 5 and user_line2[5] else []
            user_data["exp"] = {}
            for i in range(0, len(exp_raw) - 1, 2):
                user_data["exp"][exp_raw[i]] = int(exp_raw[i+1]) if exp_raw[i+1].isdigit() else exp_raw[i+1]

            # 6: user
            user_raw = []
            if len(user_line2) > 6 and user_line2[6]:
                user_raw = re.split(r'[\t,]', user_line2[6])
            user_data["user"] = {}
            for i in range(0, len(user_raw) - 1, 2):
                user_data["user"][user_raw[i]] = int(user_raw[i+1]) if user_raw[i+1].isdigit() else user_raw[i+1]

        users.append(user_data)

    return {
        "lasttime": lasttime,
        "people": people,
        "nextid": nextid,
        "blockip": blockip,
        "taxrate": taxrate,
        "state": state,
        "wholestore": wholestore,
        "event": event,
        "town": town,
        "users": users
    }

def migrate_play_cgi_to_json(cgi_path: str, json_path: str, lock_dir: str) -> None:
    """
    Perl版 play.cgi を Python版 JSON に変換して保存する。
    """
    if os.path.exists(json_path):
        return  # すでにJSONがあれば移行不要

    # cgi_path がなければ何もしない
    if not os.path.exists(cgi_path):
        return

    data = parse_legacy_play_cgi(cgi_path)
    save_data_atomically(data, json_path, lock_dir)

def get_or_create_play_data(json_path: str, cgi_path: str, lock_dir: str) -> dict:
    """
    互換性のために残す。新構造の system_data を返す。
    """
    return load_system_data()

SAVE_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "save_data")
SYSTEM_JSON_PATH = os.path.join(SAVE_DATA_DIR, "system.json")
SYSTEM_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "system_lock_v2")
USERS_INDEX_PATH = os.path.join(SAVE_DATA_DIR, "users_index.json")
USERS_INDEX_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "users_index_lock_v2")
USERS_DETAIL_DIR = os.path.join(SAVE_DATA_DIR, "users")
USERS_DETAIL_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "users_detail_lock_v2")
LETTER_JSON_PATH = os.path.join(SAVE_DATA_DIR, "letter.json")
LETTER_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "letter_lock_v2")
BRIDE_JSON_PATH = os.path.join(SAVE_DATA_DIR, "bride.json")
BRIDE_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "bride_lock_v2")
LOG_JSON_PATH = os.path.join(SAVE_DATA_DIR, "log.json")
LOG_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "log_lock_v2")
ARMY_JSON_PATH = os.path.join(SAVE_DATA_DIR, "army.json")
ARMY_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "army_lock_v2")

INDEX_KEYS = {
    "id", "lastlogin", "name", "shopname", "pass", "rank", "point", "dignity", 
    "guild", "blocklogin", "nocheckip", "foundation", "job", "icon", 
    "showcase", "price", "money"
}

def load_system_data() -> dict:
    os.makedirs(os.path.dirname(SYSTEM_JSON_PATH), exist_ok=True)
    data = load_data_atomically(SYSTEM_JSON_PATH, SYSTEM_LOCK_DIR)
    if not data:
        import time
        data = {
            "lasttime": time.time(),
            "people": 500000,
            "nextid": 100,
            "blockip": "",
            "taxrate": 0.0,
            "state": {
                "leader": "",
                "money": 0,
                "in": 0,
                "out": 0,
                "develop": 5001,
                "devem": 0,
                "safety": 5001,
                "safem": 0,
                "army": 0,
                "robina": 2000,
                "robinb": 0
            },
            "wholestore": [],
            "event": {},
            "town": {}
        }
        save_data_atomically(data, SYSTEM_JSON_PATH, SYSTEM_LOCK_DIR)
    return data

def save_system_data(system_data: dict) -> None:
    save_data_atomically(system_data, SYSTEM_JSON_PATH, SYSTEM_LOCK_DIR)

def load_users_index() -> list[dict]:
    os.makedirs(os.path.dirname(USERS_INDEX_PATH), exist_ok=True)
    data = load_data_atomically(USERS_INDEX_PATH, USERS_INDEX_LOCK_DIR)
    if data is None:
        data = []
        save_data_atomically(data, USERS_INDEX_PATH, USERS_INDEX_LOCK_DIR)
    return data

def save_users_index(index_data: list[dict]) -> None:
    save_data_atomically(index_data, USERS_INDEX_PATH, USERS_INDEX_LOCK_DIR)

def load_user_detail(username: str) -> dict | None:
    os.makedirs(USERS_DETAIL_DIR, exist_ok=True)
    user_file = os.path.join(USERS_DETAIL_DIR, f"{username}.json")
    if not os.path.exists(user_file):
        return None
    user_lock_dir = os.path.join(SAVE_DATA_DIR, "locks", f"user_{username}_lock")
    return load_data_atomically(user_file, user_lock_dir)

def save_user_detail(username: str, detail_data: dict) -> None:
    os.makedirs(USERS_DETAIL_DIR, exist_ok=True)
    user_file = os.path.join(USERS_DETAIL_DIR, f"{username}.json")
    user_lock_dir = os.path.join(SAVE_DATA_DIR, "locks", f"user_{username}_lock")
    save_data_atomically(detail_data, user_file, user_lock_dir)

def load_user_full(username: str, index_list: list[dict] | None = None) -> dict | None:
    if index_list is None:
        index_list = load_users_index()
    
    index_item = None
    for item in index_list:
        if item.get("name") == username:
            index_item = item
            break
            
    if not index_item:
        return None
        
    detail = load_user_detail(username)
    if detail is None:
        detail = {}
        
    full_data = index_item.copy()
    full_data.update(detail)
    return full_data

def save_user_full(username: str, user_full_data: dict) -> None:
    index_item = {}
    for k in INDEX_KEYS:
        index_item[k] = user_full_data.get(k)
    index_item["showcase"] = index_item.get("showcase") or []
    index_item["price"] = index_item.get("price") or []
    
    detail_item = {}
    for k, v in user_full_data.items():
        if k not in INDEX_KEYS:
            detail_item[k] = v

    from exLock import exLock
    index_lock = exLock(USERS_INDEX_LOCK_DIR)
    if not index_lock.lock():
        raise RuntimeError("Failed to lock users index")
    try:
        index_list = []
        if os.path.exists(USERS_INDEX_PATH):
            with open(USERS_INDEX_PATH, "r", encoding="utf-8") as f:
                index_list = json.load(f)
                
        updated = False
        for i, item in enumerate(index_list):
            if item.get("name") == username:
                index_list[i] = index_item
                updated = True
                break
        if not updated:
            index_list.append(index_item)
            
        with open(USERS_INDEX_PATH, "w", encoding="utf-8") as f:
            json.dump(index_list, f, ensure_ascii=False, indent=2)
    finally:
        index_lock.unlock()
        
    user_lock_dir = os.path.join(SAVE_DATA_DIR, "locks", f"user_{username}_lock")
    detail_lock = exLock(user_lock_dir)
    if not detail_lock.lock():
        raise RuntimeError("Failed to lock users detail")
    try:
        os.makedirs(USERS_DETAIL_DIR, exist_ok=True)
        user_file = os.path.join(USERS_DETAIL_DIR, f"{username}.json")
        with open(user_file, "w", encoding="utf-8") as f:
            json.dump(detail_item, f, ensure_ascii=False, indent=2)
    finally:
        detail_lock.unlock()

def push_log(mode: int, user_id: int, msg: str) -> None:
    """
    全体ログ (log.json) にログレコードを追加する。
    """
    import time
    from exLock import exLock
    lock = exLock(LOG_LOCK_DIR)
    if not lock.lock():
        raise RuntimeError("Failed to lock log data")
    
    try:
        os.makedirs(os.path.dirname(LOG_JSON_PATH), exist_ok=True)
        data = None
        if os.path.exists(LOG_JSON_PATH):
            try:
                with open(LOG_JSON_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except Exception:
                pass
        
        if not data or not isinstance(data, dict) or "logs" not in data:
            data = {"logs": []}
            
        new_record = {
            "time": int(time.time()),
            "mode": mode,
            "id": user_id,
            "msg": msg
        }
        
        # 先頭に追加
        data["logs"].insert(0, new_record)
        # 上限 1000 件
        data["logs"] = data["logs"][:1000]
        
        with open(LOG_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    finally:
        lock.unlock()

def load_logs() -> list[dict]:
    """
    全体ログ (log.json) を読み込む。存在しない場合は空リストを返す。
    """
    data = load_data_atomically(LOG_JSON_PATH, LOG_LOCK_DIR)
    if not data or not isinstance(data, dict):
        return []
    return data.get("logs", [])

def load_army_data() -> dict:
    """
    防衛軍データ (army.json) を読み込む。存在しない場合は初期構造を返す。
    """
    data = load_data_atomically(ARMY_JSON_PATH, ARMY_LOCK_DIR)
    if not data or not isinstance(data, dict):
        return {"armies": {}, "riots": []}
    if "armies" not in data:
        data["armies"] = {}
    if "riots" not in data:
        data["riots"] = []
    return data

def save_army_data(data: dict) -> None:
    """
    防衛軍データ (army.json) をアトミックに保存する。
    """
    save_data_atomically(data, ARMY_JSON_PATH, ARMY_LOCK_DIR)
