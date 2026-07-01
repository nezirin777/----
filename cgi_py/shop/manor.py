import os
import sys
import time
import random
from sub_def.file_ops import load_system_data, save_system_data, load_users_index, load_user_full, save_user_full, push_log
from sub_def.utils import print_html, error, redirect, parse_time_or_number

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# inc-manor.cgi からの公式作物設定
MANOR_RECIPES = [
    {
        "index": 0,
        "seed_name": "エミナの種",
        "seed_img": "manor0",
        "ripe_name": "熟したエミナ",
        "ripe_img": "manor0r",
        "item_id": 13,          # 資金調達の方法
        "req_count": 50
    },
    {
        "index": 1,
        "seed_name": "コルコニの種",
        "seed_img": "manor1",
        "ripe_name": "熟したコルコニ",
        "ripe_img": "manor1r",
        "item_id": 11,          # 宝くじ
        "req_count": 100
    },
    {
        "index": 2,
        "seed_name": "キナの種",
        "seed_img": "manor2",
        "ripe_name": "熟したキナ",
        "ripe_img": "manor2r",
        "item_id": 10,          # 本執筆キット
        "req_count": 500
    }
]

def check_and_update_ripe(target_user: dict, now: int) -> bool:
    """
    作物の時間経過による成熟度判定とデータ更新
    成熟完了した物があれば True を返し、データの保存が必要であることを示す。
    """
    seed_data = target_user.get("seed", {})
    updated = False
    
    for i in range(len(MANOR_RECIPES)):
        base_key = f"base{i}"
        time_key = f"time{i}"
        ripe_key = f"ripe{i}"
        
        base_qty = seed_data.get(base_key, 0)
        target_time = seed_data.get(time_key, 0)
        
        if base_qty > 0 and target_time > 0 and now >= target_time:
            # 成熟
            current_ripe = seed_data.get(ripe_key, 0)
            seed_data[ripe_key] = current_ripe + base_qty
            
            # 未成熟データを削除
            if base_key in seed_data:
                del seed_data[base_key]
            if time_key in seed_data:
                del seed_data[time_key]
                
            updated = True
            
    if updated:
        target_user["seed"] = seed_data
    return updated

def get_manor_lord_settings(leader_user: dict) -> dict:
    """
    領主データの _lord 辞書を取得。領主がいない場合はダミーのNPC設定を返す。
    """
    if leader_user:
        lord_settings = leader_user.get("_lord")
        if not lord_settings:
            # 初期化
            lord_settings = {}
            for i in range(len(MANOR_RECIPES)):
                lord_settings[f"count{i}"] = 0  # 販売在庫 0
                lord_settings[f"price{i}"] = 1000 # 販売価格 1000
                lord_settings[f"cost{i}"] = 5000  # 買取価格 5000
                lord_settings[f"stock{i}"] = 0   # 買取在庫 0
            leader_user["_lord"] = lord_settings
        return lord_settings
    else:
        # 領主がいない (バルバロス) のデフォルト
        # 基本的にNPCの場合は種を買えないため、在庫は 0
        lord_settings = {}
        for i in range(len(MANOR_RECIPES)):
            lord_settings[f"count{i}"] = 0
            lord_settings[f"price{i}"] = 1000
            lord_settings[f"cost{i}"] = 5000
            lord_settings[f"stock{i}"] = 0
        return lord_settings

