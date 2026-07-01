import os
import sys
import time
import sub_def.file_ops as file_ops
from sub_def.file_ops import load_data_atomically, save_data_atomically, load_users_index
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def load_letter_data(json_path: str, lock_dir: str) -> dict:
    """
    手紙データを読み込む。存在しなければ初期構造を返す。
    """
    data = load_data_atomically(json_path, lock_dir)
    if not data:
        data = {"next_id": 1, "letters": []}
    return data

def get_user_info(index_list: list[dict], username: str) -> tuple[int, str, str] | None:
    """
    ユーザーインデックスから指定されたユーザーの (id, name, shopname) を返す
    """
    for u in index_list:
        if u.get("name") == username:
            return u.get("id"), u.get("name"), u.get("shopname", "")
    return None

def letter_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    郵便箱（手紙一覧・作成）画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    # ユーザーインデックス読込
    index_list = load_users_index()

    my_info = get_user_info(index_list, username)
    if not my_info:
        error("ユーザーデータが見つかりません。")
    my_id, my_name, my_shop = my_info

    form_mode = FORM.get("form") or ""
    tab = FORM.get("tab") or "inbox"

    letter_json_path = file_ops.LETTER_JSON_PATH
    letter_lock_dir = file_ops.LETTER_LOCK_DIR

    # 手紙作成フォーム表示
    if form_mode == "make":
        # 自分以外の全プレイヤーを宛先候補として抽出
        recipients = []
        for u in index_list:
            if u.get("id") != my_id:
                recipients.append({
                    "id": u.get("id"),
                    "name": u.get("name"),
                    "shopname": u.get("shopname", "")
                })

        # 返信パラメータ (reply_to) があれば宛先IDを取得
        reply_to_id = None
        reply_to_id_str = FORM.get("reply_to", "")
        if reply_to_id_str.isdigit():
            reply_to_id = int(reply_to_id_str)

        # デフォルトタイトル
        default_title = FORM.get("title", "")

        context = {
            "title": "手紙作成",
            "username": username,
            "shopname": my_shop,
            "recipients": recipients,
            "reply_to_id": reply_to_id,
            "default_title": default_title,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("letter_form.html", context, cookies_to_set)
        return

    # 手紙一覧表示 (排他ロック下で読み込み、未読を既読化)
    letter_data = load_letter_data(letter_json_path, letter_lock_dir)
    letters = letter_data.get("letters", [])
    
    inbox_list = []
    outbox_list = []
    
    write_back = False
    for l in letters:
        # 受信手紙
        if l.get("to_id") == my_id and not l.get("to_deleted", False):
            inbox_list.append(l)
            if not l.get("is_read", False):
                l["is_read"] = True
                write_back = True
        # 送信手紙
        if l.get("from_id") == my_id and not l.get("from_deleted", False):
            outbox_list.append(l)

    if write_back:
        try:
            save_data_atomically(letter_data, letter_json_path, letter_lock_dir)
        except Exception as e:
            # 既読更新エラーは警告のみで継続
            pass

    # 時系列の新しい順にソートして渡す
    inbox_list.sort(key=lambda x: x["time"], reverse=True)
    outbox_list.sort(key=lambda x: x["time"], reverse=True)

    # 未読数カウント
    unread_count = sum(1 for l in inbox_list if not l.get("is_read", False))

    context = {
        "title": "郵便箱",
        "username": username,
        "shopname": my_shop,
        "tab": tab,
        "inbox": inbox_list,
        "outbox": outbox_list,
        "unread_count": unread_count,
        "csrf_token": session.get("csrf_token", "")
    }
    print_html("letter_list.html", context, cookies_to_set)

def letter_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    手紙送信・削除処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action_mode = FORM.get("action") or ""

    # ユーザーインデックス読込
    index_list = load_users_index()

    my_info = get_user_info(index_list, username)
    if not my_info:
        error("ユーザーデータが見つかりません。")
    my_id, my_name, my_shop = my_info

    letter_json_path = file_ops.LETTER_JSON_PATH
    letter_lock_dir = file_ops.LETTER_LOCK_DIR

    # 1. 送信処理
    if action_mode == "send":
        to_id_str = FORM.get("to_id", "")
        title = FORM.get("title", "").strip()
        msg = FORM.get("msg", "").strip()

        if not to_id_str.isdigit():
            error("送信先が正しく選択されていません。")
        to_id = int(to_id_str)

        if to_id == my_id:
            error("自分宛てに手紙を送ることはできません。")

        if not msg:
            error("本文を入力してください。")

        # 送信先の存在確認と店舗名・店長名取得
        to_user = None
        for u in index_list:
            if u.get("id") == to_id:
                to_user = u
                break
        
        if not to_user:
            error("送信先の店長が存在しません。")

        # バリデーション
        if len(title) > 40:
            error("タイトルは40文字以内で入力してください。")
        if len(msg) > 400:
            error("本文は400文字以内で入力してください。")

        if not title:
            title = "無題"

        # 排他ロック下で手紙追加
        letter_data = load_letter_data(letter_json_path, letter_lock_dir)
        letters = letter_data.get("letters", [])
        next_id = letter_data.get("next_id", 1)

        new_letter = {
            "no": next_id,
            "time": int(time.time()),
            "from_id": my_id,
            "from_name": my_name,
            "from_shop": my_shop,
            "to_id": to_id,
            "to_name": to_user.get("name"),
            "to_shop": to_user.get("shopname", ""),
            "title": title,
            "msg": msg,
            "is_read": False,
            "from_deleted": False,
            "to_deleted": False
        }

        # 送信数制限 (送信者の履歴上限 20 件程度)
        # 自分が送信した古い手紙を from_deleted = True にして整理
        my_sent_letters = [l for l in letters if l.get("from_id") == my_id and not l.get("from_deleted", False)]
        max_sent_limit = 20
        if len(my_sent_letters) >= max_sent_limit:
            # 時系列が古いものを特定 (最も古い手紙から削除フラグを設定)
            my_sent_letters.sort(key=lambda x: x["time"])
            to_delete_count = len(my_sent_letters) - max_sent_limit + 1
            for k in range(to_delete_count):
                my_sent_letters[k]["from_deleted"] = True

        letters.append(new_letter)
        letter_data["letters"] = letters
        letter_data["next_id"] = next_id + 1

        # データクリーンアップ：双方削除済みの手紙はリストから完全に消去
        cleaned_letters = []
        for l in letters:
            if not (l.get("from_deleted", False) and l.get("to_deleted", False)):
                cleaned_letters.append(l)
        letter_data["letters"] = cleaned_letters

        try:
            save_data_atomically(letter_data, letter_json_path, letter_lock_dir)
        except Exception as e:
            error(f"手紙の送信に失敗しました: {e}")

        context = {
            "title": "送信完了",
            "username": username,
            "message": f"「{to_user.get('shopname', '')}」宛てに手紙を送信しました。"
        }
        print_html("letter_success.html", context, cookies_to_set)

    # 2. 削除処理
    elif action_mode == "delete":
        # del_XXX = 1 パラメータの解析
        to_delete_nos = []
        for k, v in FORM.items():
            if k.startswith("del_") and v == "1":
                try:
                    no = int(k[4:])
                    to_delete_nos.append(no)
                except ValueError:
                    pass

        if not to_delete_nos:
            error("削除する手紙が選択されていません。")

        # 排他ロック下で削除フラグを適用
        letter_data = load_letter_data(letter_json_path, letter_lock_dir)
        letters = letter_data.get("letters", [])

        modified = False
        for l in letters:
            if l.get("no") in to_delete_nos:
                if l.get("to_id") == my_id:
                    l["to_deleted"] = True
                    modified = True
                if l.get("from_id") == my_id:
                    l["from_deleted"] = True
                    modified = True

        # 双方削除済みのデータをクリーンアップ
        cleaned_letters = []
        for l in letters:
            if not (l.get("from_deleted", False) and l.get("to_deleted", False)):
                cleaned_letters.append(l)
        letter_data["letters"] = cleaned_letters

        if modified:
            try:
                save_data_atomically(letter_data, letter_json_path, letter_lock_dir)
            except Exception as e:
                error(f"手紙の削除に失敗しました: {e}")

        context = {
            "title": "削除完了",
            "username": username,
            "message": "選択された手紙を削除しました。"
        }
        print_html("letter_success.html", context, cookies_to_set)

    else:
        error("無効な操作です。")
