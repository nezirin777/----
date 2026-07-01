import os
import json
import shutil

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DATA_DIR = os.path.join(PROJECT_ROOT, "data")
SAVE_DATA_DIR = os.path.join(PROJECT_ROOT, "save_data")
USERS_DIR = os.path.join(SAVE_DATA_DIR, "users")

# 各ユーザーのインデックス抽出キー
INDEX_KEYS = {
    "id", "lastlogin", "name", "shopname", "pass", "rank", "point", "dignity", 
    "guild", "blocklogin", "nocheckip", "foundation", "job", "icon", 
    "showcase", "price"
}

def migrate():
    print("Migration started...")
    
    # 1. フォルダの作成
    os.makedirs(USERS_DIR, exist_ok=True)
    os.makedirs(os.path.join(SAVE_DATA_DIR, "locks"), exist_ok=True)

    play_json_path = os.path.join(DATA_DIR, "play.json")
    if not os.path.exists(play_json_path):
        print(f"No play.json found at {play_json_path}. Nothing to migrate for play data.")
    else:
        # 2. play.json ロード
        with open(play_json_path, "r", encoding="utf-8") as f:
            play_data = json.load(f)

        # 3. system.json 作成
        system_data = {
            "lasttime": play_data.get("lasttime", 0.0),
            "people": play_data.get("people", 500000),
            "nextid": play_data.get("nextid", 100),
            "blockip": play_data.get("blockip", ""),
            "taxrate": play_data.get("taxrate", 0.0),
            "state": play_data.get("state", {}),
            "wholestore": play_data.get("wholestore", []),
            "event": play_data.get("event", {}),
            "town": play_data.get("town", {})
        }
        
        system_path = os.path.join(SAVE_DATA_DIR, "system.json")
        with open(system_path, "w", encoding="utf-8") as f:
            json.dump(system_data, f, ensure_ascii=False, indent=2)
        print(f"Created {system_path}")

        # 4. users_index.json と 各個別 json の作成
        users_index = []
        for u in play_data.get("users", []):
            username = u.get("name")
            if not username:
                continue

            # インデックスデータ構築
            index_item = {}
            for k in INDEX_KEYS:
                index_item[k] = u.get(k)
            # 値のデフォルト補正
            index_item["showcase"] = index_item.get("showcase") or []
            index_item["price"] = index_item.get("price") or []
            users_index.append(index_item)

            # 詳細データ構築 (インデックスキー以外のすべて)
            detail_item = {}
            for k, v in u.items():
                if k not in INDEX_KEYS:
                    detail_item[k] = v

            user_detail_path = os.path.join(USERS_DIR, f"{username}.json")
            with open(user_detail_path, "w", encoding="utf-8") as f:
                json.dump(detail_item, f, ensure_ascii=False, indent=2)
            print(f"Created user detail: {user_detail_path}")

        users_index_path = os.path.join(SAVE_DATA_DIR, "users_index.json")
        with open(users_index_path, "w", encoding="utf-8") as f:
            json.dump(users_index, f, ensure_ascii=False, indent=2)
        print(f"Created {users_index_path}")

    # 5. その他の動的共有データを data/ から save_data/ へ移動またはコピー
    shared_files = ["guild.json", "dragon.json", "request.json", "letter.json", "treebbs.json"]
    for file_name in shared_files:
        src = os.path.join(DATA_DIR, file_name)
        dst = os.path.join(SAVE_DATA_DIR, file_name)
        if os.path.exists(src):
            shutil.copy(src, dst)
            print(f"Copied shared data: {src} -> {dst}")
        else:
            # 存在しなければ空のダミーデータを作成
            if not os.path.exists(dst):
                dummy = {}
                if file_name == "guild.json":
                    dummy = {"guilds": {}, "entries": [], "global_logs": []}
                elif file_name == "request.json":
                    dummy = []
                elif file_name == "treebbs.json":
                    dummy = {"next_id": 1, "posts": []}
                elif file_name == "dragon.json":
                    dummy = {}
                
                with open(dst, "w", encoding="utf-8") as f:
                    json.dump(dummy, f, ensure_ascii=False, indent=2)
                print(f"Created default dummy for {dst}")

    print("Migration successfully completed.")

if __name__ == "__main__":
    migrate()
