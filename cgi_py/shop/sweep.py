import os
import sys
import time
from sub_def.file_ops import load_user_full, save_user_full
from sub_def.item_data import get_define
from sub_def.utils import print_html, error, redirect, parse_time_or_number

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_time_deal_money(price: int) -> int:
    """
    ゴミ量や資金移動に基づく所要時間（秒数）の計算
    """
    if price <= 0:
        return 0
    time_send_money = parse_time_or_number(get_define("TimeSendMoney", 300))
    time_send_money_plus = parse_time_or_number(get_define("TimeSendMoneyPlus", 100000))
    if time_send_money_plus == 0:
        return time_send_money
    return int(time_send_money * price / time_send_money_plus) + time_send_money

def sweep_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    お掃除確認画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    trush = target_user.get("trush", 0)
    time_send_money = parse_time_or_number(get_define("TimeSendMoney", 300))
    
    # 掃除に必要な全時間（端数切り上げ）
    usetime = get_time_deal_money(trush) - time_send_money + 3599
    time_needed = max(0, int(usetime / 3600))

    # 持ち時間
    now = time.time()
    user_time = target_user.get("time", now)
    available_seconds = max(0, int(now - user_time))
    stock_time = int(available_seconds / 3600)

    # 掃除オプション
    qty_options = []
    if trush >= 10000:
        # 代表的な掃除時間オプションの算出
        candidates = [1, 2, 3, 5, 10]
        # 掃除最大・持ち時間最大を追加
        candidates.append(time_needed)
        candidates.append(stock_time)
        
        # 重複削除してソート
        candidates = sorted(list(set(candidates)))
        
        old_val = -1
        for val in candidates:
            if val <= 0 or val == old_val:
                continue
            # 掃除最大、または持ち時間最大を超える候補は除外
            if val > time_needed or val > stock_time:
                continue
            
            label = f"{val} 時間"
            if val == time_needed:
                label += " (掃除最大)"
            elif val == stock_time:
                label += " (持ち時間最大)"
                
            qty_options.append({
                "hours": val,
                "label": label
            })
            old_val = val

    context = {
        "title": "お掃除",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "trush": trush,
        "trush_kg": int(trush / 10000),
        "time_needed": time_needed,
        "stock_time": stock_time,
        "qty_options": qty_options,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("sweep.html", context, cookies_to_set)

def sweep_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    お掃除実行処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    # フォームパラメータ取得
    cnt1_str = FORM.get("cnt1", "0")
    cnt2_str = FORM.get("cnt2", "").strip()

    try:
        cnt1 = int(cnt1_str)
        cnt2 = int(cnt2_str) if cnt2_str else 0
    except ValueError:
        error("掃除時間には半角数字を入力してください。")

    count = cnt2 if cnt2 > 0 else cnt1
    if count <= 0:
        error("掃除時間を1時間以上に指定してください。")

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    trush = target_user.get("trush", 0)
    if trush <= 0:
        error("お店には片付けるごみはありません。")

    # 持ち時間チェック
    now = time.time()
    user_time = target_user.get("time", now)
    available_seconds = max(0, int(now - user_time))
    stock_time = int(available_seconds / 3600)

    if count > stock_time:
        error("指定された掃除時間に対して、持ち時間が足りません。")

    # 所要時間とゴミ片付け量の計算
    time_send_money = parse_time_or_number(get_define("TimeSendMoney", 300))
    time_send_money_plus = parse_time_or_number(get_define("TimeSendMoneyPlus", 100000))

    usetime_actual = get_time_deal_money(trush)
    if usetime_actual > count * 3600:
        usetime_actual = count * 3600

    # 片付け量
    deal = int(count * 3600 / time_send_money * time_send_money_plus)
    if trush < deal:
        deal = trush

    # トランザクション適用
    target_user["trush"] = trush - deal
    target_user["time"] = user_time + usetime_actual

    try:
        save_user_full(username, target_user)
    except Exception as e:
        error(f"お掃除データの保存に失敗しました: {e}")

    # 成功画面
    context = {
        "title": "お掃除完了",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "hours_requested": count,
        "usetime_str": f"{usetime_actual // 3600}時間{(usetime_actual % 3600) // 60}分",
        "trush_before_kg": int(trush / 10000),
        "trush_deal_kg": int(deal / 10000),
        "trush_after_kg": int(target_user["trush"] / 10000)
    }

    print_html("sweep_success.html", context, cookies_to_set)
