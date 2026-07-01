import os
import sys
import time
import sub_def.file_ops as file_ops
from sub_def.file_ops import (
    load_system_data,
    save_system_data,
    load_users_index,
    save_users_index,
    load_user_full,
    save_user_full,
    push_log
)
from sub_def.utils import print_html, error, redirect
from sub_def.crypto import create_session_cookie, refresh_csrf_token
from sub_def.item_data import get_all_items

MASTER_PASSWORD = "admin123"

def admin_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    # 管理者ログイン判定
    if session.get("username") != "soldoutadmin":
        # ログイン画面
        context = {
            "title": "管理者ログイン",
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("admin_login.html", context, cookies_to_set)
        return

    # 管理メニュー画面
    system_data = load_system_data()
    users_index = load_users_index()
    
    # ユーザー選択肢用データ
    users = []
    for item in users_index:
        users.append({
            "id": item.get("id"),
            "name": item.get("name"),
            "shopname": item.get("shopname"),
            "blocklogin": item.get("blocklogin", 0)
        })

    # アイテム選択肢用データ
    items = get_all_items()

    context = {
        "title": "管理者用管理室",
        "maintenance": system_data.get("maintenance", False),
        "users": users,
        "items": items,
        "csrf_token": session.get("csrf_token", "")
    }
    print_html("admin_menu.html", context, cookies_to_set)

def admin_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    action_mode = FORM.get("action_mode")
    if not action_mode:
        error("不正な呼び出しです。")

    # 1. ログイン処理
    if action_mode == "login":
        password = FORM.get("pw", "").strip()
        if password == MASTER_PASSWORD:
            # 管理者セッションのクッキー作成
            cookie_str = create_session_cookie("soldoutadmin")
            cookies_to_set.append(cookie_str)
            session["username"] = "soldoutadmin"
            # ログイン成功、管理者メニューへリダイレクト
            redirect("action.py?mode=admin", cookies_to_set)
            return
        else:
            error("管理者パスワードが正しくありません。")

    # これ以降は管理者認証が必須
    if session.get("username") != "soldoutadmin":
        error("管理者権限がありません。")

    success_msg = ""

    # ロック取得
    from exLock import exLock
    from sub_def.file_ops import SYSTEM_LOCK_DIR, USERS_INDEX_LOCK_DIR
    sys_lock = exLock(SYSTEM_LOCK_DIR)
    index_lock = exLock(USERS_INDEX_LOCK_DIR)

    if not sys_lock.lock() or not index_lock.lock():
        index_lock.unlock()
        sys_lock.unlock()
        error("排他ロックの取得に失敗しました。")

    try:
        # 2. メンテナンスモード移行
        if action_mode == "menteon":
            system_data = load_system_data()
            system_data["maintenance"] = True
            save_system_data(system_data)
            success_msg = "メンテナンスモードを開始しました。一般プレイヤーのアクセスが遮断されます。"
            push_log(1, 0, "【システム】メンテナンスモードに移行しました。")

        # 3. メンテナンスモード解除
        elif action_mode == "menteoff":
            system_data = load_system_data()
            system_data["maintenance"] = False
            save_system_data(system_data)
            success_msg = "メンテナンスモードを解除しました。一般プレイヤーのアクセスが再開されます。"
            push_log(1, 0, "【システム】メンテナンスモードが解除されました。")

        # 4. 資金の賞品授与
        elif action_mode == "moneygift":
            target = FORM.get("target", "").strip()
            amount_str = FORM.get("amount", "0").strip()
            if not amount_str.isdigit():
                raise ValueError("金額には数値を入力してください。")
            amount = int(amount_str)
            if amount <= 0:
                raise ValueError("金額は1円以上を指定してください。")

            users_index = load_users_index()
            if target == "all":
                for u in users_index:
                    user_full = load_user_full(u["name"], users_index)
                    if user_full:
                        user_full["money"] = user_full.get("money", 0) + amount
                        save_user_full(u["name"], user_full)
                success_msg = f"全プレイヤーに資金 {amount:,}円 を授与しました。"
                push_log(1, 0, f"【イベント】全店舗に賞金 {amount:,}円 が授与されました！")
            else:
                # 特定ユーザーID
                if not target.isdigit():
                    raise ValueError("対象ユーザーが指定されていません。")
                target_id = int(target)
                target_user = None
                for u in users_index:
                    if u.get("id") == target_id:
                        target_user = load_user_full(u["name"], users_index)
                        break
                if not target_user:
                    raise ValueError("指定されたユーザーが見つかりません。")

                target_user["money"] = target_user.get("money", 0) + amount
                save_user_full(target_user["name"], target_user)
                success_msg = f"店舗「{target_user.get('shopname')}」（店長: {target_user.get('name')}）に資金 {amount:,}円 を授与しました。"
                push_log(1, target_id, f"【イベント】店舗「{target_user.get('shopname')}」に賞金 {amount:,}円 が授与されました！")

        # 5. アイテムの賞品授与
        elif action_mode == "itemgift":
            target = FORM.get("target", "").strip()
            item_id_str = FORM.get("item_id", "").strip()
            count_str = FORM.get("count", "0").strip()

            if not item_id_str.isdigit() or not count_str.isdigit():
                raise ValueError("アイテムIDまたは個数が正しくありません。")

            item_id = int(item_id_str)
            count = int(count_str)
            if count <= 0:
                raise ValueError("個数は1個以上を指定してください。")

            from sub_def.item_data import get_item_by_id
            item_info = get_item_by_id(item_id)
            if not item_info:
                raise ValueError("指定されたアイテムは存在しません。")
            item_name = item_info.get("name", "謎のアイテム")

            users_index = load_users_index()
            if target == "all":
                for u in users_index:
                    user_full = load_user_full(u["name"], users_index)
                    if user_full:
                        items = user_full.get("item", [])
                        while len(items) < item_id:
                            items.append(0)
                        items[item_id - 1] = min(999, items[item_id - 1] + count)
                        user_full["item"] = items
                        save_user_full(u["name"], user_full)
                success_msg = f"全プレイヤーに「{item_name}」を {count}個 授与しました。"
                push_log(1, 0, f"【イベント】全店舗に「{item_name}」が {count}個 授与されました！")
            else:
                if not target.isdigit():
                    raise ValueError("対象ユーザーが指定されていません。")
                target_id = int(target)
                target_user = None
                for u in users_index:
                    if u.get("id") == target_id:
                        target_user = load_user_full(u["name"], users_index)
                        break
                if not target_user:
                    raise ValueError("指定されたユーザーが見つかりません。")

                items = target_user.get("item", [])
                while len(items) < item_id:
                    items.append(0)
                items[item_id - 1] = min(999, items[item_id - 1] + count)
                target_user["item"] = items
                save_user_full(target_user["name"], target_user)
                success_msg = f"店舗「{target_user.get('shopname')}」（店長: {target_user.get('name')}）に「{item_name}」を {count}個 授与しました。"
                push_log(1, target_id, f"【イベント】店舗「{target_user.get('shopname')}」に「{item_name}」が {count}個 授与されました！")

        # 6. 店舗凍結・追放 (ban)
        elif action_mode == "ban":
            target_id_str = FORM.get("target_id", "").strip()
            ban_type = FORM.get("ban_type", "").strip()

            if not target_id_str.isdigit():
                raise ValueError("対象店舗IDが正しく指定されていません。")
            target_id = int(target_id_str)

            users_index = load_users_index()
            target_user_name = None
            for u in users_index:
                if u.get("id") == target_id:
                    target_user_name = u.get("name")
                    break

            if not target_user_name:
                raise ValueError("指定された店舗IDが見つかりません。")

            target_user = load_user_full(target_user_name, users_index)
            if not target_user:
                raise ValueError("ユーザーデータが見つかりません。")

            shopname = target_user.get("shopname", "")

            # 凍結 (ログインブロック)
            if ban_type == "freeze":
                target_user["blocklogin"] = 1
                save_user_full(target_user_name, target_user)
                success_msg = f"店舗「{shopname}」（ID: {target_id}）を凍結しました。"
                push_log(1, target_id, f"【システム】店舗「{shopname}」が管理者の手によって凍結されました。")

            # 解除 (ログインブロック解除)
            elif ban_type == "unfreeze":
                target_user["blocklogin"] = 0
                save_user_full(target_user_name, target_user)
                success_msg = f"店舗「{shopname}」（ID: {target_id}）の凍結を解除しました。"
                push_log(1, target_id, f"【システム】店舗「{shopname}」の凍結が解除されました。")

            # 追放 (削除)
            elif ban_type == "delete":
                # インデックスから削除
                new_index = [u for u in users_index if u.get("id") != target_id]
                save_users_index(new_index)
                
                # 詳細ファイルの削除
                old_file = os.path.join(file_ops.USERS_DETAIL_DIR, f"{target_user_name}.json")
                if os.path.exists(old_file):
                    os.remove(old_file)
                
                success_msg = f"店舗「{shopname}」（ID: {target_id}）を強制閉店（追放）しました。"
                push_log(1, 0, f"【システム】店舗「{shopname}」が管理者の手によって強制閉店となりました。")
            else:
                raise ValueError("無効な規制種別です。")

        else:
            raise ValueError("無効なアクションモードです。")

    except Exception as e:
        error(f"管理処理に失敗しました: {e}")
    finally:
        index_lock.unlock()
        sys_lock.unlock()

    context = {
        "title": "管理処理完了",
        "message": success_msg,
        "username": "soldoutadmin"
    }
    print_html("admin_success.html", context, cookies_to_set)
