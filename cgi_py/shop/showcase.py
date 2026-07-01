import os
import sys
import time
from sub_def.file_ops import load_data_atomically, save_data_atomically, load_user_full, save_user_full
from sub_def.item_data import get_item_by_id, get_define
from sub_def.utils import print_html, error, redirect, parse_time_or_number

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def showcase_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    陳列棚の一覧表示 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    try:
        target_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    showcase_count = target_user.get("showcasecount", 1)
    showcase_list = target_user.get("showcase", [])
    price_list = target_user.get("price", [])
    user_items = target_user.get("item", [])

    showcases = []
    for cnt in range(showcase_count):
        item_id = showcase_list[cnt] if cnt < len(showcase_list) else 0
        price = price_list[cnt] if cnt < len(price_list) else 0
        
        item_info = get_item_by_id(item_id) if item_id > 0 else None
        
        if item_info:
            raw_stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            try:
                stock = int(raw_stock)
            except (ValueError, TypeError):
                stock = 0
            showcases.append({
                "no": cnt,
                "label": f"棚{cnt + 1}",
                "item_id": item_id,
                "name": item_info.get("name", "Unknown"),
                "price": price,
                "std_price": item_info.get("price", 0),
                "stock": stock,
                "scale": item_info.get("scale", "個"),
                "icon_url": f"./image/item-no-{item_id}.png"
            })
        else:
            showcases.append({
                "no": cnt,
                "label": f"棚{cnt + 1}",
                "item_id": 0,
                "name": "（空き）",
                "price": 0,
                "std_price": 0,
                "stock": 0,
                "scale": "",
                "icon_url": ""
            })

    context = {
        "title": "陳列棚",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "showcases": showcases,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("showcase.html", context, cookies_to_set)


def showcase_detail_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    倉庫からアイテムを陳列するための詳細設定画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    item_id_str = FORM.get("item_id")
    if not item_id_str:
        error("アイテムIDが指定されていません。")

    try:
        item_id = int(item_id_str)
    except ValueError:
        error("無効なアイテムIDです。")

    item_info = get_item_by_id(item_id)
    if not item_info:
        error("指定された商品は存在しません。")

    # 陳列不可フラグ 's' が含まれているかチェック
    if "s" in item_info.get("flag", ""):
        error(f"{item_info.get('name')} を販売することはできません。")

    try:
        target_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    user_items = target_user.get("item", [])
    raw_stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
    try:
        stock = int(raw_stock)
    except (ValueError, TypeError):
        stock = 0
    if stock <= 0:
        error(f"{item_info.get('name')} は倉庫にありません。")

    # ユーザーの陳列棚リスト（選択肢用）
    showcase_count = target_user.get("showcasecount", 1)
    showcase_list = target_user.get("showcase", [])
    
    shelves = []
    for cnt in range(showcase_count):
        curr_id = showcase_list[cnt] if cnt < len(showcase_list) else 0
        curr_info = get_item_by_id(curr_id) if curr_id > 0 else None
        curr_name = curr_info.get("name", "空き") if curr_info else "空き"
        shelves.append({
            "no": cnt,
            "label": f"棚{cnt + 1} (現在: {curr_name})"
        })

    # 消費時間
    usetime = get_define("timeeditshowcase", 900)
    usetime_str = f"{usetime // 60}分"

    context = {
        "title": "商品詳細設定",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "item_id": item_id,
        "item_name": item_info.get("name", ""),
        "item_info": item_info.get("info", ""),
        "type": item_info.get("type", ""),
        "std_price": item_info.get("price", 0),
        "cost": item_info.get("cost", 0),
        "stock": stock,
        "scale": item_info.get("scale", "個"),
        "shelves": shelves,
        "usetime_str": usetime_str,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("showcase_detail.html", context, cookies_to_set)


def showcase_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    陳列実行または陳列中止 (POST/GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    # パラメータ取得
    try:
        no = int(FORM.get("no", "-1"))
        item_id = int(FORM.get("item", "0"))  # itemがない場合は0（陳列中止）
    except ValueError:
        error("パラメータが不正です。")

    if no < 0:
        error("棚の指定が正しくありません。")

    try:
        target_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    # 1. 範囲チェック
    showcase_count = target_user.get("showcasecount", 1)
    if no >= showcase_count:
        error("無効な棚を指定しました。")

    # 2. 時間チェック
    usetime = parse_time_or_number(get_define("TimeEditShowcase", 900))
    now = time.time()
    user_time = target_user.get("time", now)
    available_time = now - user_time
    if available_time < usetime:
        error("行動時間が足りません。")

    # 3. 陳列 or 中止
    price = 0
    if item_id > 0:
        item_info = get_item_by_id(item_id)
        if not item_info:
            error("商品情報が見つかりません。")
        if "s" in item_info.get("flag", ""):
            error(f"{item_info.get('name')} は陳列できません。")

        user_items = target_user.get("item", [])
        raw_stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
        try:
            stock = int(raw_stock)
        except (ValueError, TypeError):
            stock = 0
        if stock <= 0:
            error("その商品は倉庫にありません。")

        # 価格計算
        per_str = FORM.get("per", "100")
        prc_str = FORM.get("prc", "0").strip()

        try:
            per = int(per_str)
            prc = int(prc_str) if prc_str else 0
        except ValueError:
            error("価格指定に無効な値が含まれています。")

        if prc > 0:
            price = prc
        else:
            price = int(item_info.get("price", 0) / 100 * per)

        if price <= 0:
            price = 1  # 最低1円

        # 最大金額制限
        max_money = 99999999
        if price > max_money:
            price = max_money
    else:
        item_id = 0
        price = 0

    # 4. データ書き換えと時間消費
    target_user["time"] = user_time + usetime
    
    # リスト長を調整
    while len(target_user["showcase"]) <= no:
        target_user["showcase"].append(0)
    while len(target_user["price"]) <= no:
        target_user["price"].append(0)

    target_user["showcase"][no] = item_id
    target_user["price"][no] = price

    try:
        save_user_full(username, target_user)
    except Exception as e:
        error(f"陳列棚の更新に失敗しました: {e}")

    # 陳列棚一覧画面へ戻る
    redirect("action.py?mode=showcase", cookies_to_set)
