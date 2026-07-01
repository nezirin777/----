import os
import sys
import time
from sub_def.file_ops import load_data_atomically, save_data_atomically
from sub_def.item_data import get_item_by_id, get_all_items
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

REQUEST_LIMIT = 48 * 60 * 60  # 48時間
REQUEST_CAPACITY = 1          # 1店舗あたりの上限
SAVE_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "save_data")
REQUEST_JSON_PATH = os.path.join(SAVE_DATA_DIR, "request.json")
REQUEST_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "request_lock")

def load_request_data(json_path: str = REQUEST_JSON_PATH, lock_dir: str = REQUEST_LOCK_DIR) -> list:
    """
    依頼データを読み込み、期限切れの依頼を自動破棄する。
    """
    data = load_data_atomically(json_path, lock_dir)
    if not data:
        data = []
    
    # 期限切れを自動削除 (払い戻しなし)
    now = int(time.time())
    active_requests = []
    changed = False
    for r in data:
        if r.get("tm", 0) > now:
            active_requests.append(r)
        else:
            changed = True
            
    if changed:
        save_data_atomically(active_requests, json_path, lock_dir)
        
    return active_requests

def get_user_info_by_id(play_data: dict, user_id: int) -> dict | None:
    for u in play_data.get("users", []):
        if u.get("id") == user_id:
            return u
    return None

