import os
import sys
import time
from sub_def.file_ops import load_data_atomically, save_data_atomically, push_log, load_user_full
from sub_def.crypto import hash_password, create_session_cookie
from sub_def.validation import validate_safe_string, validate_sjis_encodable, validate_byte_length, ValidationError
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class DummyField:
    def __init__(self, data: str):
        self.data = data

def check_valid_string(data: str, min_bytes: int, max_bytes: int) -> str | None:
    """
    WTForms のバリデーターを利用して手動で文字列を検証する
    """
    field = DummyField(data)
    try:
        validate_safe_string(None, field)
        validate_sjis_encodable(None, field)
        validate_byte_length(min_bytes, max_bytes)(None, field)
    except ValidationError as e:
        return str(e)
    return None

def other_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    各種手続画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    try:
        target_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。")

    # 再出発可能かチェック (創業から3時間以上経過しているか)
    now = time.time()
    foundation_time = target_user.get("foundation", now)
    can_restart = (now - foundation_time) > 3600 * 3

    context = {
        "title": "各種手続",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "comment": target_user.get("comment", ""),
        "icon": target_user.get("icon", 1),
        "can_restart": can_restart,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("other.html", context, cookies_to_set)

def other_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    手続実行処理のディスパッチャ (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    mode = FORM.get("mode")
    if not mode:
        error("不正な呼び出しです。")

    from sub_def.file_ops import load_users_index, load_user_full, save_user_full
    try:
        users_index = load_users_index()
        target_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザーデータが見つかりません。")

    success_msg = ""
    redirect_to_my_page = True

    # 1. アイコン変更
    if mode == "icon":
        icon_val = FORM.get("icon", "1")
        if icon_val == "random" or not icon_val.isdigit():
            import secrets
            icon_num = secrets.randbelow(25) + 1
        else:
            icon_num = int(icon_val)
            if icon_num < 1 or icon_num > 25:
                icon_num = 1
        
        target_user["icon"] = str(icon_num)
        success_msg = f"店長の顔グラフィックを画像 {icon_num} に変更しました。"

    # 2. 店舗名変更
    elif mode == "shopname":
        rename = FORM.get("rename", "").strip()
        err = check_valid_string(rename, 4, 20)
        if err:
            error(f"店舗名の変更エラー: {err}")

        # 資金チェック (50,000円)
        if target_user["money"] < 50000:
            error("店舗の改名費用（50,000円）が足りません。")

        # 重複チェック
        for u in users_index:
            if u.get("shopname") == rename and u.get("id") != target_user.get("id"):
                error("指定された店舗名は既に使用されています。")

        old_shopname = target_user.get("shopname", "")
        target_user["money"] -= 50000
        target_user["shopname"] = rename
        success_msg = f"店舗名を「{rename}」に改名しました。（改名費用: 50,000円）"
        push_log(1, target_user["id"], f"{old_shopname}が「{rename}」に改名しました。")

    # 3. 経営者名（店長名）変更
    elif mode == "owname":
        owname = FORM.get("owname", "").strip()
        err = check_valid_string(owname, 4, 12)
        if err:
            error(f"店長名の変更エラー: {err}")

        # 資金チェック (50,000円)
        if target_user["money"] < 50000:
            error("店長の改名費用（50,000円）が足りません。")

        # 重複チェック
        for u in users_index:
            if u.get("name") == owname and u.get("id") != target_user.get("id"):
                error("指定された経営者名は既に使用されています。")

        old_name = target_user.get("name", "")
        target_user["money"] -= 50000
        target_user["name"] = owname
        
        # 古いファイルを削除し、インデックスから削除
        from sub_def.file_ops import USERS_DETAIL_DIR, save_users_index
        old_file = os.path.join(USERS_DETAIL_DIR, f"{username}.json")
        if os.path.exists(old_file):
            os.remove(old_file)
            
        users_index = [u for u in users_index if u.get("name") != username]
        save_users_index(users_index)
        
        # セッション名も新名前に書き換えてクッキー再発行
        session["username"] = owname
        cookie_str = create_session_cookie(owname)
        cookies_to_set.append(cookie_str)
        username = owname
        
        success_msg = f"店長名を「{owname}」に改名しました。次回以降はこの名前でログインしてください。（改名費用: 50,000円）"
        push_log(1, target_user["id"], f"{old_name}が「{owname}」に改名しました。")

    # 4. パスワード変更
    elif mode == "repass":
        pw1 = FORM.get("pw1", "").strip()
        pw2 = FORM.get("pw2", "").strip()
        
        if pw1 != pw2:
            error("入力された新しいパスワードが一致しません。")
            
        err = check_valid_string(pw1, 6, 12)
        if err:
            error(f"パスワード変更エラー: {err}")

        target_user["pass"] = hash_password(pw1)
        success_msg = "パスワードを変更しました。次回以降は新しいパスワードでログインしてください。"

    # 5. 再出発
    elif mode == "restart":
        rss = FORM.get("rss", "").strip()
        if rss != "restart":
            error("確認のための「restart」の文字が正しく入力されていません。")

        now = time.time()
        foundation_time = target_user.get("foundation", now)
        if (now - foundation_time) <= 3600 * 3:
            error("創業後3時間以内は再出発できません。")

        # 初期化
        target_user["money"] = 100000
        target_user["time"] = now
        target_user["rank"] = 5010
        target_user["trush"] = 0
        target_user["showcasecount"] = 1
        target_user["showcase"] = [0]
        target_user["price"] = [0]
        target_user["item"] = [0] * 100
        target_user["comment"] = "新装開店しました！"
        target_user["saleyesterday"] = 0
        target_user["saletoday"] = 0
        target_user["costyesterday"] = 0
        target_user["costtoday"] = 0
        target_user["paytoday"] = 0
        target_user["payyesterday"] = 0
        
        success_msg = "店舗データをリセットして、再出発しました。"
        push_log(1, target_user["id"], f"{target_user['shopname']}が再出発しました。")

    # 6. 隠居（閉店）
    elif mode == "cls":
        cls = FORM.get("cls", "").strip()
        if cls != "closeshop":
            error("確認のための「closeshop」の文字が正しく入力されていません。")

        # 店舗データをインデックスと詳細フォルダから削除
        from sub_def.file_ops import USERS_DETAIL_DIR, save_users_index
        users_index = [u for u in users_index if u.get("name") != username]
        
        # データを保存
        try:
            save_users_index(users_index)
            old_file = os.path.join(USERS_DETAIL_DIR, f"{username}.json")
            if os.path.exists(old_file):
                os.remove(old_file)
        except Exception as e:
            error(f"隠居処理中のデータ保存に失敗しました: {e}")

        # クッキーを無効化（削除）
        cookie_str = "Set-Cookie: session_id=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT"
        cookies_to_set.append(cookie_str)
        cookie_str_csrf = "Set-Cookie: csrf_token=; path=/; expires=Thu, 01 Jan 1970 00:00:00 GMT"
        cookies_to_set.append(cookie_str_csrf)

        push_log(1, target_user["id"], f"{target_user.get('shopname', '')}が閉店しました。")

        # 閉店完了画面
        context = {
            "title": "閉店・店じまい完了",
            "username": username,
            "shopname": target_user.get("shopname", "")
        }
        print_html("other_success.html", context, cookies_to_set)
        return

    else:
        error("無効なリクエストです。")

    # 保存してリダイレクト、またはメッセージ表示
    try:
        save_user_full(username, target_user)
    except Exception as e:
        error(f"データの更新に失敗しました: {e}")

    # 完了メッセージ画面
    context = {
        "title": "手続完了",
        "username": session.get("username", username),
        "shopname": target_user.get("shopname", ""),
        "success_msg": success_msg
    }
    print_html("other_success.html", context, cookies_to_set)