def manor_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    荘園状況・収穫物売却画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    now = int(time.time())
    
    # 1. 成熟度判定とアトミック更新
    if check_and_update_ripe(target_user, now):
        from exLock import exLock
        from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
        lock = exLock(USERS_DETAIL_LOCK_DIR)
        if lock.lock():
            try:
                save_user_full(username, target_user)
            finally:
                lock.unlock()

    # 領主情報
    system_data = load_system_data()
    users_index = load_users_index()
    state = system_data.get("state", {})
    leader_id = state.get("leader", "")

    leader_user = None
    if leader_id:
        for u in users_index:
            if u.get("id") == leader_id:
                leader_user = load_user_full(u.get("name"), users_index)
                break

    lord_settings = get_manor_lord_settings(leader_user)
    
    # 荘園の作物表示用データ組み立て
    manor_list = []
    seed_data = target_user.get("seed", {})
    ripeflag = False

    for r in MANOR_RECIPES:
        i = r["index"]
        c_seed = lord_settings.get(f"count{i}", 0)
        price = lord_settings.get(f"price{i}", 1000)
        cost = lord_settings.get(f"cost{i}", 5000)
        
        base_qty = seed_data.get(f"base{i}", 0)
        ripe_qty = seed_data.get(f"ripe{i}", 0)
        if ripe_qty > 0:
            ripeflag = True

        manor_list.append({
            "index": i,
            "seed_name": r["seed_name"],
            "seed_img": r["seed_img"],
            "ripe_name": r["ripe_name"],
            "ripe_img": r["ripe_img"],
            "lord_stock": c_seed,
            "price": price,
            "cost": cost,
            "user_base": base_qty,
            "user_ripe": ripe_qty,
        })

    context = {
        "title": "荘園",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "leader_name": leader_user.get("name") if leader_user else "バルバロス",
        "leader_shopname": leader_user.get("shopname") if leader_user else "バルバロス団",
        "leader_comment": leader_user.get("comment") if leader_user else "荘園？ んなもん知るか。ぐわっはっは！",
        "leader_icon": leader_user.get("icon") if leader_user else "bal",
        "manor_list": manor_list,
        "ripeflag": ripeflag,
        "has_leader": leader_user is not None,
        "is_leader": leader_id != "" and leader_id == target_user.get("id"),
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("manor_view.html", context, cookies_to_set)

def get_item_limit(item_info: dict) -> int:
    limit_val = item_info.get("limit", 20)
    if isinstance(limit_val, str):
        if "/" in limit_val:
            limit_val = limit_val.split("/")[0]
        try:
            return int(limit_val.strip())
        except ValueError:
            return 20
    elif isinstance(limit_val, (int, float)):
        return int(limit_val)
    return 20

def manor_form_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    領主専用荘園管理画面 (GET/POST)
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
        error("荘園管理を行えるのは領主のみです。")

    # POST アクション処理 (inside/outside)
    mode = FORM.get("mode")
    if mode in ("inside", "outside"):
        # ロック取得
        from exLock import exLock
        from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
        lock = exLock(USERS_DETAIL_LOCK_DIR)
        if not lock.lock():
            error("排他ロックの取得に失敗しました。")

        msg = ""
        try:
            # 領主の再ロード
            target_user = load_user_full(username)
            lord_settings = get_manor_lord_settings(target_user)

            if mode == "inside":
                # 設定更新
                for idx in range(len(MANOR_RECIPES)):
                    count_val = int(parse_time_or_number(FORM.get(f"count{idx}", "0")))
                    price_val = int(parse_time_or_number(FORM.get(f"price{idx}", "1000")))
                    cost_val = int(parse_time_or_number(FORM.get(f"cost{idx}", "5000")))

                    # バリデーション
                    count_val = max(0, min(1000, count_val))
                    price_val = max(1000, min(10000, price_val))
                    cost_val = max(5000, min(40000, cost_val))

                    lord_settings[f"count{idx}"] = count_val
                    lord_settings[f"price{idx}"] = price_val
                    lord_settings[f"cost{idx}"] = cost_val

                target_user["_lord"] = lord_settings
                save_user_full(username, target_user)
                msg = "荘園設定（種の販売在庫、種の価格、買取価格）を更新しました。"

            elif mode == "outside":
                # 産物生成
                from sub_def.item_data import get_item_by_id
                generated_msgs = []
                updated = False

                for r in MANOR_RECIPES:
                    idx = r["index"]
                    req_qty = r["req_count"]
                    item_id = r["item_id"]
                    
                    stock = lord_settings.get(f"stock{idx}", 0)
                    if req_qty > 0 and stock >= req_qty:
                        num = stock // req_qty
                        item_info = get_item_by_id(item_id)
                        if item_info:
                            user_items = target_user.get("item", [])
                            # 倉庫枠拡張
                            while len(user_items) < item_id:
                                user_items.append(0)
                            
                            curr_qty = user_items[item_id - 1]
                            limit = get_item_limit(item_info)
                            
                            # 生成可能数
                            actual_gen = min(num, limit - curr_qty)
                            if actual_gen > 0:
                                user_items[item_id - 1] += actual_gen
                                lord_settings[f"stock{idx}"] -= actual_gen * req_qty
                                target_user["item"] = user_items
                                updated = True
                                generated_msgs.append(f"「{item_info.get('name')}」を {actual_gen}{item_info.get('scale', '個')} 生成しました。")
                            else:
                                generated_msgs.append(f"「{item_info.get('name')}」の倉庫上限に達しているため生成できませんでした。")

                if updated:
                    target_user["_lord"] = lord_settings
                    save_user_full(username, target_user)
                    msg = "<br>".join(generated_msgs)
                else:
                    msg = "生成可能な産物がありませんでした（在庫不足、または倉庫上限）。"

        except Exception as e:
            error(f"荘園管理処理に失敗しました: {e}")
        finally:
            lock.unlock()

        context = {
            "title": "管理完了",
            "username": username,
            "message": msg
        }
        print_html("manor_success.html", context, cookies_to_set)
        return

    # 通常の GET 表示
    lord_settings = get_manor_lord_settings(target_user)
    
    # 各作物の設定状況
    from sub_def.item_data import get_item_by_id
    manor_list = []
    
    for r in MANOR_RECIPES:
        i = r["index"]
        item_info = get_item_by_id(r["item_id"])
        item_name = item_info.get("name", "謎のアイテム") if item_info else "謎のアイテム"

        manor_list.append({
            "index": i,
            "seed_name": r["seed_name"],
            "seed_img": r["seed_img"],
            "ripe_name": r["ripe_name"],
            "ripe_img": r["ripe_img"],
            "count": lord_settings.get(f"count{i}", 0),
            "price": lord_settings.get(f"price{i}", 1000),
            "cost": lord_settings.get(f"cost{i}", 5000),
            "stock": lord_settings.get(f"stock{i}", 0),
            "req_count": r["req_count"],
            "item_name": item_name
        })

    # 税収見込みなどの計算
    users_index = load_users_index()
    taxsum = 0
    for u in users_index:
        taxsum += u.get("taxtoday", 0)

    now = time.time()
    lasttime = system_data.get("lasttime", now)
    one_day = 3600 * 36
    rev_time = (now - lasttime) % one_day
    if rev_time <= 0:
        rev_time = 1
    
    tax_estimate = int(taxsum * one_day / rev_time / 10000) * 10000

    context = {
        "title": "荘園管理室",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "state_money": state.get("money", 0),
        "tax_estimate": tax_estimate,
        "state_in": state.get("in", 0),
        "state_out": state.get("out", 0),
        "manor_list": manor_list,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("manor_form.html", context, cookies_to_set)

def manor_seed_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    種購入数量入力画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    buy_idx_str = FORM.get("buy")
    if not buy_idx_str or not buy_idx_str.isdigit():
        error("種が指定されていません。")

    buy_idx = int(buy_idx_str)
    if buy_idx < 0 or buy_idx >= len(MANOR_RECIPES):
        error("無効な種が指定されました。")

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    system_data = load_system_data()
    users_index = load_users_index()
    state = system_data.get("state", {})
    leader_id = state.get("leader", "")

    leader_user = None
    if leader_id:
        for u in users_index:
            if u.get("id") == leader_id:
                leader_user = load_user_full(u.get("name"), users_index)
                break

    if not leader_user:
        error("現在領主が不在のため、種を購入できません。")

    lord_settings = get_manor_lord_settings(leader_user)
    
    # 選択された種の情報
    r = MANOR_RECIPES[buy_idx]
    c_seed = lord_settings.get(f"count{buy_idx}", 0)
    price = lord_settings.get(f"price{buy_idx}", 1000)

    if c_seed <= 0:
        error("その種は現在売り切れです。")

    # ユーザー所持制限のチェック
    seed_data = target_user.get("seed", {})
    tlimit = 20
    # 現在の未成熟種 (base0 + base1 + base2) の合計
    current_seeds = sum(seed_data.get(f"base{idx}", 0) for idx in range(len(MANOR_RECIPES)))
    max_buyable = min(c_seed, tlimit - current_seeds)
    max_buyable = min(max_buyable, target_user.get("money", 0) // price)

    if max_buyable <= 0:
        if current_seeds >= tlimit:
            error(f"同時に所有できる種は最大 {tlimit}個 までです。現在満杯です。")
        else:
            error("資金が不足しているか、種の販売在庫がありません。")

    context = {
        "title": "種購入確認",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "seed_idx": buy_idx,
        "seed_name": r["seed_name"],
        "seed_img": r["seed_img"],
        "lord_stock": c_seed,
        "price": price,
        "max_buyable": max_buyable,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("manor_seed.html", context, cookies_to_set)

def manor_buy_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    種購入実行処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    buy_idx_str = FORM.get("buy")
    cnt_str = FORM.get("count", "0").strip()

    if not buy_idx_str or not buy_idx_str.isdigit() or not cnt_str.isdigit():
        error("パラメータが不足または無効です。")

    buy_idx = int(buy_idx_str)
    count = int(cnt_str)

    if buy_idx < 0 or buy_idx >= len(MANOR_RECIPES):
        error("無効な種が指定されました。")

    if count <= 0:
        error("購入個数は1個以上を指定してください。")

    # ロック取得してデータ更新
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    if not lock.lock():
        error("排他ロックの取得に失敗しました。")

    msg = ""

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise ValueError("ユーザーデータが見つかりません。")

        system_data = load_system_data()
        users_index = load_users_index()
        state = system_data.get("state", {})
        leader_id = state.get("leader", "")

        leader_user = None
        if leader_id:
            for u in users_index:
                if u.get("id") == leader_id:
                    leader_user = load_user_full(u.get("name"), users_index)
                    break

        if not leader_user:
            raise ValueError("現在領主が不在のため、種を購入できません。")

        lord_settings = get_manor_lord_settings(leader_user)
        
        # 在庫と価格確認
        c_seed = lord_settings.get(f"count{buy_idx}", 0)
        price = lord_settings.get(f"price{buy_idx}", 1000)

        if count > c_seed:
            raise ValueError("販売在庫が不足しています。")

        cost = count * price
        if target_user.get("money", 0) < cost:
            raise ValueError("手元資金が不足しています。")

        # 同時所持数チェック (tlimit = 20)
        seed_data = target_user.get("seed", {})
        current_seeds = sum(seed_data.get(f"base{idx}", 0) for idx in range(len(MANOR_RECIPES)))
        if current_seeds + count > 20:
            raise ValueError(f"同時に所有できる種は最大 20個 までです（現在: {current_seeds}個）。")

        # 処理実行: 資金減算、領主在庫減算、成熟完了時間の計算
        target_user["money"] -= cost
        lord_settings[f"count{buy_idx}"] -= count

        # 種が熟す時間: 24時間〜36時間 (テスト時はテストコード側で time0 を上書きパッチできる)
        # 86400 + random.randint(0, 43200)
        ripetime = 86400 + random.randint(0, 43200)
        now = int(time.time())
        target_time = now + ripetime

        seed_data[f"base{buy_idx}"] = seed_data.get(f"base{buy_idx}", 0) + count
        seed_data[f"time{buy_idx}"] = target_time
        target_user["seed"] = seed_data

        # 保存
        if leader_user.get("name").lower() == username.lower():
            target_user["_lord"] = lord_settings
            save_user_full(username, target_user)
        else:
            leader_user["_lord"] = lord_settings
            save_user_full(leader_user.get("name"), leader_user)
            save_user_full(username, target_user)

        r = MANOR_RECIPES[buy_idx]
        msg = f"「{r['seed_name']}」を {count}個 購入しました（費用: {cost}円）。<br>収穫可能になるまで約24〜36時間かかります。"
        push_log(1, target_user.get("id"), f"{target_user.get('shopname')}が荘園で「{r['seed_name']}」を{count}個購入し、栽培を開始しました。")

    except Exception as e:
        error(f"種の購入に失敗しました: {e}")
    finally:
        lock.unlock()

    context = {
        "title": "購入完了",
        "username": username,
        "message": msg
    }
    print_html("manor_success.html", context, cookies_to_set)

def manor_sell_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    成熟した作物を領主に売却する (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    # ロック取得してデータ更新
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR, SYSTEM_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    sys_lock = exLock(SYSTEM_LOCK_DIR)
    
    if not lock.lock() or not sys_lock.lock():
        sys_lock.unlock()
        lock.unlock()
        error("排他ロックの取得に失敗しました。")

    msgs = []

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise ValueError("ユーザーデータが見つかりません。")

        system_data = load_system_data()
        users_index = load_users_index()
        state = system_data.get("state", {})
        leader_id = state.get("leader", "")

        leader_user = None
        if leader_id:
            for u in users_index:
                if u.get("id") == leader_id:
                    leader_user = load_user_full(u.get("name"), users_index)
                    break

        if not leader_user:
            raise ValueError("領主が不在のため、荘園制度が機能していません（売却不可）。")

        lord_settings = get_manor_lord_settings(leader_user)
        seed_data = target_user.get("seed", {})

        # 各作物の売却処理
        total_payment = 0
        total_qty = 0
        
        for r in MANOR_RECIPES:
            i = r["index"]
            ripe_qty = seed_data.get(f"ripe{i}", 0)
            if ripe_qty > 0:
                price = lord_settings.get(f"cost{i}", 5000)
                payment = ripe_qty * price
                
                total_payment += payment
                total_qty += ripe_qty
                
                # 領主の買取数に加算
                lord_settings[f"stock{i}"] = lord_settings.get(f"stock{i}", 0) + ripe_qty
                
                # ユーザーの成熟作物をゼロに
                del seed_data[f"ripe{i}"]
                
                msgs.append(f"「{r['ripe_name']}」を {ripe_qty}個売却 (@{price}円、計: {payment}円)")

        if total_qty <= 0:
            raise ValueError("売却できる成熟した作物がありません。")

        # 街資金からの消費と街発展度向上
        if state.get("money", 0) < total_payment:
            raise ValueError("街の資金が足りないため、領主が買い取れません。")

        target_user["money"] += total_payment
        target_user["saletoday"] = target_user.get("saletoday", 0) + total_payment
        
        state["money"] -= total_payment
        state["out"] = state.get("out", 0) + total_payment
        state["develop"] = min(10000, state.get("develop", 5000) + total_qty)

        target_user["seed"] = seed_data

        # 保存
        if leader_user.get("name").lower() == username.lower():
            target_user["_lord"] = lord_settings
            save_user_full(username, target_user)
        else:
            leader_user["_lord"] = lord_settings
            save_user_full(leader_user.get("name"), leader_user)
            save_user_full(username, target_user)
        
        system_data["state"] = state
        save_system_data(system_data)

        push_log(1, target_user.get("id"), f"{target_user.get('shopname')}が成熟した作物を領主に売却しました（売却額: {total_payment:,}円）。")

    except Exception as e:
        error(f"作物の売却に失敗しました: {e}")
    finally:
        sys_lock.unlock()
        lock.unlock()

    context = {
        "title": "売却完了",
        "username": username,
        "message": "収穫物を領主に買い取ってもらいました。<br>" + "<br>".join(msgs)
    }
    print_html("manor_success.html", context, cookies_to_set)

def manor_form_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    # 領主施政室のアクション (inside または outside)
    pass
