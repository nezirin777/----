import os
import sys
import time
from sub_def.file_ops import load_system_data, save_system_data, load_users_index, load_user_full, save_user_full
import sub_def.file_ops as file_ops
from sub_def.utils import print_html, error, redirect
from sub_def.item_data import get_item_by_id, get_all_items

HOUSE_MAX = 5  # 保管上限倍率
MAX_MONEY = 9999999999  # 手元資金上限

def get_bride_data() -> dict:
    data = file_ops.load_data_atomically(file_ops.BRIDE_JSON_PATH, file_ops.BRIDE_LOCK_DIR)
    if not data:
        data = {"next_no": 1, "brides": []}
    return data

def save_bride_data(data: dict) -> None:
    file_ops.save_data_atomically(data, file_ops.BRIDE_JSON_PATH, file_ops.BRIDE_LOCK_DIR)

def check_married(user_id: int, brides: list[dict]) -> dict | None:
    """
    ユーザーが結婚（またはプロポーズ中）か調べ、該当データを返す
    """
    for b in brides:
        if b.get("ida") == user_id or b.get("idb") == user_id:
            return b
    return None

def get_partner_id(bride: dict, my_id: int) -> int:
    return bride["idb"] if bride["ida"] == my_id else bride["ida"]

def get_user_name_shop(users_index: list[dict], user_id: int) -> tuple[str, str]:
    for u in users_index:
        if u.get("id") == user_id:
            return u.get("name", "NPC"), u.get("shopname", "")
    return "NPC", ""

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

