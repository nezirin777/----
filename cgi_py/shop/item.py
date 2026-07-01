import os
import sys
import time
import random
from sub_def.file_ops import load_user_full, save_user_full, load_users_index
from sub_def.item_data import get_item_by_id, get_item_by_name, get_define
from sub_def.utils import print_html, error, redirect, parse_time_or_number

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_item_limit(item_info: dict) -> int:
    """
    アイテムの倉庫内所持上限数を取得する。
    """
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

def parse_percent_to_int(val_str: str) -> int:
    """
    "20%" のような百分率表記を熟練度（最大1000）の数値に変換する。
    """
    return parse_time_or_number(val_str)

def item_detail_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    倉庫内アイテム個別詳細・アクションハブ画面 (GET)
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

    # 合成レシピ一覧（このアイテムを材料または使用アイテムとする@@USE効果）
    recipes = []
    use_effects = item_info.get("use_effects", [])
    for idx, effect in enumerate(use_effects):
        recipes.append({
            "index": idx,
            "name": effect.get("name", "使用効果"),
            "info": effect.get("info", ""),
            "action": effect.get("action", "使用")
        })

    # 陳列可能フラグ
    can_sell = "s" not in item_info.get("flag", "")
    can_trash = "t" not in item_info.get("flag", "")

    context = {
        "title": "アイテム詳細",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "item_id": item_id,
        "name": item_info.get("name", ""),
        "info": item_info.get("info", ""),
        "type": item_info.get("type", ""),
        "price": item_info.get("price", 0),
        "cost": item_info.get("cost", 0),
        "stock": stock,
        "scale": item_info.get("scale", "個"),
        "recipes": recipes,
        "can_sell": can_sell,
        "can_trash": can_trash,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("item_detail.html", context, cookies_to_set)

def item_m_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    合成設定・個数選択画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    item_id_str = FORM.get("item_id")
    recipe_idx_str = FORM.get("recipe_index")

    if not item_id_str or not recipe_idx_str:
        error("パラメータが不足しています。")

    try:
        item_id = int(item_id_str)
        recipe_idx = int(recipe_idx_str)
    except ValueError:
        error("パラメータが不正です。")

    item_info = get_item_by_id(item_id)
    if not item_info or recipe_idx < 0 or recipe_idx >= len(item_info.get("use_effects", [])):
        error("指定されたレシピが見つかりません。")

    recipe = item_info["use_effects"][recipe_idx]

    try:
        target_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。")

    # 必要条件の確認
    user_items = target_user.get("item", [])
    
    # 経営時間の計算（余剰経営時間）
    now = time.time()
    user_time = target_user.get("time", now)
    available_time = max(0, int(now - user_time))

    # 各条件
    req_money = parse_time_or_number(recipe.get("money") or recipe.get("price"))
    req_time = parse_time_or_number(recipe.get("time"))
    req_needexp = parse_percent_to_int(recipe.get("needexp", "0"))
    req_needjob = recipe.get("needjob", "")
    req_needpoint = parse_time_or_number(recipe.get("needpoint"))
    req_needpop = parse_time_or_number(recipe.get("needpop"))

    # 熟練度 (現在の熟練度)
    user_exp_dict = target_user.get("exp") or {}
    curr_exp = user_exp_dict.get(str(item_id), 0) if isinstance(user_exp_dict, dict) else 0

    user_money = target_user.get("money") or 0
    user_point = target_user.get("point") or 0
    user_rank = target_user.get("rank") or 0

    # 条件エラーの収集
    warnings = []
    if req_money > user_money:
        warnings.append(f"手元資金が不足しています（必要: {req_money}円）")
    if req_time > available_time:
        warnings.append(f"経営時間が不足しています（必要: {req_time // 60}分）")
    if curr_exp < req_needexp:
        warnings.append(f"熟練度が不足しています（必要: {req_needexp / 10}%）")
    if req_needjob and target_user.get("job") != req_needjob:
        warnings.append(f"この合成を行うには特定の職業が必要です（必要: {req_needjob}）")
    if req_needpoint > user_point:
        warnings.append(f"技術ポイントが不足しています（必要: {req_needpoint}）")
    if req_needpop > user_rank:
        warnings.append(f"人気度が不足しています（必要: {req_needpop / 100}%）")

    # 材料リストと最大合成可能数の計算
    materials = []
    max_count_by_items = 999999
    
    # レシピのuseリストをパース
    # 例: [{"count": 1, "name": "材料名"}]
    for mat in recipe.get("use", []):
        mat_name = mat.get("name")
        mat_req_count = mat.get("count", 1)
        mat_info = get_item_by_name(mat_name)
        if mat_info:
            mat_id = mat_info.get("no")
            mat_stock = user_items[mat_id - 1] if mat_id - 1 < len(user_items) else 0
            materials.append({
                "name": mat_name,
                "req": mat_req_count,
                "stock": mat_stock
            })
            max_count_by_items = min(max_count_by_items, mat_stock // mat_req_count)
        else:
            warnings.append(f"材料データ 「{mat_name}」 がシステムに見つかりません。")

    # 最大合成可能数の最終計算
    max_count_by_money = target_user.get("money", 0) // req_money if req_money > 0 else 999999
    max_count_by_time = available_time // req_time if req_time > 0 else 999999

    max_synthesize_count = min(max_count_by_items, max_count_by_money, max_count_by_time)
    if max_synthesize_count < 0 or warnings:
        max_synthesize_count = 0

    # 選択可能個数の候補リスト
    count_options = [1, 2, 3, 5, 10, 20, 50, 100]
    count_options = [c for c in count_options if c <= max_synthesize_count]
    if max_synthesize_count > 0 and max_synthesize_count not in count_options:
        count_options.append(max_synthesize_count)
    count_options.sort()

    context = {
        "title": "合成手配",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "item_id": item_id,
        "recipe_index": recipe_idx,
        "recipe_name": recipe.get("name", "合成効果"),
        "recipe_info": recipe.get("info", ""),
        "req_money": req_money,
        "req_time_str": f"{req_time // 60}分" if req_time else "なし",
        "curr_exp_str": f"{curr_exp / 10}%",
        "need_exp_str": f"{req_needexp / 10}%" if req_needexp else "なし",
        "need_job": req_needjob,
        "need_point": req_needpoint,
        "need_pop_str": f"{req_needpop / 100}%" if req_needpop else "なし",
        "materials": materials,
        "max_count": max_synthesize_count,
        "count_options": count_options,
        "warnings": warnings,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("item_m.html", context, cookies_to_set)

def item_s_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    合成実行または廃棄処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action = FORM.get("action", "use")

    # 廃棄処理の場合
    if action == "trash":
        item_id_str = FORM.get("item_id")
        count_str = FORM.get("count", "1").strip()
        if not item_id_str:
            error("パラメータが不足しています。")
        try:
            item_id = int(item_id_str)
            count = int(count_str)
        except ValueError:
            error("パラメータが不正です。")

        if count <= 0:
            error("個数は1個以上を指定してください。")

        item_info = get_item_by_id(item_id)
        if not item_info or "t" in item_info.get("flag", ""):
            error("このアイテムを捨てることはできません。")

        # ロックして更新
        from exLock import exLock
        from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
        lock = exLock(USERS_DETAIL_LOCK_DIR)
        if not lock.lock():
            error("排他ロックの取得に失敗しました。")

        try:
            target_user = load_user_full(username)
            if not target_user:
                raise RuntimeError("ユーザーデータが見つかりません。")

            user_items = target_user.get("item", [])
            stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            if stock < count:
                raise ValueError("倉庫の在庫が不足しています。")

            target_user["item"][item_id - 1] -= count
            save_user_full(username, target_user)
        except Exception as e:
            error(f"廃棄処理に失敗しました: {e}")
        finally:
            lock.unlock()

        context = {
            "title": "廃棄完了",
            "username": username,
            "message": f"「{item_info.get('name')}」を {count} {item_info.get('scale', '個')} 廃棄しました。"
        }
        print_html("item_s_success.html", context, cookies_to_set)
        return

    # 通常の合成・使用処理
    item_id_str = FORM.get("item_id")
    recipe_idx_str = FORM.get("recipe_index")
    count_str = FORM.get("count", "1").strip()

    if not item_id_str or not recipe_idx_str:
        error("パラメータが不足しています。")

    try:
        item_id = int(item_id_str)
        recipe_idx = int(recipe_idx_str)
        count = int(count_str)
    except ValueError:
        error("パラメータが不正です。")

    if count <= 0:
        error("個数は1個以上を指定してください。")

    item_info = get_item_by_id(item_id)
    if not item_info or recipe_idx < 0 or recipe_idx >= len(item_info.get("use_effects", [])):
        error("指定されたレシピが見つかりません。")

    recipe = item_info["use_effects"][recipe_idx]

    # トランザクション処理のための排他ロック取得
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    if not lock.lock():
        error("排他ロックの取得に失敗しました。")

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise RuntimeError("ユーザーデータが見つかりません。")

        user_items = target_user.get("item", [])
        
        # 経営時間の計算（余剰経営時間）
        now = time.time()
        user_time = target_user.get("time", now)
        available_time = max(0, int(now - user_time))

        # 必要条件
        req_money = parse_time_or_number(recipe.get("money") or recipe.get("price"))
        req_time = parse_time_or_number(recipe.get("time"))
        req_needexp = parse_percent_to_int(recipe.get("needexp", "0"))
        req_needjob = recipe.get("needjob", "")
        req_needpoint = parse_time_or_number(recipe.get("needpoint"))
        req_needpop = parse_time_or_number(recipe.get("needpop"))

        # 熟練度
        user_exp_dict = target_user.get("exp") or {}
        curr_exp = user_exp_dict.get(str(item_id), 0) if isinstance(user_exp_dict, dict) else 0

        user_money = target_user.get("money") or 0
        user_point = target_user.get("point") or 0
        user_rank = target_user.get("rank") or 0

        # 事前バリデーション
        if req_money * count > user_money:
            raise ValueError("手元資金が不足しています。")
        if req_time * count > available_time:
            raise ValueError("経営時間が不足しています。")
        if curr_exp < req_needexp:
            raise ValueError("熟練度が不足しています。")
        if req_needjob and target_user.get("job") != req_needjob:
            raise ValueError("必要な職業を満たしていません。")
        if req_needpoint > user_point:
            raise ValueError("技術ポイントが不足しています。")
        if req_needpop > user_rank:
            raise ValueError("人気度が不足しています。")

        # 材料在庫の確認と消費
        mat_consumers = []
        for mat in recipe.get("use", []):
            mat_name = mat.get("name")
            mat_req_count = mat.get("count", 1)
            mat_info = get_item_by_name(mat_name)
            if not mat_info:
                raise ValueError(f"材料データ {mat_name} が見つかりません。")
            mat_id = mat_info.get("no")
            mat_stock = user_items[mat_id - 1] if mat_id - 1 < len(user_items) else 0
            if mat_stock < mat_req_count * count:
                raise ValueError(f"材料 {mat_name} の在庫が不足しています。")
            mat_consumers.append((mat_id, mat_req_count * count, mat_name))

        # 消費実行 (資金、時間、材料)
        target_user["money"] -= req_money * count
        target_user["time"] = user_time + (req_time * count)
        
        consumed_log = []
        for mat_id, consume_qty, mat_name in mat_consumers:
            target_user["item"][mat_id - 1] -= consume_qty
            consumed_log.append(f"「{mat_name}」を {consume_qty}個 消費")

        # 成果物の生成（確率判定）
        results_log = []
        success_count = 0
        failure_count = 0

        # 特殊フックの準備
        hook_name = recipe.get("function") # "lostbook" or "popup"
        param1 = int(recipe.get("param1") or 0)
        param2 = recipe.get("param2", "")

        for _ in range(count):
            # 各個数ごとにgetにある成果物を抽選
            is_success = True
            round_additions = []
            
            for g in recipe.get("get", []):
                g_name = g.get("name")
                g_count_base = g.get("count", 1)
                g_prob = g.get("probability", 100) # パーセント(例: 40)
                
                # 抽選
                if random.randint(1, 100) <= g_prob:
                    g_info = get_item_by_name(g_name)
                    if g_info:
                        round_additions.append((g_info, g_count_base))
                    else:
                        is_success = False
                else:
                    is_success = False
            
            if is_success:
                if round_additions:
                    # 倉庫空き枠チェックと追加
                    for g_info, add_qty in round_additions:
                        g_id = g_info.get("no")
                        curr_qty = target_user["item"][g_id - 1]
                        limit = get_item_limit(g_info)
                        
                        # 加算
                        actual_add = min(add_qty, limit - curr_qty)
                        if actual_add > 0:
                            target_user["item"][g_id - 1] += actual_add
                            results_log.append(f"「{g_info.get('name')}」を {actual_add}{g_info.get('scale', '個')} 獲得 (倉庫在庫: {target_user['item'][g_id - 1]}個)")
                        else:
                            results_log.append(f"「{g_info.get('name')}」を獲得しましたが、倉庫上限に達しているため破棄されました。")
                success_count += 1
            else:
                failure_count += 1

        # 熟練度の加算
        exp_add = parse_time_or_number(recipe.get("exp"))
        if exp_add > 0:
            if "exp" not in target_user:
                target_user["exp"] = {}
            new_exp = min(1000, curr_exp + exp_add * count)
            target_user["exp"][str(item_id)] = new_exp
            results_log.append(f"「{item_info.get('name')}」の熟練度が {new_exp / 10}% に上昇しました (上昇: +{(new_exp - curr_exp) / 10}%)")

        # 特殊フックの実行
        if success_count > 0:
            if hook_name == "lostbook":
                # ロストの判定 (param1 = 確率 % 等。DSLでは 1000 基準などもあるが、ここでは param1 が 1000 基準か % 基準か。
                # inc-item-data.cgi で lostbook の param1 は "50" または "100" などの 1000分率基準 (100 = 10%)。
                # param1 が 50 なら 5%
                lost_count = 0
                for _ in range(success_count):
                    if random.randint(1, 1000) <= param1:
                        lost_count += 1
                if lost_count > 0:
                    # 材料である本自体が破れる
                    target_user["item"][item_id - 1] = max(0, target_user["item"][item_id - 1] - lost_count)
                    results_log.append(f"【イベント】{item_info.get('name')} を読み進めた結果、本が破れて {lost_count}冊 消失しました。")
            
            elif hook_name == "popup":
                # 人気度上昇
                total_up = 0
                for _ in range(success_count):
                    up = int(param1 * (2 - target_user.get("rank", 0) / 5000))
                    target_user["rank"] = min(10000, target_user.get("rank", 0) + up)
                    total_up += up
                results_log.append(f"【イベント】人気度が {total_up / 100}% 上昇しました (現在人気: {target_user['rank'] / 100}%)")

            elif item_info.get("code") == "edit-showcase":
                new_count = recipe_idx + 1
                current_count = target_user.get("showcasecount", 1)
                if current_count == new_count:
                    raise ValueError(f"すでに陳列棚数は {current_count} 個です。")
                
                target_user["showcasecount"] = new_count
                
                # リストの拡張または縮小
                if "showcase" not in target_user:
                    target_user["showcase"] = []
                if len(target_user["showcase"]) > new_count:
                    target_user["showcase"] = target_user["showcase"][:new_count]
                while len(target_user["showcase"]) < new_count:
                    target_user["showcase"].append(0)
                    
                if "price" not in target_user:
                    target_user["price"] = []
                if len(target_user["price"]) > new_count:
                    target_user["price"] = target_user["price"][:new_count]
                while len(target_user["price"]) < new_count:
                    target_user["price"].append(0)
                    
                if current_count < new_count:
                    results_log.append(f"【イベント】店舗を改築し、陳列棚の最大数を {new_count} 個に拡張しました！")
                else:
                    results_log.append(f"【イベント】店舗を改築し、陳列棚の最大数を {new_count} 個に縮小しました。")

        # セーブ
        save_user_full(username, target_user)

    except Exception as e:
        import traceback
        traceback.print_exc()
        error(f"合成実行に失敗しました: {e}")
    finally:
        lock.unlock()

    # メッセージの組み立て
    status_msg = f"{recipe.get('name', '合成')}を {count}回 行いました。(成功: {success_count}回, 失敗: {failure_count}回)"
    
    context = {
        "title": "合成完了",
        "username": username,
        "message": status_msg,
        "consumed_log": consumed_log,
        "results_log": results_log,
        "req_money_total": req_money * count,
        "req_time_total_str": f"{req_time * count // 60}分" if req_time else "なし",
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("item_s_success.html", context, cookies_to_set)
