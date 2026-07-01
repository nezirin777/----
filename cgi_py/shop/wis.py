import os
import sys
import html
from sub_def.file_ops import load_users_index, load_user_full, save_user_full
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def wis_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ささやき送信画面を表示する (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    try:
        users_index = load_users_index()
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    # 自分以外の店舗リストを抽出
    other_shops = []
    for u in users_index:
        if u.get("name").lower() != username.lower():
            other_shops.append({
                "id": u.get("id"),
                "shopname": u.get("shopname", "無名店舗")
            })

    context = {
        "title": "ささやき送信",
        "username": username,
        "other_shops": other_shops,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("wis_form.html", context, cookies_to_set)

def wis_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ささやき送信を実行する (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    to_str = FORM.get("to", "").strip()
    msg = FORM.get("msg", "").strip()

    if not to_str or to_str == "-1":
        error("相手を指定してください。")
    if not msg:
        error("メッセージを入力してください。")

    try:
        to_id = int(to_str)
    except ValueError:
        error("不正なパラメータです。")

    # 自身のユーザー詳細をロードして送信元店舗名を取得
    sender_user = load_user_full(username)
    if not sender_user:
        error("ユーザーデータが見つかりません。")
    
    if sender_user.get("id") == to_id:
        error("自分宛てにささやきを送信することはできません。")

    if len(msg) > 72:
        error("メッセージの文字数が多いです。")

    # 相手をインデックスから検索
    users_index = load_users_index()
    target_info = None
    for u in users_index:
        if u.get("id") == to_id:
            target_info = u
            break

    if not target_info:
        error("存在しない店舗です。")

    # 特殊文字のエスケープ
    msg_escaped = html.escape(msg)

    # ロック取得して相手のデータを更新
    from exLock import exLock
    from sub_def.file_ops import USERS_DETAIL_LOCK_DIR
    lock = exLock(USERS_DETAIL_LOCK_DIR)
    if not lock.lock():
        error("排他ロックの取得に失敗しました。")

    try:
        # 再ロード
        to_user = load_user_full(target_info.get("name"))
        if not to_user:
            raise ValueError("宛先店舗のユーザーデータロードに失敗しました。")

        # wisデータをフォーマットして上書き格納
        sender_shop = sender_user.get("shopname", username)
        to_user["wis"] = f"<span class='wis-sender'>{sender_shop}</span> &gt; <b class='wis-msg'>{msg_escaped}</b>"
        
        save_user_full(target_info.get("name"), to_user)
        
    except Exception as e:
        error(f"ささやき送信処理に失敗しました: {e}")
    finally:
        lock.unlock()

    context = {
        "title": "送信完了",
        "username": username,
        "message": f"{target_info.get('shopname')} 宛てにささやきを送信しました。"
    }

    print_html("wis_success.html", context, cookies_to_set)