def req_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    依頼所画面表示 (GET)
    """
    username = session.get("username", "")
    
    from sub_def.file_ops import load_system_data, load_users_index, load_user_full
    try:
        system_data = load_system_data()
        users_index = load_users_index()
        my_user = load_user_full(username, users_index) if username else None
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    my_id = my_user.get("id") if my_user else None
    requests = load_request_data()

    form_mode = FORM.get("form") or ""
    no_str = FORM.get("no") or ""

    # 1. 新規依頼書作成フォーム
    if form_mode == "make":
        if not my_user:
            error("依頼を作成するにはログインが必要です。")

        # 自分の出している依頼数をカウント
        my_req_count = sum(1 for r in requests if r.get("id") == my_id)
        if my_req_count >= REQUEST_CAPACITY:
            error("これ以上依頼を出すことはできないぜ！")

        # アイテムリストの構築
        all_items = get_all_items()
        
        # 依頼可能全体リスト (flag に 'r' (依頼不可) または 'o' (出品のみ) が含まれないもの)
        form_list = []
        # 自店倉庫内アイテムリスト (所持数 1 以上、かつ flag に 'r' が含まれないもの)
        form_item = []

        my_items = my_user.get("item", [])
        
        for item in all_items:
            item_id = item.get("no")
            if not item_id or not item.get("name"):
                continue
            flag = item.get("flag") or ""
            
            # 依頼不可フラグチェック
            if "r" in flag:
                continue

            price = item.get("price", 0)
            
            # 全体リスト
            if "o" not in flag:
                form_list.append({
                    "no": item_id,
                    "name": item.get("name"),
                    "price": price
                })

            # 自店倉庫内リスト
            owned_count = my_items[item_id - 1] if item_id - 1 < len(my_items) else 0
            if owned_count > 0:
                form_item.append({
                    "no": item_id,
                    "name": item.get("name"),
                    "count": owned_count,
                    "scale": item.get("scale", "個"),
                    "price": price
                })

        taxrate = system_data.get("taxrate", 0.0)
        context = {
            "title": "新規依頼書の作成",
            "username": username,
            "shopname": my_user.get("shopname", ""),
            "money": my_user.get("money", 0),
            "form_list": form_list,
            "form_item": form_item,
            "taxrate": taxrate,
            "request_capacity": REQUEST_CAPACITY,
            "request_limit_h": int(REQUEST_LIMIT / 3600),
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("req_form.html", context, cookies_to_set)
        return

    # 2. 依頼詳細表示
    if no_str.isdigit():
        no = int(no_str)
        target_req = None
        for r in requests:
            if r.get("no") == no:
                target_req = r
                break
        
        if not target_req:
            error("指定された依頼は存在しません。")

        # 表示用情報整形
        req_shopname = "なし"
        for u in users_index:
            if u.get("id") == target_req.get("id"):
                req_shopname = u.get("shopname", "なし")
                break
        req_username = req_shopname
        
        # 依頼品情報
        prn = target_req.get("prn", -1)
        pr = target_req.get("pr", 0)
        if prn > 0:
            item_info = get_item_by_id(prn)
            req_item_name = item_info.get("name", "Unknown") if item_info else "Unknown"
            req_item_scale = item_info.get("scale", "個") if item_info else "個"
            req_item_price = item_info.get("price", 0) if item_info else 0
            req_item_total_price = req_item_price * pr
            req_item_desc = f"{req_item_name} {pr}{req_item_scale} (定価 {req_item_total_price}円)"
        else:
            req_item_desc = f"資金 {pr}円"

        # 報酬品情報
        itemno = target_req.get("itemno", -1)
        num = target_req.get("num", 0)
        if itemno > 0:
            item_info = get_item_by_id(itemno)
            res_item_name = item_info.get("name", "Unknown") if item_info else "Unknown"
            res_item_scale = item_info.get("scale", "個") if item_info else "個"
            res_item_price = item_info.get("price", 0) if item_info else 0
            res_item_total_price = res_item_price * num
            res_item_desc = f"{res_item_name} {num}{res_item_scale} (定価 {res_item_total_price}円)"
        else:
            res_item_desc = f"資金 {num}円"

        # 達成状態
        mode = target_req.get("mode", 0)
        status_desc = ""
        achiever_name = ""
        if mode != 0:
            status_desc = "達成"
            achiever_shopname = "なし"
            for u in users_index:
                if u.get("id") == mode:
                    achiever_shopname = u.get("shopname", "なし")
                    break
            achiever_name = achiever_shopname

        time_left = target_req.get("tm", 0) - int(time.time())
        hours = time_left // 3600
        minutes = (time_left % 3600) // 60
        time_left_desc = f"あと{hours}時間{minutes}分" if time_left > 0 else "期限切れ"

        context = {
            "title": "依頼詳細",
            "username": username,
            "my_id": my_id,
            "req_id": target_req.get("id"),
            "no": no,
            "req_username": req_username,
            "req_item_desc": req_item_desc,
            "res_item_desc": res_item_desc,
            "status_desc": status_desc,
            "achiever_name": achiever_name,
            "time_left_desc": time_left_desc,
            "mode": mode,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("req_detail.html", context, cookies_to_set)
        return

    # 3. 依頼一覧表示 (デフォルト)
    req_list = []
    my_req_count = 0
    
    for r in requests:
        req_id = r.get("id")
        if my_user and req_id == my_id:
            my_req_count += 1
            
        req_shopname = "なし"
        for u in users_index:
            if u.get("id") == req_id:
                req_shopname = u.get("shopname", "なし")
                break

        # 依頼品
        prn = r.get("prn", -1)
        pr = r.get("pr", 0)
        if prn > 0:
            item_info = get_item_by_id(prn)
            prn_name = item_info.get("name", "Unknown") if item_info else "Unknown"
            prn_scale = item_info.get("scale", "個") if item_info else "個"
            prn_price = item_info.get("price", 0) if item_info else 0
            prn_desc = f"{prn_name} {pr}{prn_scale} (定価 {prn_price * pr}円)"
        else:
            prn_desc = f"資金 {pr}円"

        # 報酬品
        itemno = r.get("itemno", -1)
        num = r.get("num", 0)
        if itemno > 0:
            item_info = get_item_by_id(itemno)
            itemno_name = item_info.get("name", "Unknown") if item_info else "Unknown"
            itemno_scale = item_info.get("scale", "個") if item_info else "個"
            itemno_price = item_info.get("price", 0) if item_info else 0
            itemno_desc = f"{itemno_name} {num}{itemno_scale} (定価 {itemno_price * num}円)"
        else:
            itemno_desc = f"資金 {num}円"

        mode = r.get("mode", 0)
        time_left = r.get("tm", 0) - int(time.time())
        hours = time_left // 3600
        minutes = (time_left % 3600) // 60
        time_left_desc = f"あと{hours}時間{minutes}分" if time_left > 0 else "期限切れ"

        req_list.append({
            "no": r.get("no"),
            "id": req_id,
            "shopname": req_shopname,
            "prn_desc": prn_desc,
            "itemno_desc": itemno_desc,
            "mode": mode,
            "time_left_desc": time_left_desc
        })

    context = {
        "title": "依頼所",
        "username": username,
        "shopname": my_user.get("shopname", "") if my_user else "",
        "money": my_user.get("money", 0) if my_user else 0,
        "req_list": req_list,
        "my_req_count": my_req_count,
        "request_capacity": REQUEST_CAPACITY,
        "my_id": my_id
    }
    print_html("req_list.html", context, cookies_to_set)


def req_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    依頼作成・達成・中止・引き取り処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action_mode = FORM.get("action") or ""

    from sub_def.file_ops import load_system_data, load_users_index, load_user_full, save_user_full
    try:
        system_data = load_system_data()
        users_index = load_users_index()
        my_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not my_user:
        error("ユーザーデータが見つかりません。")
    my_id = my_user.get("id")

    # 1. 新規依頼登録
    if action_mode == "new":
        prn_str = FORM.get("prn", "")
        it_str = FORM.get("it", "")
        pr_str = FORM.get("pr", "0").strip()
        num_str = FORM.get("num", "0").strip()
        unit = FORM.get("unit") or ""

        try:
            prn = int(prn_str)
            it = int(it_str)
            pr = int(pr_str)
            num = int(num_str)
        except ValueError:
            error("数量や価格には半角数字を入力してください。")

        # 単価指定計算
        if unit:
            if prn < 0:
                pr = pr * num
            if it < 0:
                num = num * pr

        if pr < 1:
            error("依頼品の個数や価格の指定を忘れているみたいだぜ。")
        if num < 1:
            error("報酬品の個数や価格の指定を忘れているみたいだぜ。")

        # 報酬品在庫チェック
        if it > 0:
            user_items = my_user.get("item", [])
            if it < 1 or it > len(user_items):
                error("無効な報酬品アイテムIDです。")
            if user_items[it - 1] < num:
                error("おいおい、ない袖は振れないぜ！（報酬品の在庫が足りません）")
            
            item_info = get_item_by_id(it)
            if not item_info or "r" in (item_info.get("flag") or ""):
                error("その品物を出品することはできないぜ。")
            numrate = item_info.get("price", 0) * num
        else:
            if my_user["money"] < num:
                error("おいおい、ない袖は振れないぜ！（報酬金にする手元資金が足りません）")
            numrate = num

        if it == prn:
            error("依頼品と報酬品が同じじゃあ取引にならないぜ！")

        # 依頼品チェック
        if prn > 0:
            item_info = get_item_by_id(prn)
            if not item_info:
                error("依頼品アイテムデータが見つかりません。")
            flag = item_info.get("flag") or ""
            if "r" in flag or "o" in flag:
                error("その品物を依頼することはできないぜ。")
            
            limit = item_info.get("limit", 20)
            if pr > limit:
                error("依頼品の個数が多すぎて達成できそうもないぜ。")
            prrate = item_info.get("price", 0) * pr
        else:
            prrate = pr

        # 価値のつり合いチェック（定価価値が2倍を超えて離れていたら不釣り合い）
        if prrate > numrate * 2 or numrate > prrate * 2:
            error("依頼と報酬の価値がつりあっていないぜ。条件を見直してくれ。")

        # 依頼上限件数チェック
        requests = load_request_data()
        my_req_count = sum(1 for r in requests if r.get("id") == my_id)
        if my_req_count >= REQUEST_CAPACITY:
            error("これ以上依頼を出すことはできないぜ！")

        # 税金（手数料）計算
        taxrate = system_data.get("taxrate", 0.0)
        cost = 0
        if it < 0:
            cost = int(num * taxrate / 100)
        if prn < 0:
            cost = int(pr * taxrate / 100)

        if my_user["money"] < (num if it < 0 else 0) + cost:
            error("おや、資金が足りなくて税金を払えないみたいだぜ。")

        # 引き落とし
        if it > 0:
            my_user["item"][it - 1] -= num
        else:
            my_user["money"] -= num
            my_user["paytoday"] += num

        my_user["money"] -= cost
        my_user["taxtoday"] += cost

        # 依頼データ追加
        next_no = 1
        if requests:
            next_no = max(r.get("no", 0) for r in requests) + 1

        new_req = {
            "no": next_no,
            "tm": int(time.time()) + REQUEST_LIMIT,
            "id": my_id,
            "itemno": it,
            "num": num,
            "prn": prn,
            "pr": pr,
            "mode": 0
        }

        requests.append(new_req)

        # 保存
        try:
            save_user_full(username, my_user)
            save_data_atomically(requests, REQUEST_JSON_PATH, REQUEST_LOCK_DIR)
        except Exception as e:
            error(f"依頼の作成に失敗しました: {e}")

        context = {
            "title": "作成完了",
            "username": username,
            "message": "依頼を作成したぜ。早く達成されるといいな！"
        }
        print_html("req_success.html", context, cookies_to_set)

    # 2. 依頼達成 (plus)
    elif action_mode == "plus":
        idx_str = FORM.get("idx", "")
        if not idx_str.isdigit():
            error("無効なリクエストです。")
        idx = int(idx_str)

        requests = load_request_data()
        target_req = None
        for r in requests:
            if r.get("no") == idx:
                target_req = r
                break
        
        if not target_req:
            error("指定された取引は存在しません。")

        if target_req.get("mode", 0) != 0:
            error("この取引はもう達成されてるぜ。またよろしく頼むな。")

        if target_req.get("id") == my_id:
            error("自分の依頼を自分で達成することはできないぜ。")

        prn = target_req.get("prn", -1)
        pr = target_req.get("pr", 0)
        itemno = target_req.get("itemno", -1)
        num = target_req.get("num", 0)
        req_owner_id = target_req.get("id")

        # 依頼達成者の資材/資金チェック
        if prn > 0:
            user_items = my_user.get("item", [])
            if prn < 1 or prn > len(user_items) or user_items[prn - 1] < pr:
                error("おいおい、ない袖は振れないぜ！（依頼品が足りません）")
        else:
            if my_user["money"] < pr:
                error("おいおい、ない袖は振れないぜ！（支払う資金が足りません）")

        # 依頼作成者を検索
        req_owner_user = None
        req_owner_name = ""
        for u in users_index:
            if u.get("id") == req_owner_id:
                req_owner_name = u.get("name")
                break
        if req_owner_name:
            req_owner_user = load_user_full(req_owner_name, users_index)

        # トランザクション
        # 1) 達成者から依頼品を引く
        if prn > 0:
            my_user["item"][prn - 1] -= pr
        else:
            my_user["money"] -= pr
            my_user["paytoday"] += pr

        # 2) 達成者に報酬を渡す
        if itemno > 0:
            item_info = get_item_by_id(itemno)
            limit = item_info.get("limit", 20) if item_info else 20
            my_user["item"][itemno - 1] += num
            if my_user["item"][itemno - 1] > limit:
                my_user["item"][itemno - 1] = limit
            msg = f"これが報酬の {item_info.get('name')} {num}{item_info.get('scale', '個')}だ。ごくろうさん！"
        else:
            my_user["money"] += num
            my_user["saletoday"] += num
            msg = f"これが報酬の {num} 円だ。ごくろうさん！"
            
            # 依頼元の paytoday への加算
            if req_owner_user:
                req_owner_user["paytoday"] += pr

        # 状態を達成者に更新
        target_req["mode"] = my_id

        # 保存
        try:
            save_user_full(username, my_user)
            if req_owner_user:
                save_user_full(req_owner_name, req_owner_user)
            save_data_atomically(requests, REQUEST_JSON_PATH, REQUEST_LOCK_DIR)
        except Exception as e:
            error(f"依頼の達成処理に失敗しました: {e}")

        context = {
            "title": "取引達成",
            "username": username,
            "message": msg
        }
        print_html("req_success.html", context, cookies_to_set)

    # 3. 依頼中止・取り下げ (end)
    elif action_mode == "end":
        idx_str = FORM.get("idx", "")
        if not idx_str.isdigit():
            error("無効なリクエストです。")
        idx = int(idx_str)

        requests = load_request_data()
        
        target_idx = -1
        for i, r in enumerate(requests):
            if r.get("no") == idx:
                target_idx = i
                break
        
        if target_idx == -1:
            error("指定された取引は存在しません。")

        target_req = requests[target_idx]

        if target_req.get("id") != my_id:
            error("不正な要求です（他店舗の依頼は中止できません）。")

        if target_req.get("mode", 0) != 0:
            error("この依頼は既に達成されているため取り下げられません。")

        itemno = target_req.get("itemno", -1)
        num = target_req.get("num", 0)

        # 払い戻し
        if itemno > 0:
            item_info = get_item_by_id(itemno)
            limit = item_info.get("limit", 20) if item_info else 20
            my_user["item"][itemno - 1] += num
            if my_user["item"][itemno - 1] > limit:
                my_user["item"][itemno - 1] = limit
        else:
            my_user["money"] += num

        # リストから削除
        requests.pop(target_idx)

        # 保存
        try:
            save_user_full(username, my_user)
            save_data_atomically(requests, REQUEST_JSON_PATH, REQUEST_LOCK_DIR)
        except Exception as e:
            error(f"依頼の中止処理に失敗しました: {e}")

        context = {
            "title": "依頼中止",
            "username": username,
            "message": "今回の依頼を打ち切ったぜ。またよろしく頼むな。"
        }
        print_html("req_success.html", context, cookies_to_set)

    # 4. 依頼引き取り (thank)
    elif action_mode == "thank":
        idx_str = FORM.get("idx", "")
        if not idx_str.isdigit():
            error("無効なリクエストです。")
        idx = int(idx_str)

        requests = load_request_data()
        
        target_idx = -1
        for i, r in enumerate(requests):
            if r.get("no") == idx:
                target_idx = i
                break
        
        if target_idx == -1:
            error("指定された取引は存在しません。")

        target_req = requests[target_idx]

        if target_req.get("id") != my_id:
            error("不正な要求です（他店舗の依頼品は引き取れません）。")

        mode = target_req.get("mode", 0)
        if mode == 0:
            error("この依頼はまだ達成されていません。")

        prn = target_req.get("prn", -1)
        pr = target_req.get("pr", 0)

        # 達成した相手
        achiever_user = None
        achiever_name = "なし"
        achiever_username = ""
        for u in users_index:
            if u.get("id") == mode:
                achiever_username = u.get("name")
                achiever_name = u.get("shopname", "なし")
                break
        if achiever_username:
            achiever_user = load_user_full(achiever_username, users_index)

        # 回収
        if prn > 0:
            item_info = get_item_by_id(prn)
            limit = item_info.get("limit", 20) if item_info else 20
            my_user["item"][prn - 1] += pr
            if my_user["item"][prn - 1] > limit:
                my_user["item"][prn - 1] = limit
            msg = f"これが依頼品の {item_info.get('name')} {pr}{item_info.get('scale', '個')}だ。<br>{achiever_name}さんが届けてくれたぜ！"
        else:
            my_user["money"] += pr
            my_user["saletoday"] += pr
            msg = f"これが代金の {pr} 円だ。<br>{achiever_name}さんが払ってくれたぜ！"

        # リストから削除
        requests.pop(target_idx)

        # 保存
        try:
            save_user_full(username, my_user)
            if achiever_user:
                save_user_full(achiever_username, achiever_user)
            save_data_atomically(requests, REQUEST_JSON_PATH, REQUEST_LOCK_DIR)
        except Exception as e:
            error(f"依頼の引き取り処理に失敗しました: {e}")

        context = {
            "title": "引き取り完了",
            "username": username,
            "message": msg
        }
        print_html("req_success.html", context, cookies_to_set)

    else:
        error("不正なアクションモードです。")
