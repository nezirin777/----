import os
import sys
from sub_def.file_ops import load_data_atomically
from sub_def.item_data import get_item_by_id, get_all_items
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def stock_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    倉庫内の所持アイテム一覧表示 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    from sub_def.file_ops import load_user_full
    try:
        target_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    # 倉庫アイテムのリスト化
    user_items = target_user.get("item", [])
    stock_list = []

    # 商品マスタと照合して、所持数 > 0 のアイテムを抽出
    # インデックス i が商品番号に対応する
    for i, count_val in enumerate(user_items):
        try:
            count = int(count_val)
        except (ValueError, TypeError):
            count = 0
        if count > 0:
            item_info = get_item_by_id(i + 1)
            if item_info:
                # 画面表示用に成形
                stock_list.append({
                    "id": i + 1,
                    "name": item_info.get("name", "Unknown"),
                    "type": item_info.get("type", ""),
                    "info": item_info.get("info", ""),
                    "price": item_info.get("price", 0),
                    "count": count,
                    "icon_url": f"./image/item-no-{i + 1}.png"
                })

    context = {
        "title": "倉庫",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "stock_list": stock_list,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("stock.html", context, cookies_to_set)
