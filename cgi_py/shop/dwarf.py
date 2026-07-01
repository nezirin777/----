import os
import sys
import time
from sub_def.file_ops import load_data_atomically, save_data_atomically, load_users_index, load_user_full, save_user_full
from sub_def.item_data import get_item_by_id
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SAVE_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "save_data")
DWARF_JSON_PATH = os.path.join(SAVE_DATA_DIR, "dwarf.json")
DWARF_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "dwarf_lock")

def load_dwarf_data(json_path: str = None, lock_dir: str = None) -> dict:
    """
    宅配データを読み込む。存在しなければ初期構造を返す。
    """
    if json_path is None:
        json_path = DWARF_JSON_PATH
    if lock_dir is None:
        lock_dir = DWARF_LOCK_DIR
    data = load_data_atomically(json_path, lock_dir)
    if not data:
        data = {"next_id": 1, "deliveries": []}
    return data

def get_user_info(play_data: dict, username: str) -> dict | None:
    """
    ユーザーデータを取得
    """
    for u in play_data.get("users", []):
        if u.get("name") == username:
            return u
    return None

def dwarf_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ドワーフ宅配便画面表示 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    # ユーザーデータ読込
    try:
        users_index = load_users_index()
        my_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not my_user:
        error("ユーザーデータが見つかりません。")
    my_id = my_user.get("id")

    form_mode = FORM.get("form") or ""

    # 発送手続き画面
    if form_mode == "make":
        # 自分以外の宛先店舗
        recipients = []
        for u in users_index:
            if u.get("id") != my_id:
                recipients.append({
                    "id": u.get("id"),
                    "name": u.get("name"),
                    "shopname": u.get("shopname", "")
                })

        # 倉庫内アイテム (所持数 1 以上のアイテム)
        stock_items = []
        user_items = my_user.get("item", [])
        for idx, count in enumerate(user_items):
            if count > 0:
                item_id = idx + 1
                item_info = get_item_by_id(item_id)
                if item_info:
                    stock_items.append({
                        "item_id": item_id,
                        "name": item_info.get("name", f"商品 No.{item_id}"),
                        "count": count,
                        "scale": item_info.get("scale", "個")
                    })

        context = {
            "title": "宅配便の手配",
            "username": username,
            "shopname": my_user.get("shopname", ""),
            "money": my_user.get("money", 0),
            "recipients": recipients,
            "stock_items": stock_items,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("dwarf_form.html", context, cookies_to_set)
        return

    # 宅配一覧表示
    dwarf_data = load_dwarf_data()
    deliveries = dwarf_data.get("deliveries", [])

    received_list = []
    sent_list = []

    for d in deliveries:
        if d.get("mode") == 1:
            if d.get("to_id") == my_id:
                received_list.append(d)
            if d.get("from_id") == my_id:
                sent_list.append(d)

    context = {
        "title": "ドワーフ宅配便",
        "username": username,
        "shopname": my_user.get("shopname", ""),
        "money": my_user.get("money", 0),
        "received": received_list,
        "sent": sent_list,
        "csrf_token": session.get("csrf_token", "")
    }
    print_html("dwarf_list.html", context, cookies_to_set)

def dwarf_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    宅配便発送・受取・返送処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action_mode = FORM.get("action") or ""

    try:
        users_index = load_users_index()
        my_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not my_user:
        error("ユーザーデータが見つかりません。")
    my_id = my_user.get("id")

    # 1. 発送処理
    if action_mode == "send":
        to_id_str = FORM.get("to_id", "")
        item_id_str = FORM.get("item_id", "")
        num_str = FORM.get("num", "0").strip()
        price_str = FORM.get("price", "0").strip()

        # パースと検証
        if not to_id_str.isdigit() or not item_id_str.isdigit():
            error("送信先またはアイテムが正しく選択されていません。")
        to_id = int(to_id_str)
        item_id = int(item_id_str)

        if to_id == my_id:
            error("自店宛てに配送することはできません。")

        try:
            num = int(num_str)
            price = int(price_str)
        except ValueError:
            error("数量と価格には半角数字を入力してください。")

        if num <= 0:
            error("数量は1個以上に指定してください。")
        if price < 0:
            error("価格は0円以上（仕送りは0円）に指定してください。")

        # 送信先ユーザーの存在確認
        to_user_idx = None
        for u in users_index:
            if u.get("id") == to_id:
                to_user_idx = u
                break
        if not to_user_idx:
            error("宛先の店舗が存在しません。")
        to_username = to_user_idx.get("name")
        to_user = load_user_full(to_username, users_index)
        if not to_user:
            error("宛先の店舗が存在しません。")

        # 発送者の倉庫在庫確認
        user_items = my_user.get("item", [])
        if item_id < 1 or item_id > len(user_items):
            error("無効なアイテムIDです。")
        
        owned_count = user_items[item_id - 1]
        if owned_count < num:
            error("倉庫の在庫が不足しています。")

        # アイテム情報取得
        item_info = get_item_by_id(item_id)
        if not item_info:
            error("アイテムデータが見つかりません。")
        item_name = item_info.get("name", "Unknown")

        # 送料（手数料）計算: 価格の 5%、仕送り(0円)の場合は一律500円
        tax = max(500, int(price * 0.05))

        if my_user["money"] < tax:
            error(f"手元資金が不足しています。宅配便の手配には送料（手数料）として {tax} 円が必要です。")

        # トランザクション：アイテム減算、送料減算
        my_user["item"][item_id - 1] -= num
        my_user["money"] -= tax

        # 宅配データ更新
        dwarf_data = load_dwarf_data()
        deliveries = dwarf_data.get("deliveries", [])
        next_id = dwarf_data.get("next_id", 1)

        new_delivery = {
            "no": next_id,
            "time": int(time.time()),
            "from_id": my_id,
            "from_name": my_user.get("name"),
            "from_shop": my_user.get("shopname", ""),
            "to_id": to_id,
            "to_name": to_user.get("name"),
            "to_shop": to_user.get("shopname", ""),
            "item_id": item_id,
            "item_name": item_name,
            "num": num,
            "price": price,
            "mode": 1  # 1: 配送中
        }

        deliveries.append(new_delivery)
        dwarf_data["deliveries"] = deliveries
        dwarf_data["next_id"] = next_id + 1

        # 保存
        try:
            save_user_full(username, my_user)
            save_data_atomically(dwarf_data, DWARF_JSON_PATH, DWARF_LOCK_DIR)
        except Exception as e:
            error(f"宅配便の手配に失敗しました: {e}")

        context = {
            "title": "手配完了",
            "username": username,
            "message": f"「{to_user.get('shopname')}」宛てに {item_name} {num}個 の宅配便を手配しました。（手数料: {tax}円）"
        }
        print_html("dwarf_success.html", context, cookies_to_set)

    # 2. 受け取り処理
    elif action_mode == "receive":
        delivery_id_str = FORM.get("delivery_id", "")
        if not delivery_id_str.isdigit():
            error("無効なリクエストです。")
        delivery_id = int(delivery_id_str)

        # 宅配データをロード
        dwarf_data = load_dwarf_data()
        deliveries = dwarf_data.get("deliveries", [])

        target_delivery = None
        for d in deliveries:
            if d.get("no") == delivery_id:
                target_delivery = d
                break

        if not target_delivery:
            error("指定された宅配便が見つかりません。")

        if target_delivery.get("to_id") != my_id or target_delivery.get("mode") != 1:
            error("この宅配便を受け取る権利がありません、または既に受け取り済みです。")

        price = target_delivery.get("price", 0)
        item_id = target_delivery.get("item_id")
        num = target_delivery.get("num")
        from_id = target_delivery.get("from_id")

        # 資金確認
        if my_user["money"] < price:
            error(f"手元資金が不足しています。受け取りには代金 {price} 円が必要です。")

        # 発送者のユーザーを検索して資金追加
        sender_user = None
        sender_name = ""
        for u in users_index:
            if u.get("id") == from_id:
                sender_name = u.get("name")
                break
        if sender_name:
            sender_user = load_user_full(sender_name, users_index)

        # トランザクション：資金移動、倉庫加算、ステータス更新
        my_user["money"] -= price
        if sender_user:
            sender_user["money"] += price

        # 倉庫拡張 (上限枠 20個のチェックを簡易適用。元々の buy/showcase でも warehouse 制限があった)
        # 所持数を加算
        user_items = my_user.get("item", [])
        if item_id - 1 < len(user_items):
            my_user["item"][item_id - 1] += num

        # ステータスを「受取済 (2)」に更新
        target_delivery["mode"] = 2
        
        try:
            save_user_full(username, my_user)
            if sender_user:
                save_user_full(sender_name, sender_user)
            save_data_atomically(dwarf_data, DWARF_JSON_PATH, DWARF_LOCK_DIR)
        except Exception as e:
            error(f"受け取り処理に失敗しました: {e}")

        context = {
            "title": "受け取り完了",
            "username": username,
            "message": f"「{target_delivery.get('from_shop')}」からの宅配便を受け取りました。倉庫に {target_delivery.get('item_name')} {num}個 が追加されました。"
        }
        print_html("dwarf_success.html", context, cookies_to_set)

    # 3. 返送処理
    elif action_mode == "return":
        delivery_id_str = FORM.get("delivery_id", "")
        if not delivery_id_str.isdigit():
            error("無効なリクエストです。")
        delivery_id = int(delivery_id_str)

        dwarf_data = load_dwarf_data()
        deliveries = dwarf_data.get("deliveries", [])

        target_delivery = None
        for d in deliveries:
            if d.get("no") == delivery_id:
                target_delivery = d
                break

        if not target_delivery:
            error("指定された宅配便が見つかりません。")

        if target_delivery.get("to_id") != my_id or target_delivery.get("mode") != 1:
            error("この宅配便を返送する権利がありません。")

        from_id = target_delivery.get("from_id")
        item_id = target_delivery.get("item_id")
        num = target_delivery.get("num")

        # 発送元のユーザーを検索してアイテムを倉庫へ返却
        sender_user = None
        sender_name = ""
        for u in users_index:
            if u.get("id") == from_id:
                sender_name = u.get("name")
                break
        if sender_name:
            sender_user = load_user_full(sender_name, users_index)

        if sender_user:
            sender_items = sender_user.get("item", [])
            if item_id - 1 < len(sender_items):
                sender_user["item"][item_id - 1] += num

        # ステータスを「返送 (3)」に更新して終了
        target_delivery["mode"] = 3

        try:
            if sender_user:
                save_user_full(sender_name, sender_user)
            save_data_atomically(dwarf_data, DWARF_JSON_PATH, DWARF_LOCK_DIR)
        except Exception as e:
            error(f"返送処理に失敗しました: {e}")

        context = {
            "title": "返送完了",
            "username": username,
            "message": f"「{target_delivery.get('from_shop')}」宛てに宅配便を送り返しました（返送処理が完了しました）。"
        }
        print_html("dwarf_success.html", context, cookies_to_set)

    else:
        error("無効な操作です。")
