import os
import sys
import time
from typing import Any

from sub_def.file_ops import (
    load_user_full,
    save_user_full,
    load_army_data,
    save_army_data,
    load_system_data,
    save_system_data,
    push_log
)
from sub_def.utils import print_html, error, redirect
from cgi_py.shop.palace import DIGNITY_TITLES, get_dignity_level

def get_army_price(system_data: dict) -> int:
    """
    雇用価格：反乱軍イベント中は1500G、通常は1000G
    """
    event = system_data.get("event", {})
    rebel_limit = event.get("rebel", 0)
    now = time.time()
    try:
        rebel_limit = float(rebel_limit)
    except (ValueError, TypeError):
        rebel_limit = 0.0
    if now < rebel_limit:
        return 1500
    return 1000

def check_count(cnt1_str: str, cnt2_str: str, default: int, limit: int) -> int:
    try:
        cnt1 = int(cnt1_str) if cnt1_str else 0
        cnt2 = int(cnt2_str) if cnt2_str else 0
    except ValueError:
        return default
    
    val = cnt2 if cnt2 > 0 else cnt1
    val = max(0, min(limit, val))
    return val

def format_hms(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h > 0:
        return f"{h}時間{m}分{s}秒"
    elif m > 0:
        return f"{m}分{s}秒"
    return f"{s}秒"

def army_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    傭兵所画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    system_data = load_system_data()
    army_data = load_army_data()

    user_id = str(target_user.get("id"))
    armies = army_data.get("armies", {})
    riots = army_data.get("riots", [])

    current_army = armies.get(user_id, 0)
    is_riot = user_id in riots

    # 雇用価格
    price = get_army_price(system_data)

    # 爵位に基づく上限
    dignity = target_user.get("dignity", 0)
    dignity_level = get_dignity_level(dignity)
    level_name = DIGNITY_TITLES[dignity_level] if dignity_level < len(DIGNITY_TITLES) else "平民"
    
    limit_max = dignity * 1000
    limit = limit_max - current_army

    # 持ち時間
    now = time.time()
    user_time = target_user.get("time", now)
    available_seconds = max(0, int(now - user_time))
    available_seconds = min(86400, available_seconds) # 最大24時間
    stock_time_str = format_hms(available_seconds)

    # 雇用オプション構築
    options_buy = []
    if limit > 0 and target_user.get("money", 0) >= price:
        money_max_qty = target_user["money"] // price
        candidates = [1000, 5000, 10000, 20000, limit, money_max_qty]
        # 重複削除・ソート
        candidates = sorted(list(set(candidates)))
        
        old_cnt = -1
        for cnt in candidates:
            if cnt <= 0 or cnt == old_cnt:
                continue
            if cnt > limit or cnt > money_max_qty:
                continue
            
            label = f"{cnt} 人"
            if cnt == limit:
                label += " (雇用最大)"
            elif cnt == money_max_qty:
                label += " (資金最大)"
            
            options_buy.append({
                "value": cnt,
                "label": label
            })
            old_cnt = cnt

    # 解雇オプション構築
    options_fire = []
    if current_army > 0:
        candidates = [1000, 5000, 10000, 20000, current_army]
        candidates = sorted(list(set(candidates)))
        
        old_cnt = -1
        for cnt in candidates:
            if cnt <= 0 or cnt == old_cnt:
                continue
            if cnt > current_army:
                continue
            
            label = f"{cnt} 人"
            if cnt == current_army:
                label += " (兵士最大)"
                
            options_fire.append({
                "value": cnt,
                "label": label
            })
            old_cnt = cnt

    # 武装蜂起・反乱加勢・護衛協力の表示フラグ
    event = system_data.get("event", {})
    rebel_limit = event.get("rebel", 0)
    try:
        rebel_limit = float(rebel_limit)
    except (ValueError, TypeError):
        rebel_limit = 0.0
    
    is_rebel_active = now < rebel_limit
    is_leader = system_data.get("state", {}).get("leader") == target_user.get("id")

    show_rebel = not is_rebel_active and not is_leader and current_army >= 2500
    show_rebel_assist = is_rebel_active and not is_riot
    show_guard_assist = is_rebel_active and not is_riot

    context = {
        "title": "傭兵所",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "level_name": level_name,
        "dignity": dignity,
        "limit_max": limit_max,
        "price": price,
        "current_army": current_army,
        "is_riot": is_riot,
        "is_rebel_active": is_rebel_active,
        "stock_time_str": stock_time_str,
        "options_buy": options_buy,
        "options_fire": options_fire,
        "show_rebel": show_rebel,
        "show_rebel_assist": show_rebel_assist,
        "show_guard_assist": show_guard_assist,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("army.html", context, cookies_to_set)

def army_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    防衛軍アクション処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    mode = FORM.get("mode")
    if not mode:
        error("不正なリクエストです。")

    from sub_def.file_ops import ARMY_LOCK_DIR
    from exLock import exLock

    lock = exLock(ARMY_LOCK_DIR)
    if not lock.lock():
        error("現在他店舗が防衛軍データを操作中です。時間をおいてやり直してください。")

    try:
        # データのロード
        system_data = load_system_data()
        army_data = load_army_data()
        target_user = load_user_full(username)

        if not target_user:
            error("ユーザーデータが見つかりません。")

        user_id = str(target_user.get("id"))
        armies = army_data.setdefault("armies", {})
        riots = army_data.setdefault("riots", [])

        current_army = armies.get(user_id, 0)
        is_riot = user_id in riots

        # 持ち時間
        now = time.time()
        user_time = target_user.get("time", now)
        available_seconds = max(0, int(now - user_time))
        available_seconds = min(86400, available_seconds) # 最大24時間

        ret_msg = ""

        # 1. 兵士雇用
        if mode == "plus":
            price = get_army_price(system_data)
            dignity = target_user.get("dignity", 0)
            limit = dignity * 1000 - current_army

            if limit <= 0:
                error("これ以上兵士を雇えません。(上限に達しています)")

            usetime = 60 * 40 # 40分
            if available_seconds < usetime:
                error(f"持ち時間が足りません。(必要: 40分、現在: {format_hms(available_seconds)})")

            # 数量取得
            num = check_count(FORM.get("cnt1"), FORM.get("cnt2"), 0, limit)
            if num <= 0:
                error("雇用する兵士の数量を正しく指定してください。")

            # 資金チェックと最大雇用数調整
            money_max = target_user.get("money", 0) // price
            if money_max < num:
                num = money_max
            if num <= 0:
                error("資金が足りません。")

            # トランザクション適用
            armies[user_id] = current_army + num
            target_user["money"] = target_user.get("money", 0) - (num * price)
            target_user["time"] = user_time + usetime

            # 保存
            save_user_full(username, target_user)
            save_army_data(army_data)

            # ログ記録
            ret_msg = f"兵士駐屯所にてドワーフ兵士を{num}人@{price}円(計{num * price}円)にて雇いました。/{format_hms(usetime)}消費"
            push_log(0, target_user["id"], ret_msg)

        # 2. 兵士解雇
        elif mode == "fire":
            if current_army <= 0:
                error("解雇する兵士がいません。")

            usetime = 60 * 10 # 10分
            if available_seconds < usetime:
                error(f"持ち時間が足りません。(必要: 10分、現在: {format_hms(available_seconds)})")

            num = check_count(FORM.get("cnt1"), FORM.get("cnt2"), 0, current_army)
            if num <= 0:
                error("解雇する兵士の数量を正しく指定してください。")

            # トランザクション適用
            armies[user_id] = current_army - num
            if armies[user_id] <= 0:
                if user_id in armies:
                    del armies[user_id]
            target_user["time"] = user_time + usetime

            # 保存
            save_user_full(username, target_user)
            save_army_data(army_data)

            # ログ記録
            ret_msg = f"ドワーフ兵士を{num}人解雇しました。/{format_hms(usetime)}消費"
            push_log(0, target_user["id"], ret_msg)

        # 3. 武装蜂起 (反乱開始)
        elif mode == "rebelon":
            is_leader = system_data.get("state", {}).get("leader") == target_user.get("id")
            if is_leader:
                error("領主自身が武装蜂起することはできません。")

            event = system_data.get("event", {})
            rebel_limit = event.get("rebel", 0)
            try:
                rebel_limit = float(rebel_limit)
            except (ValueError, TypeError):
                rebel_limit = 0.0

            if now < rebel_limit:
                error("すでに反乱軍イベントが始まっています。")

            if FORM.get("cmd") != "rebel":
                error("反乱を開始するには rebel と入力してください。")

            if current_army < 2500:
                error("反乱を起こすには最低 2500 人の兵士が必要です。")

            usetime = 60 * 30 # 30分
            if available_seconds < usetime:
                error(f"持ち時間が足りません。(必要: 30分、現在: {format_hms(available_seconds)})")

            # 反乱状態の更新
            system_data.setdefault("event", {})["rebel"] = int(now + 86400 * 3) # 3日間
            if user_id not in riots:
                riots.append(user_id)

            # 治安の減衰 (5000 より大きければ 90% に)
            state = system_data.setdefault("state", {})
            safety = state.get("safety", 5000)
            if safety > 5000:
                state["safety"] = int(safety * 9 / 10)

            # トランザクション適用
            target_user["time"] = user_time + usetime

            # 保存
            save_system_data(system_data)
            save_user_full(username, target_user)
            save_army_data(army_data)

            # ログ記録
            push_log(2, 0, f"【警告】{target_user.get('shopname')}の指揮でドワーフ兵士が武装蜂起。反乱が始まりました！")
            ret_msg = f"ドワーフ兵士が武装蜂起。反乱が始まりました！/{format_hms(usetime)}消費"

        # 4. 反乱加勢
        elif mode == "rside":
            event = system_data.get("event", {})
            rebel_limit = event.get("rebel", 0)
            try:
                rebel_limit = float(rebel_limit)
            except (ValueError, TypeError):
                rebel_limit = 0.0

            if now >= rebel_limit:
                error("現在、反乱軍イベントは発生していません。")

            if user_id in riots:
                error("すでに反乱軍に加勢しています。")

            if FORM.get("cmd") != "rebel":
                error("反乱に呼応するには rebel と入力してください。")

            usetime = 60 * 20 # 20分
            if available_seconds < usetime:
                error(f"持ち時間が足りません。(必要: 20分、現在: {format_hms(available_seconds)})")

            # トランザクション適用
            riots.append(user_id)
            target_user["time"] = user_time + usetime

            # 保存
            save_user_full(username, target_user)
            save_army_data(army_data)

            # ログ記録
            push_log(3, 0, f"【治安】{target_user.get('shopname')}が反乱に呼応し，参戦しました！")
            ret_msg = f"反乱に呼応し，参戦しました！/{format_hms(usetime)}消費"

        # 5. 護衛協力 (領主に加勢)
        elif mode == "lside":
            event = system_data.get("event", {})
            rebel_limit = event.get("rebel", 0)
            try:
                rebel_limit = float(rebel_limit)
            except (ValueError, TypeError):
                rebel_limit = 0.0

            if now >= rebel_limit:
                error("現在、反乱軍イベントは発生していません。")

            if user_id in riots:
                error("すでに反乱軍に加勢しているため、領主の味方をすることはできません。")

            if current_army <= 0:
                error("派遣できる兵士がいません。")

            usetime = 60 * 20 # 20分
            if available_seconds < usetime:
                error(f"持ち時間が足りません。(必要: 20分、現在: {format_hms(available_seconds)})")

            # 状態更新
            state = system_data.setdefault("state", {})
            is_leader = state.get("leader") == target_user.get("id")

            if is_leader:
                state["army"] = state.get("army", 0) + current_army
            else:
                state["robina"] = state.get("robina", 0) + current_army
                push_log(3, 0, f"【治安】{target_user.get('shopname')}は領主に味方し，義勇兵を派遣しました。")

            # 傭兵を全数派遣
            if user_id in armies:
                del armies[user_id]
            target_user["time"] = user_time + usetime

            # 保存
            save_system_data(system_data)
            save_user_full(username, target_user)
            save_army_data(army_data)

            # ログ記録
            ret_msg = f"兵士を領主の護衛軍に派遣しました。/{format_hms(usetime)}消費"

        else:
            error("無効なアクションです。")

    finally:
        lock.unlock()

    # 完了画面のレンダリング
    context = {
        "title": "傭兵所処理完了",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "ret_msg": ret_msg
    }
    print_html("army_success.html", context, cookies_to_set)