def bride_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    教会・結婚住宅画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    target_user = load_user_full(username)
    if not target_user:
        error("ユーザーデータが見つかりません。")

    my_id = target_user.get("id")
    users_index = load_users_index()
    bride_data = get_bride_data()
    brides = bride_data.get("brides", [])

    my_bride = check_married(my_id, brides)
    form_type = FORM.get("form", "")

    # 1. プロポーズフォーム表示
    if form_type == "pro":
        if my_bride:
            error("すでにプロポーズ中か結婚しています。")
        # 宛先候補 (自分以外の全プレイヤー)
        user_list = []
        for u in users_index:
            if u.get("id") != my_id:
                # 既に結婚しているプレイヤーを除外
                if not check_married(u.get("id"), brides):
                    user_list.append({
                        "id": u.get("id"),
                        "name": u.get("name"),
                        "shopname": u.get("shopname", "")
                    })
        context = {
            "title": "プロポーズ",
            "username": username,
            "shopname": target_user.get("shopname", ""),
            "users": user_list,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("bride_propose.html", context, cookies_to_set)
        return

    # 2. 住宅建築フォーム表示
    if form_type == "con":
        if not my_bride or my_bride.get("mode") != 1:
            error("新居を建築できる状態ではありません。")
        
        # 建築場所の空き状況確認（place は 1〜15 などの重複不可スロット）
        # シミュレーションとして、空いている場所のリスト（1〜10）
        occupied_places = {b.get("place") for b in brides if b.get("place")}
        available_places = [p for p in range(1, 11) if p not in occupied_places]

        context = {
            "title": "住宅建築確認",
            "username": username,
            "shopname": target_user.get("shopname", ""),
            "bride_no": my_bride["no"],
            "places": available_places,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("bride_house.html", context, cookies_to_set)
        return

    # 3. 特定の新居・プロポーズの操作画面
    no_str = FORM.get("no")
    if no_str and no_str.isdigit():
        no = int(no_str)
        target_bride = None
        for b in brides:
            if b.get("no") == no:
                target_bride = b
                break
        
        if not target_bride:
            error("指定された住宅情報が見つかりません。")

        ida = target_bride["ida"]
        idb = target_bride["idb"]

        partner_id = get_partner_id(target_bride, my_id)
        partner_name, partner_shop = get_user_name_shop(users_index, partner_id)
        my_name, my_shop = get_user_name_shop(users_index, my_id)

        # プロポーズ状態の場合
        if target_bride.get("mode") == 0:
            is_receiver = (idb == my_id)
            context = {
                "title": "プロポーズの承諾",
                "username": username,
                "shopname": target_user.get("shopname", ""),
                "bride_no": target_bride["no"],
                "partner_name": partner_name,
                "partner_shop": partner_shop,
                "is_receiver": is_receiver,
                "is_sender": (ida == my_id),
                "csrf_token": session.get("csrf_token", "")
            }
            print_html("bride_agree.html", context, cookies_to_set)
            return

        # 結婚（共用倉庫・住宅）状態の場合
        # 関係者以外は閲覧のみ
        is_owner = (my_id == ida or my_id == idb)
        mode = target_bride["mode"]
        
        # 倉庫アイテム組み立て
        stock_list = []
        for idx in range(mode):
            item_id = target_bride["stock"][idx] if idx < len(target_bride["stock"]) else 0
            qty = target_bride["cnt"][idx] if idx < len(target_bride["cnt"]) else 0
            item_info = get_item_by_id(item_id) if item_id > 0 else None
            
            stock_list.append({
                "index": idx,
                "item_id": item_id,
                "name": item_info.get("name", "空きスロット") if item_info else "空きスロット",
                "scale": item_info.get("scale", "個") if item_info else "",
                "qty": qty,
                "limit": (get_item_limit(item_info) * HOUSE_MAX) if item_info else 0
            })

        # 手元のアイテム一覧（保管フォーム用）
        user_items = target_user.get("item", [])
        my_item_list = []
        for idx, qty in enumerate(user_items):
            if qty > 0:
                item_info = get_item_by_id(idx + 1)
                # 依頼品や特定の置けない属性を持つアイテムを排除 (flag r)
                if item_info and "r" not in item_info.get("flag", ""):
                    my_item_list.append({
                        "item_id": idx + 1,
                        "name": item_info.get("name"),
                        "qty": qty,
                        "scale": item_info.get("scale", "個")
                    })

        context = {
            "title": "マイホーム" if mode > 1 else "共用倉庫",
            "username": username,
            "shopname": target_user.get("shopname", ""),
            "bride_no": target_bride["no"],
            "partner_name": partner_name,
            "partner_shop": partner_shop,
            "mode": mode,
            "place": target_bride.get("place", 0),
            "money": target_bride.get("money", 0),
            "max_money": mode * 20000000,
            "stock_list": stock_list,
            "my_item_list": my_item_list,
            "user_money": target_user.get("money", 0),
            "is_owner": is_owner,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("bride_house.html", context, cookies_to_set)
        return

    # 4. 通常一覧表示 (教会トップ)
    list_items = []
    for b in brides:
        if b.get("mode", -1) == -1:
            continue
        
        ida_name, ida_shop = get_user_name_shop(users_index, b["ida"])
        idb_name, idb_shop = get_user_name_shop(users_index, b["idb"])
        
        # 経過日数シミュレート
        days = int((time.time() - b.get("tm", time.time())) // 86400)

        # 夫婦の合計ポイント
        p1 = 0
        p2 = 0
        for u in users_index:
            if u.get("id") == b["ida"]:
                p1 = u.get("point", u.get("rank", 0))
            if u.get("id") == b["idb"]:
                p2 = u.get("point", u.get("rank", 0))

        list_items.append({
            "no": b["no"],
            "mode": b["mode"],
            "ida_shop": ida_shop,
            "idb_shop": idb_shop,
            "money": b["money"],
            "days": days,
            "point": p1 + p2
        })

    # ポイント順ソート
    list_items.sort(key=lambda x: x["point"], reverse=True)

    context = {
        "title": "教会",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "married": my_bride is not None,
        "my_bride_no": my_bride["no"] if my_bride else None,
        "brides": list_items,
        "csrf_token": session.get("csrf_token", "")
    }
    print_html("bride_list.html", context, cookies_to_set)

def check_count(current: int, req: int, min_val: int, max_val: int) -> int:
    req = max(min_val, min(max_val, req))
    return min(current, req)

def bride_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    おねだり・住宅操作処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action_mode = FORM.get("mode")

    # ロック取得
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR, SYSTEM_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    sys_lock = exLock(SYSTEM_LOCK_DIR)
    
    if not lock.lock() or not sys_lock.lock():
        sys_lock.unlock()
        lock.unlock()
        error("排他ロックの取得に失敗しました。")

    msg = ""
    redirect_no = None

    try:
        target_user = load_user_full(username)
        if not target_user:
            raise ValueError("ユーザーデータが見つかりません。")

        my_id = target_user.get("id")
        users_index = load_users_index()
        bride_data = get_bride_data()
        brides = bride_data.get("brides", [])

        # 1. 新規プロポーズ申請
        if action_mode == "new":
            if check_married(my_id, brides):
                raise ValueError("すでにプロポーズ中か結婚しています。")
            if target_user.get("money", 0) < 5000000:
                raise ValueError("プロポーズ資金 500万円 が足りません。")
            
            tg_str = FORM.get("tg", "")
            if not tg_str or not tg_str.isdigit():
                raise ValueError("プロポーズ相手が指定されていません。")
            tg_id = int(tg_str)

            if tg_id == my_id:
                raise ValueError("自分自身にプロポーズすることはできません。")
            if check_married(tg_id, brides):
                raise ValueError("相手はすでに他のプレイヤーと婚約または結婚しています。")

            # 資金引落し、プロポーズデータ新規作成
            target_user["money"] -= 5000000
            
            new_no = bride_data.get("next_no", 1)
            new_bride = {
                "no": new_no,
                "tm": int(time.time()),
                "mode": 0,
                "ida": my_id,
                "idb": tg_id,
                "stock": [0],
                "cnt": [0],
                "money": 0,
                "place": 0,
                "reform": ""
            }
            brides.append(new_bride)
            bride_data["brides"] = brides
            bride_data["next_no"] = new_no + 1

            # 保存
            save_bride_data(bride_data)
            save_user_full(username, target_user)

            tg_name, tg_shop = get_user_name_shop(users_index, tg_id)
            msg = f"神父：<b>{tg_name} ({tg_shop})</b>さんへプロポーズを行いました。教会の保管庫に500万Gを預かりました。返事を楽しみに待ちましょう。"
            file_ops.push_log(1, my_id, f"{target_user.get('name')} ({target_user.get('shopname')})が {tg_name} ({tg_shop})へプロポーズしました。")

        # その他特定結婚レコードに対する処理
        else:
            idx_str = FORM.get("idx")
            if not idx_str or not idx_str.isdigit():
                raise ValueError("対象データIDが指定されていません。")
            idx = int(idx_str)

            target_bride = None
            for b in brides:
                if b.get("no") == idx:
                    target_bride = b
                    break
            
            if not target_bride:
                raise ValueError("対象の結婚データが存在しません。")

            ida = target_bride["ida"]
            idb = target_bride["idb"]
            is_partner = (my_id == ida or my_id == idb)

            # 2. プロポーズ承諾
            if action_mode == "agree":
                if my_id != idb:
                    raise ValueError("承諾権限がありません。")
                if target_bride.get("mode") != 0:
                    raise ValueError("すでに承諾済みです。")
                if target_user.get("money", 0) < 5000000:
                    raise ValueError("結婚資金 500万円 が足りません。")

                target_user["money"] -= 5000000
                target_bride["mode"] = 1
                target_bride["tm"] = int(time.time())
                target_bride["money"] = 10000000 # 夫婦資金1000万

                # 保存
                save_bride_data(bride_data)
                save_user_full(username, target_user)
                redirect_no = target_bride["no"]
                msg = "神父：結婚おめでとうございます！二人が固い絆で結ばれたことを祝福します。<br>教会の共用倉庫が利用可能になりました。"
                partner_name, _ = get_user_name_shop(users_index, ida)
                file_ops.push_log(1, my_id, f"{partner_name}と{target_user.get('name')}が結婚しました。")

            # 3. プロポーズ拒否
            elif action_mode == "dis":
                if my_id != idb:
                    raise ValueError("お断り権限がありません。")
                if target_bride.get("mode") != 0:
                    raise ValueError("すでに結婚手続きが進行しています。")

                # 送信者に資金返却
                sender_name, _ = get_user_name_shop(users_index, ida)
                sender_user = load_user_full(sender_name)
                if sender_user:
                    sender_user["money"] += 5000000
                    save_user_full(sender_name, sender_user)

                # レコード削除
                brides.remove(target_bride)
                bride_data["brides"] = brides
                save_bride_data(bride_data)
                msg = "神父：プロポーズをお断りしました。預かっていた500万Gは相手に返却されます。"

            # 4. プロポーズ撤回
            elif action_mode == "end":
                if my_id != ida:
                    raise ValueError("撤回権限がありません。")
                if target_bride.get("mode") != 0:
                    raise ValueError("すでに結婚が成立しています。")

                # 自分に資金返却
                target_user["money"] += 5000000
                
                # レコード削除
                brides.remove(target_bride)
                bride_data["brides"] = brides
                
                save_bride_data(bride_data)
                save_user_full(username, target_user)
                msg = "神父：プロポーズを撤回しました。預かっていた500万Gを手元に戻しました。"

            # 5. 住宅建築
            elif action_mode == "con":
                if not is_partner:
                    raise ValueError("権限がありません。")
                if target_bride.get("mode") != 1:
                    raise ValueError("すでに建築済みか、プロポーズ承諾前です。")
                if target_bride.get("money", 0) < 15000000:
                    raise ValueError("住宅の建築には共有資金 1500万円 が必要です。")

                place_str = FORM.get("place", "")
                if not place_str or not place_str.isdigit():
                    raise ValueError("建築場所が指定されていません。")
                place = int(place_str)

                # 重複チェック
                for b in brides:
                    if b.get("place") == place:
                        raise ValueError("その場所にはすでに他の住宅が存在します。")

                # 建築実行
                target_bride["money"] -= 15000000
                target_bride["place"] = place
                target_bride["mode"] = 3
                target_bride["reform"] = "a"
                target_bride["stock"] = [0, 0, 0]
                target_bride["cnt"] = [0, 0, 0]

                save_bride_data(bride_data)
                redirect_no = target_bride["no"]
                msg = "神父：住宅が落成いたしました！新生活をエンジョイしてください。"
                ida_name, _ = get_user_name_shop(users_index, ida)
                idb_name, _ = get_user_name_shop(users_index, idb)
                file_ops.push_log(1, my_id, f"{ida_name}と{idb_name}の結婚式場が建設されました。")

            # 6. 住宅増築
            elif action_mode == "more":
                if not is_partner:
                    raise ValueError("権限がありません。")
                mode = target_bride.get("mode", 0)
                if mode < 3 or mode >= 7:
                    raise ValueError("これ以上増築することはできません。")
                
                cost = mode * 10000000
                if target_bride.get("money", 0) < cost:
                    raise ValueError(f"増築には共有資金 {cost // 10000}万円 が必要です。")

                # 増築実行
                target_bride["money"] -= cost
                new_mode = mode + 2
                target_bride["mode"] = new_mode
                
                # 倉庫スロットの追加拡張
                target_bride["stock"].extend([0, 0])
                target_bride["cnt"].extend([0, 0])

                save_bride_data(bride_data)
                redirect_no = target_bride["no"]
                msg = f"住宅を増築しました！倉庫枠が {new_mode}個 に拡張されました。"
                ida_name, _ = get_user_name_shop(users_index, ida)
                idb_name, _ = get_user_name_shop(users_index, idb)
                file_ops.push_log(1, my_id, f"{ida_name}と{idb_name}の結婚式場が増築されました。")

            # 7. 共用倉庫への保管 (plus / mplus)
            elif action_mode in ("plus", "mplus"):
                if not is_partner:
                    raise ValueError("権限がありません。")
                mode = target_bride["mode"]
                if mode < 1:
                    raise ValueError("結婚が成立していません。")

                num_str = FORM.get("num", "").strip()

                # 資金の保管
                if action_mode == "mplus" or FORM.get("it") == "-1":
                    # 上限チェック (mode * 20000000)
                    limit = mode * 20000000
                    space = limit - target_bride.get("money", 0)
                    if space <= 0:
                        raise ValueError("共有資金の上限に達しています。")

                    my_money = target_user.get("money", 0)
                    if my_money <= 0:
                        raise ValueError("手元資金がありません。")

                    req_num = int(num_str) if num_str.isdigit() else my_money
                    num = check_count(my_money, req_num, 1, space)
                    if num <= 0:
                        raise ValueError("無効な数値指定です。")

                    target_user["money"] -= num
                    target_bride["money"] = target_bride.get("money", 0) + num

                    save_bride_data(bride_data)
                    save_user_full(username, target_user)
                    redirect_no = target_bride["no"]
                    msg = f"資金 {num}円 を共有金庫に保管しました。"

                # アイテムの保管
                else:
                    it_str = FORM.get("it", "")
                    if not it_str or not it_str.isdigit():
                        raise ValueError("保管するアイテムが指定されていません。")
                    item_id = int(it_str)

                    user_items = target_user.get("item", [])
                    if item_id <= 0 or item_id > len(user_items) or user_items[item_id - 1] <= 0:
                        raise ValueError("保管するアイテムを所持していません。")

                    # スロット選定
                    n = -1
                    # 1. 既存の同アイテムスロット
                    for i in range(mode):
                        if target_bride["stock"][i] == item_id:
                            n = i
                            break
                    # 2. 空きスロット
                    if n == -1:
                        for i in range(mode):
                            if target_bride["stock"][i] == 0:
                                n = i
                                break

                    if n == -1:
                        raise ValueError("保管スペース（空きスロット）がありません。")

                    item_info = get_item_by_id(item_id)
                    item_limit = get_item_limit(item_info) if item_info else 20
                    max_space = item_limit * HOUSE_MAX
                    space = max_space - target_bride["cnt"][n]

                    if space <= 0:
                        raise ValueError("そのアイテムの保管上限に達しています。")

                    my_qty = user_items[item_id - 1]
                    req_num = int(num_str) if num_str.isdigit() else my_qty
                    num = check_count(my_qty, req_num, 1, space)
                    if num <= 0:
                        raise ValueError("無効な数値指定です。")

                    user_items[item_id - 1] -= num
                    target_user["item"] = user_items

                    target_bride["stock"][n] = item_id
                    target_bride["cnt"][n] += num

                    save_bride_data(bride_data)
                    save_user_full(username, target_user)
                    redirect_no = target_bride["no"]
                    msg = f"「{item_info.get('name')}」を {num}{item_info.get('scale', '個')} 保管しました。"

            # 8. 共用倉庫からの取出 (minus / mminus)
            elif action_mode in ("minus", "mminus"):
                if not is_partner:
                    raise ValueError("権限がありません。")
                mode = target_bride["mode"]
                if mode < 1:
                    raise ValueError("結婚が成立していません。")

                num_str = FORM.get("num", "").strip()

                # 資金の取出
                if action_mode == "mminus" or FORM.get("it") == "-1":
                    space = MAX_MONEY - target_user.get("money", 0)
                    if space <= 0:
                        raise ValueError("手元資金の上限に達しています。")

                    bride_money = target_bride.get("money", 0)
                    if bride_money <= 0:
                        raise ValueError("共有資金がありません。")

                    req_num = int(num_str) if num_str.isdigit() else bride_money
                    num = check_count(bride_money, req_num, 1, space)
                    if num <= 0:
                        raise ValueError("無効な数値指定です。")

                    target_user["money"] += num
                    target_bride["money"] -= num

                    save_bride_data(bride_data)
                    save_user_full(username, target_user)
                    redirect_no = target_bride["no"]
                    msg = f"資金 {num}円 を共有金庫から引き出しました。"

                # アイテムの取出
                else:
                    n_str = FORM.get("it", "")
                    if not n_str or not n_str.isdigit():
                        raise ValueError("取り出すスロットインデックスが指定されていません。")
                    n = int(n_str)

                    if n < 0 or n >= mode:
                        raise ValueError("無効なスロットインデックスです。")

                    item_id = target_bride["stock"][n]
                    qty = target_bride["cnt"][n]

                    if item_id <= 0 or qty <= 0:
                        raise ValueError("そのスロットは空です。")

                    item_info = get_item_by_id(item_id)
                    item_limit = get_item_limit(item_info) if item_info else 20

                    # 手元の倉庫枠上限チェック
                    user_items = target_user.get("item", [])
                    while len(user_items) < item_id:
                        user_items.append(0)

                    my_qty = user_items[item_id - 1]
                    space = item_limit - my_qty
                    if space <= 0:
                        raise ValueError(f"手元倉庫上限に達しているため「{item_info.get('name')}」を引き出せません。")

                    req_num = int(num_str) if num_str.isdigit() else qty
                    num = check_count(qty, req_num, 1, space)
                    if num <= 0:
                        raise ValueError("無効な数値指定です。")

                    user_items[item_id - 1] += num
                    target_user["item"] = user_items

                    target_bride["cnt"][n] -= num
                    if target_bride["cnt"][n] <= 0:
                        target_bride["stock"][n] = 0
                        target_bride["cnt"][n] = 0

                    save_bride_data(bride_data)
                    save_user_full(username, target_user)
                    redirect_no = target_bride["no"]
                    msg = f"「{item_info.get('name')}」を {num}{item_info.get('scale', '個')} 引き出しました。"

            # 9. 離婚
            elif action_mode == "divorce":
                if not is_partner:
                    raise ValueError("離婚権限がありません。")
                
                # レコード削除（保管品・共有財産はすべて破棄）
                brides.remove(target_bride)
                bride_data["brides"] = brides
                save_bride_data(bride_data)
                
                partner_id = get_partner_id(target_bride, my_id)
                partner_name, _ = get_user_name_shop(users_index, partner_id)
                msg = f"神父：二人の婚姻を無効にし、住宅および保管されていた全資産を処分しました。<br>それぞれ別の人生を歩むこととなります。"
                file_ops.push_log(1, my_id, f"{target_user.get('name')}と{partner_name}が離婚しました。")

            else:
                raise ValueError("無効なアクションモードです。")

    except Exception as e:
        error(f"手続きに失敗しました: {e}")
    finally:
        sys_lock.unlock()
        lock.unlock()

    # 成功画面へ
    context = {
        "title": "手続き完了",
        "username": username,
        "message": msg,
        "redirect_no": redirect_no
    }
    print_html("bride_success.html", context, cookies_to_set)
