import os
import sys
import time
from sub_def.file_ops import load_data_atomically
from sub_def.item_data import get_item_by_id
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def balance_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    収支報告画面 (GET)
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

    # 収支データの取得
    saletoday = int(target_user.get("saletoday", 0))
    saleyesterday = int(target_user.get("saleyesterday", 0))
    costtoday = int(target_user.get("costtoday", 0))
    costyesterday = int(target_user.get("costyesterday", 0))
    paytoday = int(target_user.get("paytoday", 0))
    payyesterday = int(target_user.get("payyesterday", 0))
    taxtoday = int(target_user.get("taxtoday", 0))
    taxyesterday = int(target_user.get("taxyesterday", 0))

    # 純利益の計算
    profittoday = saletoday - costtoday - paytoday - taxtoday
    profityesterday = saleyesterday - costyesterday - payyesterday - taxyesterday

    # 売れた商品の集計
    def format_item_sales(item_dict):
        if not item_dict:
            return []
        sales_list = []
        for key, count in item_dict.items():
            try:
                cnt = int(count)
            except (ValueError, TypeError):
                cnt = 0
            if cnt <= 0:
                continue
            
            name = key
            if str(key).isdigit():
                item_info = get_item_by_id(int(key))
                if item_info:
                    name = item_info.get("name", f"商品 No.{key}")
            
            sales_list.append({
                "name": name,
                "count": cnt
            })
        
        # 個数の降順でソート
        sales_list.sort(key=lambda x: x["count"], reverse=True)
        return sales_list

    itemtoday_list = format_item_sales(target_user.get("itemtoday", {}))
    itemyesterday_list = format_item_sales(target_user.get("itemyesterday", {}))

    context = {
        "title": "収支報告",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "saletoday": saletoday,
        "saleyesterday": saleyesterday,
        "costtoday": costtoday,
        "costyesterday": costyesterday,
        "paytoday": paytoday,
        "payyesterday": payyesterday,
        "taxtoday": taxtoday,
        "taxyesterday": taxyesterday,
        "profittoday": profittoday,
        "profityesterday": profityesterday,
        "itemtoday": itemtoday_list,
        "itemyesterday": itemyesterday_list,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("balance.html", context, cookies_to_set)
