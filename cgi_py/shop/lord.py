import os
import sys
import time
from sub_def.file_ops import load_system_data, save_system_data, load_users_index, load_user_full, save_user_full
from sub_def.utils import print_html, error, redirect, parse_time_or_number

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_tax_message(per: int) -> str:
    """
    税率のビジュアルバーメッセージを生成
    """
    # 簡易表示用
    return f"{per}%"

def get_army_message(rank: int, mode: str) -> str:
    """
    兵力のビジュアルバーメッセージを生成
    """
    return f"{rank}人"

def lord_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    領主邸表示 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    system_data = load_system_data()
    users_index = load_users_index()
    state = system_data.get("state", {})
    leader_id = state.get("leader", "")

    # 領主情報
    leader_user = None
    if leader_id:
        for u in users_index:
            if u.get("id") == leader_id:
                leader_user = load_user_full(u.get("name"), users_index)
                break

    # 免税・倍税店舗のリストアップ
    free_shops = []
    double_shops = []
    for u in users_index:
        tax_m = u.get("taxmode", 0)
        if tax_m == 1:
            free_shops.append(u.get("shopname", "無名店舗"))
        elif tax_m == 2:
            double_shops.append(u.get("shopname", "無名店舗"))

    # 内政方針
    taxrate = int(system_data.get("taxrate", 20))
    army = state.get("army", 0)
    armycost = 200 - int(state.get("safety", 5000) / 100)
    
    purpose = "内政重視"
    if taxrate < 20:
        purpose = "人民解放"
    elif army * armycost * 2 > (state.get("devem", 0) + state.get("safem", 0)):
        purpose = "軍事重視"

    # 人口の増減傾向
    develop = state.get("develop", 5000)
    safety = state.get("safety", 5000)
    user_count = len(users_index)
    
    people_ud = (24000 * user_count) + 100000 + (develop * 30) + (safety * 20)
    curr_people = system_data.get("people", 500000)
    
    updown = "(↑発展)"
    if curr_people > people_ud + 10000:
        updown = "(↓衰退)"
    elif curr_people > people_ud - 10000:
        updown = "(→停滞)"

    # 反乱イベント処理
    rebel_limit = system_data.get("event", {}).get("rebel", 0)
    try:
        rebel_limit = float(rebel_limit)
    except (ValueError, TypeError):
        rebel_limit = 0.0

    event_rebel = time.time() < rebel_limit

    rebel_army = 0
    rebel_leader_name = "バルハラ"
    rebel_leader_shopname = "反乱軍総司令部"
    rebel_leader_job = "反乱軍ボス"
    rebel_leader_comment = "領主の圧政など我らが許さんぞ！バルハラの名において打倒する！"
    rebel_leader_icon = "bal"

    if event_rebel:
        # data/army.json をロード
        from sub_def.file_ops import load_data_atomically
        army_json = os.path.join(PROJECT_ROOT, "data", "army.json")
        army_lock = os.path.join(PROJECT_ROOT, "data", "locks", "army_lock")
        army_data = load_data_atomically(army_json, army_lock)
        
        riots = []
        armies = {}
        if army_data:
            riots = army_data.get("riots", [])
            armies = army_data.get("armies", {})
            
        # 反乱軍基本兵力 (robinb)
        rebel_army = state.get("robinb", 0)
        
        # 加勢しているプレイヤーの兵力を集計
        max_rebel_player_army = -1
        rebel_player_leader = None
        
        for r_user_id in riots:
            for u in users_index:
                if u.get("id") == r_user_id:
                    u_army = armies.get(str(r_user_id), 0)
                    rebel_army += u_army
                    
                    if u_army > max_rebel_player_army:
                        max_rebel_player_army = u_army
                        rebel_player_leader = u
                    break
        
        if rebel_player_leader and max_rebel_player_army > state.get("robinb", 0):
            lead_detail = load_user_full(rebel_player_leader.get("name"), users_index)
            if lead_detail:
                rebel_leader_name = lead_detail.get("name")
                rebel_leader_shopname = lead_detail.get("shopname")
                rebel_leader_job = lead_detail.get("job")
                rebel_leader_comment = lead_detail.get("comment")
                rebel_leader_icon = lead_detail.get("icon", 1)

    context = {
        "title": "領主邸",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "leader_name": leader_user.get("name") if leader_user else "バルバロス",
        "leader_job": leader_user.get("job") if leader_user else "山賊",
        "leader_shopname": leader_user.get("shopname") if leader_user else "バルバロス団",
        "leader_comment": leader_user.get("comment") if leader_user else "この街はオレの物だ。ぐわっはっは！",
        "leader_icon": leader_user.get("icon") if leader_user else "bal",
        "people": curr_people,
        "updown": updown,
        "purpose": purpose,
        "state_money": state.get("money", 0),
        "taxrate": taxrate,
        "taxrate_msg": get_tax_message(taxrate),
        "state_in": state.get("in", 0),
        "state_out": state.get("out", 0),
        "develop": develop,
        "devem": state.get("devem", 0),
        "safety": safety,
        "safem": state.get("safem", 0),
        "free_shops": "， ".join(free_shops) if free_shops else "なし",
        "double_shops": "， ".join(double_shops) if double_shops else "なし",
        "total_army": army + state.get("robina", 0),
        "army_regular": army,
        "army_yugi": state.get("robina", 0),
        "army_cost_total": army * armycost,
        "army_cost_unit": armycost,
        "event_rebel": event_rebel,
        "rebel_army": rebel_army,
        "rebel_leader_name": rebel_leader_name,
        "rebel_leader_shopname": rebel_leader_shopname,
        "rebel_leader_job": rebel_leader_job,
        "rebel_leader_comment": rebel_leader_comment,
        "rebel_leader_icon": rebel_leader_icon,
        "is_leader": leader_id != "" and leader_id == target_user.get("id"),
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("lord_view.html", context, cookies_to_set)

def lord_form_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    領主専用施政画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    system_data = load_system_data()
    state = system_data.get("state", {})
    leader_id = state.get("leader", "")

    if not leader_id or leader_id != target_user.get("id"):
        error("政治を行えるのは領主のみです。")

    users_index = load_users_index()
    shop_options = []
    taxsum = 0
    for u in users_index:
        shop_options.append({
            "id": u.get("id"),
            "shopname": u.get("shopname", "無名店舗")
        })
        taxsum += u.get("taxtoday", 0)

    # 簡易日割り計算
    now = time.time()
    lasttime = system_data.get("lasttime", now)
    one_day = 3600 * 36
    rev_time = (now - lasttime) % one_day
    if rev_time <= 0:
        rev_time = 1
    
    tax_estimate = int(taxsum * one_day / rev_time / 10000) * 10000

    # 兵力・最大雇用数
    army = state.get("army", 0)
    armycost = 200 - int(state.get("safety", 5000) / 100)
    max_hire = state.get("money", 0) // 1200

    # 雇用・解雇のセレクトボックス用選択肢
    hire_candidates = [1000, 5000, 10000, 20000]
    hire_options = [c for c in hire_candidates if c <= max_hire]
    if max_hire > 0 and max_hire not in hire_options:
        hire_options.append(max_hire)
    hire_options.sort()

    del_options = [c for c in hire_candidates if c <= army]
    if army > 0 and army not in del_options:
        del_options.append(army)
    del_options.sort()

    context = {
        "title": "政務室",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "state_money": state.get("money", 0),
        "taxrate": int(system_data.get("taxrate", 20)),
        "devem": state.get("devem", 0),
        "safem": state.get("safem", 0),
        "tax_estimate": tax_estimate,
        "shop_options": shop_options,
        "total_army": army + state.get("robina", 0),
        "army_regular": army,
        "army_yugi": state.get("robina", 0),
        "army_cost_total": army * armycost,
        "army_cost_unit": armycost,
        "hire_options": hire_options,
        "del_options": del_options,
        "can_expose": (state.get("money", 0) >= 1000000) and (army >= 2000),
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("lord_form.html", context, cookies_to_set)

def lord_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    領主施政アクション処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action_mode = FORM.get("mode")
    if not action_mode:
        error("アクションが指定されていません。")

    # ロック取得してデータ更新
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR, SYSTEM_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    sys_lock = exLock(SYSTEM_LOCK_DIR)
    
    if not lock.lock() or not sys_lock.lock():
        sys_lock.unlock()
        lock.unlock()
        error("排他ロックの取得に失敗しました。")

    msg = ""

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise ValueError("ユーザーデータが見つかりません。")

        system_data = load_system_data()
        state = system_data.get("state", {})
        leader_id = state.get("leader", "")

        if not leader_id or leader_id != target_user.get("id"):
            raise ValueError("政治を行えるのは領主のみです。")

        # 反乱チェック (rebel)
        event_rebel = system_data.get("event", {}).get("rebel") == "1"

        if action_mode == "inside":
            # 内政設定の変更
            taxrate_str = FORM.get("taxrate", "20").strip()
            devem_str = FORM.get("devem", "0").strip()
            safem_str = FORM.get("safem", "0").strip()

            if not taxrate_str.isdigit() or not devem_str.isdigit() or not safem_str.isdigit():
                raise ValueError("設定値には半角数字を入力してください。")

            taxrate = int(taxrate_str)
            devem = int(devem_str)
            safem = int(safem_str)

            if taxrate < 0 or taxrate > 40:
                raise ValueError("税率は 0% から 40% の範囲で指定してください。")
            if devem > 10000000 or safem > 10000000:
                raise ValueError("開拓対策費および治安対策費は 10,000,000円 以下で指定してください。")

            system_data["taxrate"] = taxrate
            state["devem"] = devem
            state["safem"] = safem
            msg = "街の内政方針（税率、開拓・治安対策費）を変更しました。"

        elif action_mode == "outside":
            # 兵力増強 (雇用)
            if event_rebel:
                raise ValueError("反乱中のため護衛軍の新規雇用はできません。")

            cnt1 = int(FORM.get("cnt1", "0"))
            cnt2_str = FORM.get("cnt2", "").strip()
            cnt2 = int(cnt2_str) if cnt2_str.isdigit() else 0
            count = cnt2 if cnt2 > 0 else cnt1

            if count <= 0:
                raise ValueError("雇用人数を正しく指定してください。")

            cost = count * 1200
            if state.get("money", 0) < cost:
                raise ValueError("街の資金が不足しています。")

            state["money"] -= cost
            state["army"] = state.get("army", 0) + count
            msg = f"護衛軍を {count}人 雇用しました（費用: {cost}円）。"

        elif action_mode == "outdel":
            # 兵力削減 (解雇)
            if event_rebel:
                raise ValueError("反乱中のため護衛軍の削減はできません。")

            cnt1 = int(FORM.get("cnt1", "0"))
            cnt2_str = FORM.get("cnt2", "").strip()
            cnt2 = int(cnt2_str) if cnt2_str.isdigit() else 0
            count = cnt2 if cnt2 > 0 else cnt1

            army = state.get("army", 0)
            if count <= 0 or count > army:
                raise ValueError("削減人数を正しく指定してください。")

            state["army"] = army - count
            msg = f"護衛軍を {count}人 解雇しました。"

        elif action_mode == "taxside":
            # 個別店舗税率設定 (賞罰)
            tg_id_str = FORM.get("tg")
            md = FORM.get("md", "normal") # free, double, normal

            if not tg_id_str or not tg_id_str.isdigit():
                raise ValueError("対象の店舗が選択されていません。")

            tg_id = int(tg_id_str)
            users_index = load_users_index()
            target_shop = None
            for u in users_index:
                if u.get("id") == tg_id:
                    target_shop = u
                    break

            if not target_shop:
                raise ValueError("指定された店舗が存在しません。")

            target_shop_name = target_shop.get("name")
            target_shop_full = load_user_full(target_shop_name, users_index)

            if md == "free":
                target_shop_full["taxmode"] = 1
                msg = f"「{target_shop_full.get('shopname')}」の税率を 免除 に設定しました。"
            elif md == "double":
                target_shop_full["taxmode"] = 2
                msg = f"「{target_shop_full.get('shopname')}」の税率を 2倍 に設定しました。"
            else:
                target_shop_full["taxmode"] = 0
                msg = f"「{target_shop_full.get('shopname')}」の税率を 通常 に戻しました。"

            save_user_full(target_shop_name, target_shop_full)

        elif action_mode == "treset":
            # 全店の個別税率設定リセット
            users_index = load_users_index()
            for u in users_index:
                u_name = u.get("name")
                u_full = load_user_full(u_name, users_index)
                if u_full and u_full.get("taxmode", 0) != 0:
                    u_full["taxmode"] = 0
                    save_user_full(u_name, u_full)

            msg = "すべての店舗の個別税率設定（免税・倍税）をリセットし、通常に戻しました。"

        elif action_mode == "expose":
            # 店舗取り締まり
            if event_rebel:
                raise ValueError("反乱中のため店舗の取り締まりはできません。")

            tg_id_str = FORM.get("tg")
            if not tg_id_str or not tg_id_str.isdigit():
                raise ValueError("取り締まり対象の店舗が選択されていません。")

            tg_id = int(tg_id_str)
            if state.get("money", 0) < 1000000:
                raise ValueError("取り締まりに必要な費用（1,000,000円）が街資金に不足しています。")

            army = state.get("army", 0)
            if army < 2000:
                raise ValueError("取り締まりを実行するには正規護衛軍が 2000人以上 必要です。")

            users_index = load_users_index()
            target_shop = None
            for u in users_index:
                if u.get("id") == tg_id:
                    target_shop = u
                    break

            if not target_shop:
                raise ValueError("指定された店舗が存在しません。")

            target_shop_name = target_shop.get("name")
            target_shop_full = load_user_full(target_shop_name, users_index)

            if target_shop_full.get("rank", 0) < 2000:
                raise ValueError("指定された店舗の人気度が低く、取り締まりの意味がありません（人気度 20%以上必要）。")

            # 処理実行: 街資金 -1,000,000円、対象店人気度 /10、治安 +500 (最大10000)
            state["money"] -= 1000000
            target_shop_full["rank"] = int(target_shop_full.get("rank", 0) / 10)
            state["safety"] = min(10000, state.get("safety", 5000) + 500)

            save_user_full(target_shop_name, target_shop_full)
            msg = f"「{target_shop_full.get('shopname')}」に対して軍隊による取り締まりを実施しました。<br>（街治安が向上し、対象店舗の人気度が10分の1になりました。）"

        # 保存
        system_data["state"] = state
        save_system_data(system_data)

    except Exception as e:
        error(f"政務処理に失敗しました: {e}")
    finally:
        sys_lock.unlock()
        lock.unlock()

    context = {
        "title": "政務完了",
        "username": username,
        "message": msg
    }
    print_html("lord_success.html", context, cookies_to_set)
