import os
import sys
import time
from http import cookies
from sub_def.validation import NewShopForm, LoginForm, DummyMultiDict
from sub_def.crypto import hash_password, verify_password, create_session_cookie, refresh_csrf_token
from sub_def.file_ops import load_data_atomically, save_data_atomically
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def new_shop_form_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    新規開店フォーム表示 (GET)
    """
    # アイコン一覧 (1〜25) のリストを準備
    icon_count = 25
    icons = [str(i) for i in range(1, icon_count + 1)]

    context = {
        "title": "新規店舗オープン",
        "icons": icons,
        "csrf_token": session.get("csrf_token", "")
    }
    print_html("new_form.html", context, cookies_to_set)

def register_new_shop(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    新規登録処理 (POST)
    """
    # WTFormsによる検証
    form = NewShopForm(DummyMultiDict(FORM))
    if not form.validate():
        # エラーメッセージをまとめる
        errors_list = []
        for field_name, errors in form.errors.items():
            field_label = getattr(form, field_name).label.text
            errors_list.append(f"{field_label}: {', '.join(errors)}")
        error("<br>".join(errors_list), cookies_to_set)

    # パス設定
    json_path = os.path.join(PROJECT_ROOT, "data", "play.json")
    lock_dir = os.path.join(PROJECT_ROOT, "data", "locks", "play_lock")

    # ロック取得してデータ更新
    # 登録データチェックのために排他ロック下で行う
    from sub_def.file_ops import load_system_data, save_system_data, load_users_index, save_user_full

    try:
        system_data = load_system_data()
        users_index = load_users_index()
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    max_user = 50
    if len(users_index) >= max_user:
        error("申し訳ありませんが、現在満員となっております。空きが出るのをお待ちください。")

    # 重複チェック
    sname = form.sname.data
    name = form.name.data
    
    for u in users_index:
        if u.get("name") == name:
            error(f"既に存在する名前です: {name}")
        if u.get("shopname") == sname:
            error(f"既に存在する店名です: {sname}")

    # 新規登録データの作成
    next_id = system_data.get("nextid", 100)
    now = int(time.time())
    
    new_user = {
        "id": next_id,
        "lastlogin": now,
        "name": name,
        "shopname": sname,
        "pass": hash_password(form.pass1.data),
        "money": 100000,
        "time": now - 12 * 3600,  # 12時間分の行動時間を初期付与
        "rank": 5010,
        "showcasecount": 1,
        "comment": "新装開店しました！",
        "saleyesterday": 0,
        "saletoday": 0,
        "costyesterday": 0,
        "rankingcount": 0,
        "remoteaddr": os.environ.get("REMOTE_ADDR", "127.0.0.1"),
        "dignity": 0,
        "rankingyesterday": "",
        "paytoday": 0,
        "payyesterday": 0,
        "profitstock": 0,
        "taxmode": 0,
        "costtoday": 0,
        "drmoney": 0,
        "taxyesterday": 0,
        "trush": 0,
        "taxtoday": 0,
        "guild": 0,
        "blocklogin": 0,
        "nocheckip": 0,
        "foundation": now,
        "job": 0,
        "icon": int(form.icon.data) if form.icon.data else 1,
        "showcase": [0],
        "price": [0],
        "item": [0] * 150, # アイテムスロット150個に拡張
        "itemyesterday": {},
        "itemtoday": {},
        "exp": {},
        "user": {}
    }

    # 初期アイテム (NewShopItem: "陳列棚増築キット:1:ギフト券:5") の付与
    try:
        from sub_def.item_data import load_item_master
        master = load_item_master()
        defines = master.get("defines", {})
        items_by_name = master.get("items_by_name", {})
        
        # NewShopItem の文字列を取得
        new_shop_item_str = defines.get("newshopitem", "陳列棚増築キット:1:ギフト券:5")
        
        parts = new_shop_item_str.split(":")
        for idx in range(0, len(parts), 2):
            if idx + 1 < len(parts):
                item_name = parts[idx].strip()
                try:
                    item_qty = int(parts[idx+1].strip())
                except ValueError:
                    item_qty = 1
                
                # アイテム名からIDを取得して倉庫に加算
                item_info = items_by_name.get(item_name)
                if item_info:
                    item_no = item_info.get("no")
                    if item_no and 1 <= item_no <= 150:
                        new_user["item"][item_no - 1] = item_qty
    except Exception:
        pass

    system_data["nextid"] = next_id + 1
    system_data["blockip"] = new_user["remoteaddr"]

    try:
        save_system_data(system_data)
        save_user_full(name, new_user)
        from sub_def.file_ops import push_log
        push_log(1, next_id, f"{sname}が新装開店しました。")
    except Exception as e:
        error(f"データの保存に失敗しました: {e}")

    # 自動ログインセッションの作成
    cookie_str = create_session_cookie(name)
    cookies_to_set.append(cookie_str)

    context = {
        "title": "開店完了",
        "name": name,
        "shopname": sname,
    }
    print_html("new_success.html", context, cookies_to_set)

def login_shop(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ログイン処理 (POST)
    """
    form = LoginForm(DummyMultiDict(FORM))
    if not form.validate():
        error("名前とパスワードを正しく入力してください。", cookies_to_set)

    name = form.nm.data
    password = form.pw.data

    from sub_def.file_ops import load_user_full
    try:
        target_user = load_user_full(name)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not target_user:
        error("ユーザー名またはパスワードが違います。")

    # パスワード検証
    if not verify_password(password, target_user.get("pass", "")):
        error("ユーザー名またはパスワードが違います。")

    # ログイン成功
    # セッション作成
    cookie_str = create_session_cookie(name)
    cookies_to_set.append(cookie_str)

    # ログインログなどの更新も可能
    # 店長室へ
    redirect("action.py?mode=my_page", cookies_to_set)

def logout_shop(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ログアウト処理
    """
    cookie = cookies.SimpleCookie()
    cookie["session"] = ""
    cookie["session"]["path"] = "/"
    cookie["session"]["expires"] = 0
    cookies_to_set.append(cookie.output())

    redirect("index.py", cookies_to_set)
