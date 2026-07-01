import os
import sys
import time
import re
import cgi
from wtforms import Form, StringField, IntegerField, validators, ValidationError
from sub_def.file_ops import load_data_atomically, save_data_atomically, push_log
from sub_def.utils import print_html, error, redirect
from sub_def.crypto import refresh_csrf_token
from sub_def.validation import DummyMultiDict, validate_safe_string, validate_sjis_encodable, validate_byte_length

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

GUILD_JSON_PATH = os.path.join(PROJECT_ROOT, "save_data", "guild.json")
GUILD_LOCK_DIR = os.path.join(PROJECT_ROOT, "save_data", "locks", "guild_lock")



# WTForms による入力検証
def validate_guild_code(form, field):
    code = field.data
    if not code:
        return
    if not re.match(r'^[a-z]+$', code):
        raise ValidationError("ギルドコードには半角小文字英字のみを使用してください。")
    if len(code) > 10:
        raise ValidationError("ギルドコードは10文字以内にしてください。")

class GuildBuildForm(Form):
    code = StringField("ギルドコード", [
        validators.InputRequired(message="ギルドコードを入力してください。"),
        validate_guild_code
    ])
    name = StringField("ギルド正式名称", [
        validators.InputRequired(message="正式名称を入力してください。"),
        validate_byte_length(1, 30),
        validate_safe_string,
        validate_sjis_encodable
    ])
    shortname = StringField("ギルド通称", [
        validators.InputRequired(message="通称を入力してください。"),
        validate_byte_length(1, 12),
        validate_safe_string,
        validate_sjis_encodable
    ])
    dealrate = IntegerField("取引割引増率", [
        validators.InputRequired(message="割引増率を入力してください。"),
        validators.NumberRange(min=10, max=500, message="割引増率は10〜500の間で指定してください。")
    ])
    feerate = IntegerField("会費率", [
        validators.InputRequired(message="会費率を入力してください。"),
        validators.NumberRange(min=10, max=500, message="会費率は10〜500の間で指定してください。")
    ])
    member = StringField("メンバー呼称", [
        validators.InputRequired(message="メンバーの呼称を入力してください。"),
        validate_byte_length(1, 6),
        validate_safe_string,
        validate_sjis_encodable
    ])
    comment = StringField("決め台詞", [
        validators.InputRequired(message="決め台詞を入力してください。"),
        validate_byte_length(1, 30),
        validate_safe_string,
        validate_sjis_encodable
    ])
    appeal = StringField("活動紹介", [
        validators.InputRequired(message="活動紹介を入力してください。"),
        validate_byte_length(1, 120),
        validate_safe_string,
        validate_sjis_encodable
    ])
    needed = StringField("入団条件", [
        validators.InputRequired(message="入団条件を入力してください。"),
        validate_byte_length(1, 120),
        validate_safe_string,
        validate_sjis_encodable
    ])
    url = StringField("ホームページ", [
        validators.Optional(),
        validate_byte_length(0, 60)
    ])

class GuildEditForm(Form):
    name = StringField("ギルド正式名称", [
        validators.InputRequired(message="正式名称を入力してください。"),
        validate_byte_length(1, 30),
        validate_safe_string,
        validate_sjis_encodable
    ])
    shortname = StringField("ギルド通称", [
        validators.InputRequired(message="通称を入力してください。"),
        validate_byte_length(1, 12),
        validate_safe_string,
        validate_sjis_encodable
    ])
    dealrate = IntegerField("取引割引増率", [
        validators.InputRequired(message="割引増率を入力してください。"),
        validators.NumberRange(min=10, max=500, message="割引増率は10〜500の間で指定してください。")
    ])
    feerate = IntegerField("会費率", [
        validators.InputRequired(message="会費率を入力してください。"),
        validators.NumberRange(min=10, max=500, message="会費率は10〜500の間で指定してください。")
    ])
    member = StringField("メンバー呼称", [
        validators.InputRequired(message="メンバーの呼称を入力してください。"),
        validate_byte_length(1, 6),
        validate_safe_string,
        validate_sjis_encodable
    ])
    comment = StringField("決め台詞", [
        validators.InputRequired(message="決め台詞を入力してください。"),
        validate_byte_length(1, 30),
        validate_safe_string,
        validate_sjis_encodable
    ])
    appeal = StringField("活動紹介", [
        validators.InputRequired(message="活動紹介を入力してください。"),
        validate_byte_length(1, 120),
        validate_safe_string,
        validate_sjis_encodable
    ])
    needed = StringField("入団条件", [
        validators.InputRequired(message="入団条件を入力してください。"),
        validate_byte_length(1, 120),
        validate_safe_string,
        validate_sjis_encodable
    ])
    url = StringField("ホームページ", [
        validators.Optional(),
        validate_byte_length(0, 60)
    ])

# ギルドデータ読み書きヘルパー
def load_guild_data(json_path: str = GUILD_JSON_PATH, lock_dir: str = GUILD_LOCK_DIR) -> dict:
    data = load_data_atomically(json_path, lock_dir)
    if not data:
        data = {"guilds": {}, "entries": [], "global_logs": []}
    if "guilds" not in data:
        data["guilds"] = {}
    if "entries" not in data:
        data["entries"] = []
    if "global_logs" not in data:
        data["global_logs"] = []
    return data

def save_guild_data(data: dict, json_path: str = GUILD_JSON_PATH, lock_dir: str = GUILD_LOCK_DIR) -> None:
    save_data_atomically(data, json_path, lock_dir)

# ギルド世界履歴ログ追加
def push_global_log(guild_data: dict, user_id: int, shopname: str, message: str) -> None:
    log_entry = {
        "t": int(time.time()),
        "user_id": user_id,
        "shopname": shopname,
        "message": message
    }
    guild_data["global_logs"].insert(0, log_entry)
    # 最新500件まで保持
    guild_data["global_logs"] = guild_data["global_logs"][:500]

    # 全体ログ（log.json）にも記録する
    if shopname:
        if shopname == "システム":
            msg_to_push = message
        elif message.startswith(shopname):
            msg_to_push = message
        else:
            if "が" in message[:3] or "は" in message[:3]:
                msg_to_push = f"{shopname}{message}"
            else:
                msg_to_push = f"{shopname}が{message}"
    else:
        msg_to_push = message
        
    push_log(1, user_id, msg_to_push)

# ギルド取引補正ロジック (buy.py 等からインポートして使用)
def check_guild_deal(buyer_guild: str, seller_guild: str, price: int, guild_data: dict) -> tuple[int, int, int]:
    """
    ギルド所属状態に応じた取引倍率、割引/割増額を計算して返す。
    戻り値: (type, rate, margin)
      type: 0 (無所属/市場), 1 (同一ギルド), 2 (異ギルド), -1 (同一だがギルド補助金不足)
      rate: 取引倍率 (通常1000, 割引なら1000 - dealrate, 割増なら1000 + dealrate)
      margin: 割引または割増の額
    """
    if not buyer_guild or not seller_guild:
        return 0, 1000, 0

    guilds = guild_data.get("guilds", {})
    if buyer_guild not in guilds or seller_guild not in guilds:
        return 0, 1000, 0

    if buyer_guild == seller_guild:
        g_info = guilds[buyer_guild]
        dealrate = g_info.get("dealrate", 0)
        margin = int(price * dealrate / 1000)
        if g_info.get("money", 0) < 10000:
            return -1, 1000, 0
        return 1, 1000 - dealrate, margin
    else:
        # 売り手(取引相手)のギルドの dealrate を適用する
        g_info = guilds[seller_guild]
        dealrate = g_info.get("dealrate", 0)
        margin = int(price * dealrate / 1000)
        return 2, 1000 + dealrate, margin

# -----------------
# GET 画面表示制御
# -----------------
def guild_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    username = session.get("username", "")
    mode = FORM.get("mode") or "list"
    if mode == "guild":
        mode = FORM.get("action") or "list"

    # ギルドデータとユーザーインデックスのロード
    from sub_def.file_ops import load_users_index, load_user_full
    try:
        users_index = load_users_index()
        my_user = load_user_full(username, users_index) if username else None
    except Exception as e:
        error(f"データロードに失敗しました: {e}")
    guild_data = load_guild_data(GUILD_JSON_PATH, GUILD_LOCK_DIR)

    # 1. ギルド一覧
    if mode == "list":
        # 各ギルドの所属人数をカウント
        member_counts = {}
        for u in users_index:
            g = u.get("guild")
            if g:
                member_counts[g] = member_counts.get(g, 0) + 1

        guilds_list = []
        for code, info in guild_data.get("guilds", {}).items():
            g_item = info.copy()
            g_item["code"] = code
            g_item["members"] = member_counts.get(code, 0)
            guilds_list.append(g_item)

        # 資金(money)の降順でソート
        guilds_list.sort(key=lambda x: x.get("money", 0), reverse=True)

        # ページネーション (1ページ10件)
        try:
            page = int(FORM.get("pg", "0"))
        except ValueError:
            page = 0
        p_rows = 10
        total_guilds = len(guilds_list)
        paginated_guilds = guilds_list[page:page + p_rows]

        context = {
            "title": "ギルド一覧",
            "username": username,
            "my_user": my_user,
            "guilds": paginated_guilds,
            "page": page,
            "p_rows": p_rows,
            "total_guilds": total_guilds,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("guild_list.html", context, cookies_to_set)

    # 2. ギルド詳細
    elif mode == "detail":
        code = FORM.get("g")
        if not code or code not in guild_data.get("guilds", {}):
            error("指定されたギルドが存在しません。")

        info = guild_data["guilds"][code]

        # メンバーリストの抽出
        members = []
        for i, u in enumerate(users_index):
            if u.get("guild") == code:
                m_item = u.copy()
                m_item["idx"] = i  # 元のインデックス
                members.append(m_item)

        # 点数(point または rank)の降順でソート
        members.sort(key=lambda x: x.get("point", x.get("rank", 0)), reverse=True)

        # ページネーション
        try:
            page = int(FORM.get("pg", "0"))
        except ValueError:
            page = 0
        p_rows = 15
        total_members = len(members)
        paginated_members = members[page:page + p_rows]

        # 団長・軍師の名前取得
        leader_name = "不在"
        advisor_name = "不在"
        for u in users_index:
            if u.get("id") == info.get("leader"):
                leader_name = u.get("shopname", "")
            if u.get("id") == info.get("military_advisor"):
                advisor_name = u.get("shopname", "")

        context = {
            "title": f"ギルド詳細 - {info['name']}",
            "username": username,
            "my_user": my_user,
            "guild_code": code,
            "guild": info,
            "leader_name": leader_name,
            "advisor_name": advisor_name,
            "members": paginated_members,
            "page": page,
            "p_rows": p_rows,
            "total_members": total_members,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("guild_detail.html", context, cookies_to_set)

    # 3. 結成・設定変更フォーム
    elif mode in ("build_form", "edit_form"):
        if not my_user:
            error("ログインしてください。")

        if mode == "build_form":
            if my_user.get("guild"):
                error("すでにギルドに所属しています。")
            if my_user.get("dignity", 0) < 16:  # 侯爵以上
                error("ギルドを結成するには侯爵以上の爵位（16ポイント）が必要です。")

            context = {
                "title": "ギルド結成宣言",
                "username": username,
                "my_user": my_user,
                "mode": "build",
                "csrf_token": session.get("csrf_token", "")
            }
        else:
            g_code = my_user.get("guild")
            if not g_code or g_code not in guild_data["guilds"]:
                error("ギルドに所属していません。")

            info = guild_data["guilds"][g_code]
            if info.get("leader") != my_user.get("id"):
                error("ギルド設定を変更できるのは団長のみです。")

            # 軍師任命候補（自ギルドメンバー全員）のリストを取得
            members = []
            for u in users_index:
                if u.get("guild") == g_code:
                    members.append({
                        "id": u.get("id"),
                        "shopname": u.get("shopname")
                    })

            context = {
                "title": "ギルド執務室",
                "username": username,
                "my_user": my_user,
                "mode": "edit",
                "guild_code": g_code,
                "guild": info,
                "members": members,
                "csrf_token": session.get("csrf_token", "")
            }
        print_html("guild_build.html", context, cookies_to_set)

    # 4. 人事・入団許可
    elif mode == "admin_form":
        if not my_user:
            error("ログインしてください。")
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        is_leader = info.get("leader") == my_user.get("id")
        is_advisor = info.get("military_advisor") == my_user.get("id")
        if not (is_leader or is_advisor):
            error("人事権限がありません（団長または軍師のみ可能）。")

        # 肩書き命名・除名対象：同じギルドのメンバー
        members = []
        for u in users_index:
            if u.get("guild") == g_code:
                members.append({
                    "id": u.get("id"),
                    "shopname": u.get("shopname")
                })

        # 入団許可対象：ギルド無所属で、かつまだ許可を出していない他プレイヤー
        already_permitted = {e["id"] for e in guild_data.get("entries", []) if e["guild"] == g_code}
        non_guild_players = []
        for u in users_index:
            if not u.get("guild") and u.get("id") != my_user.get("id") and u.get("id") not in already_permitted:
                non_guild_players.append({
                    "id": u.get("id"),
                    "shopname": u.get("shopname")
                })

        # 現在このギルドが出している入団許可エントリ
        my_entries = []
        now = time.time()
        for e in guild_data.get("entries", []):
            if e["guild"] == g_code:
                # ユーザー名を検索
                target_shopname = "不明"
                for u in users_index:
                    if u.get("id") == e["id"]:
                        target_shopname = u.get("shopname", "")
                        break
                time_left = max(0, int(e["tm"] - now))
                my_entries.append({
                    "id": e["id"],
                    "shopname": target_shopname,
                    "time_left": f"{time_left // 3600}時間{(time_left % 3600) // 60}分"
                })

        context = {
            "title": "ギルド人事・入団許可",
            "username": username,
            "my_user": my_user,
            "guild_code": g_code,
            "guild": info,
            "members": members,
            "non_guild_players": non_guild_players,
            "my_entries": my_entries,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("guild_admin.html", context, cookies_to_set)

    # 5. 退団確認
    elif mode == "leave_form":
        if not my_user:
            error("ログインしてください。")
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]

        context = {
            "title": "ギルド退団手続",
            "username": username,
            "my_user": my_user,
            "guild": info,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("guild_leave.html", context, cookies_to_set)

    # 6. ギルドBBS (作戦室)
    elif mode == "bbs":
        if not my_user:
            error("ログインしてください。")
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        bbs_posts = info.get("bbs", [])

        # ページネーション (1ページ10件)
        try:
            page = int(FORM.get("pg", "0"))
        except ValueError:
            page = 0
        p_rows = 10
        total_posts = len(bbs_posts)
        paginated_posts = bbs_posts[page:page + p_rows]

        context = {
            "title": f"作戦室 - {info['name']}",
            "username": username,
            "my_user": my_user,
            "guild": info,
            "guild_code": g_code,
            "posts": paginated_posts,
            "page": page,
            "p_rows": p_rows,
            "total_posts": total_posts,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("guild_bbs.html", context, cookies_to_set)

    # 7. 探偵室
    elif mode == "spy":
        if not my_user:
            error("ログインしてください。")
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]

        # 情報収集レベルの計算
        lv = int(info.get("money", 0) / 111000)
        lv = max(1, min(200, lv))

        global_logs = guild_data.get("global_logs", [])
        # レベルの数だけログをロード
        my_logs = global_logs[:lv]

        # 表示件数のページネーション
        try:
            page = int(FORM.get("pg", "0"))
        except ValueError:
            page = 0
        p_rows = 15
        total_logs = len(my_logs)
        paginated_logs = my_logs[page:page + p_rows]

        # 匿名化判定用の処理
        display_logs = []
        for l in paginated_logs:
            log_item = l.copy()
            # レベルが20以下の場合は実名を隠蔽
            if lv <= 20:
                log_item["shopname"] = "？？？？？？"
            display_logs.append(log_item)

        context = {
            "title": f"探偵室 - {info['name']}",
            "username": username,
            "my_user": my_user,
            "guild": info,
            "lv": lv,
            "logs": display_logs,
            "page": page,
            "p_rows": p_rows,
            "total_logs": total_logs,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("guild_spy.html", context, cookies_to_set)

    else:
        error("無効なモードです。")

# -----------------
# POST アクション制御
# -----------------
def guild_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    username = session.get("username", "")
    if not username:
        error("ログインしてください。")

    action = FORM.get("action")
    if not action:
        error("不正なリクエストです。")

    # ギルドデータとユーザーデータのロード
    from sub_def.file_ops import load_users_index, load_user_full, save_user_full
    try:
        users_index = load_users_index()
        my_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")
    guild_data = load_guild_data(GUILD_JSON_PATH, GUILD_LOCK_DIR)

    if not my_user:
        error("ユーザーデータが見つかりません。")

    my_user_idx = -1
    for i, u in enumerate(users_index):
        if u.get("name") == username:
            my_user_idx = i
            break

    now_time = int(time.time())

    # 1. 新規結成
    if action == "build":
        if my_user.get("guild"):
            error("すでにギルドに所属しています。")
        if my_user.get("dignity", 0) < 16:
            error("ギルドを結成するには侯爵以上の爵位が必要です。")

        form = GuildBuildForm(DummyMultiDict(FORM))
        if not form.validate():
            # 最初のエラーを取得して表示
            err_msg = next(iter(form.errors.values()))[0]
            error(err_msg)

        code = form.code.data
        if code in guild_data["guilds"]:
            error("既に存在するギルドコードです。別のコードを指定してください。")

        # 画像ファイルのアップロード確認
        upfile = FORM.get("upfile")
        if not upfile or not getattr(upfile, "filename", None):
            error("ギルド結成には画像ファイル(gif)が必須です。")

        if not upfile.type or "gif" not in upfile.type.lower():
            error(f"gif形式の画像ファイルのみアップロードできます（検出: {upfile.type}）")

        # 画像ファイルの保存
        guild_img_dir = os.path.join(PROJECT_ROOT, "image", "guild")
        os.makedirs(guild_img_dir, exist_ok=True)
        img_path = os.path.join(guild_img_dir, f"{code}.gif")
        
        try:
            with open(img_path, "wb") as f:
                f.write(upfile.value)
        except Exception as e:
            error(f"画像のアップロード保存に失敗しました: {e}")

        # ギルドデータ作成
        new_guild = {
            "name": form.name.data,
            "shortname": form.shortname.data,
            "dealrate": form.dealrate.data,
            "feerate": form.feerate.data,
            "member": form.member.data,
            "comment": form.comment.data,
            "appeal": form.appeal.data,
            "needed": form.needed.data,
            "url": form.url.data or "",
            "leader": my_user.get("id"),
            "leadt": "main_town",
            "military_advisor": None,
            "money": 0,
            "in": 0,
            "out": 0,
            "atk": 100,
            "def": 100,
            "bbs": []
        }

        guild_data["guilds"][code] = new_guild
        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"ギルド「{form.name.data}」が結成されました。")

        # プレイヤー自身の所属を設定
        my_user["guild"] = code

        # 保存
        save_user_full(username, my_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "結成手続完了",
            "username": username,
            "message": f"ギルド「{form.name.data}」の結成が完了しました。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 2. 設定変更
    elif action == "edit":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        if info.get("leader") != my_user.get("id"):
            error("ギルド設定を変更できるのは団長のみです。")

        form = GuildEditForm(DummyMultiDict(FORM))
        if not form.validate():
            err_msg = next(iter(form.errors.values()))[0]
            error(err_msg)

        # 画像変更の確認
        upfile = FORM.get("upfile")
        if upfile and getattr(upfile, "filename", None):
            if not upfile.type or "gif" not in upfile.type.lower():
                error(f"gif形式の画像ファイルのみアップロードできます（検出: {upfile.type}）")

            guild_img_dir = os.path.join(PROJECT_ROOT, "image", "guild")
            os.makedirs(guild_img_dir, exist_ok=True)
            img_path = os.path.join(guild_img_dir, f"{g_code}.gif")
            try:
                with open(img_path, "wb") as f:
                    f.write(upfile.value)
            except Exception as e:
                error(f"画像のアップロード保存に失敗しました: {e}")

        # 軍師の更新
        advisor_id_str = FORM.get("military_advisor")
        if advisor_id_str:
            try:
                info["military_advisor"] = int(advisor_id_str)
            except ValueError:
                info["military_advisor"] = None
        else:
            info["military_advisor"] = None

        # 基本情報の更新
        info["name"] = form.name.data
        info["shortname"] = form.shortname.data
        info["dealrate"] = form.dealrate.data
        info["feerate"] = form.feerate.data
        info["member"] = form.member.data
        info["comment"] = form.comment.data
        info["appeal"] = form.appeal.data
        info["needed"] = form.needed.data
        info["url"] = form.url.data or ""

        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "設定更新完了",
            "username": username,
            "message": "ギルドの設定を更新しました。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 3. 退団
    elif action == "leave":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        if info.get("leader") == my_user.get("id"):
            error("団長は退団できません。他のメンバーに団長を交代するか、ギルドを解散してください。")

        verification = FORM.get("verify_leave", "").strip()
        if verification != "leave":
            error("確認のため 'leave' と入力してください。")

        # 肩書き命名の削除と所属クリア
        if "_so_e" in my_user.get("user", {}):
            del my_user["user"]["_so_e"]
        my_user["guild"] = ""

        # 軍師だった場合はその席をクリア
        if info.get("military_advisor") == my_user.get("id"):
            info["military_advisor"] = None

        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"ギルド「{info['name']}」から退団しました。")

        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "退団手続完了",
            "username": username,
            "message": f"ギルド「{info['name']}」から退団しました。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 4. 肩書き命名
    elif action == "member_name":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        is_leader = info.get("leader") == my_user.get("id")
        is_advisor = info.get("military_advisor") == my_user.get("id")
        if not (is_leader or is_advisor):
            error("人事権限がありません。")

        target_id_str = FORM.get("member_id")
        name_val = FORM.get("title_name", "").strip()
        if not target_id_str or not name_val:
            error("メンバーと肩書きを指定してください。")

        try:
            target_id = int(target_id_str)
        except ValueError:
            error("不正なメンバー選択です。")

        if len(name_val.encode("cp932", errors="replace")) > 20:
            error("肩書きは全角10文字（20バイト）以内にしてください。")

        # 対象ユーザーの検索
        target_user_idx = None
        for u in users_index:
            if u.get("id") == target_id:
                target_user_idx = u
                break

        if not target_user_idx or target_user_idx.get("guild") != g_code:
            error("指定されたユーザーは同じギルドのメンバーではありません。")

        target_user = load_user_full(target_user_idx["name"], users_index)
        if not target_user:
            error("叙任対象のユーザーが見つかりません。")

        # 肩書きを適用
        if "user" not in target_user:
            target_user["user"] = {}
        target_user["user"]["_so_e"] = name_val

        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"メンバー「{target_user['shopname']}」の肩書きを「{name_val}」に叙しました。")

        save_user_full(target_user_idx["name"], target_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "肩書き命名完了",
            "username": username,
            "message": f"メンバー「{target_user['shopname']}」の肩書きを「{name_val}」に設定しました。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 5. 除名処分
    elif action == "member_fire":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        is_leader = info.get("leader") == my_user.get("id")
        is_advisor = info.get("military_advisor") == my_user.get("id")
        if not (is_leader or is_advisor):
            error("除名権限がありません。")

        target_id_str = FORM.get("member_id")
        verification = FORM.get("verify_leave", "").strip()
        if not target_id_str:
            error("除名するメンバーを指定してください。")
        if verification != "leave":
            error("確認のため 'leave' と入力してください。")

        try:
            target_id = int(target_id_str)
        except ValueError:
            error("不正なメンバー選択です。")

        if target_id == info.get("leader"):
            error("団長を除名することはできません。")

        # 対象ユーザーの検索
        target_user_idx = None
        for u in users_index:
            if u.get("id") == target_id:
                target_user_idx = u
                break

        if not target_user_idx or target_user_idx.get("guild") != g_code:
            error("指定されたユーザーは同じギルドのメンバーではありません。")

        target_user = load_user_full(target_user_idx["name"], users_index)
        if not target_user:
            error("除名対象のユーザーが見つかりません。")

        # 肩書き削除、所属クリア
        if "_so_e" in target_user.get("user", {}):
            del target_user["user"]["_so_e"]
        target_user["guild"] = ""

        # 軍師だった場合はその席をクリア
        if info.get("military_advisor") == target_id:
            info["military_advisor"] = None

        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"メンバー「{target_user['shopname']}」をギルドから除名しました。")

        save_user_full(target_user_idx["name"], target_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "除名処分完了",
            "username": username,
            "message": f"メンバー「{target_user['shopname']}」を除名しました。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 6. 入団許可
    elif action == "permit_entry":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        is_leader = info.get("leader") == my_user.get("id")
        is_advisor = info.get("military_advisor") == my_user.get("id")
        if not (is_leader or is_advisor):
            error("人事権限がありません。")

        player_id_str = FORM.get("player_id")
        if not player_id_str:
            error("入団を許可するプレイヤーを指定してください。")

        try:
            player_id = int(player_id_str)
        except ValueError:
            error("不正な選択です。")

        # 既に許可が出ているかチェック
        for e in guild_data.get("entries", []):
            if e["id"] == player_id and e["guild"] == g_code:
                error("既にこのプレイヤーには入団許可を出しています。")

        # 対象プレイヤーが本当にギルド無所属か検証
        target_user = None
        for u in users_index:
            if u.get("id") == player_id:
                target_user = u
                break
        if not target_user:
            error("指定されたプレイヤーが存在しません。")
        if target_user.get("guild"):
            error("指定されたプレイヤーはすでに他のギルドに所属しています。")

        # 有効期限 2日後
        entry_item = {
            "id": player_id,
            "guild": g_code,
            "tm": now_time + 2 * 86400
        }
        guild_data["entries"].append(entry_item)

        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "入団許可完了",
            "username": username,
            "message": f"「{target_user['shopname']}」の入団を許可しました。有効期限は48時間です。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 7. 入団
    elif action == "join":
        if my_user.get("guild"):
            error("すでにギルドに所属しています。")

        g_code = FORM.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("指定されたギルドが存在しません。")

        info = guild_data["guilds"][g_code]

        # 許可があるか確認 & エントリの消費
        has_permit = False
        valid_entries = []
        for e in guild_data.get("entries", []):
            if e["id"] == my_user.get("id") and e["guild"] == g_code and e["tm"] >= now_time:
                has_permit = True
            else:
                valid_entries.append(e)

        if not has_permit:
            error("入団許可が出ていないか、許可の有効期限が切れています。")

        guild_data["entries"] = valid_entries

        # 所属設定
        my_user["guild"] = g_code
        if "user" not in my_user:
            my_user["user"] = {}
        # 初期肩書きを設定
        my_user["user"]["_so_e"] = info.get("member", "会員")

        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"ギルド「{info['name']}」の新たな{info.get('member', '会員')}となりました。")

        save_user_full(username, my_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "入団手続完了",
            "username": username,
            "message": f"ギルド「{info['name']}」に入団しました。宜しくお願いします！"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 8. 寄付
    elif action == "fund":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]

        cnt1_str = FORM.get("cnt1", "0")
        cnt2_str = FORM.get("cnt2", "").strip()
        fund_str = cnt2_str if cnt2_str else cnt1_str

        try:
            fund_amount = int(fund_str)
        except ValueError:
            error("寄付金額には半角数字を入力してください。")

        if fund_amount <= 0:
            error("寄付金額は1ゴールド以上で指定してください。")

        # 資金制限 (最低でも手元に100,000ゴールドを残さねばならない)
        my_money = my_user.get("money", 0)
        if my_money - fund_amount < 100000:
            error("寄付後も最低100,000Gは自店の手元資金に残す必要があります。")

        # 資金移動
        my_user["money"] -= fund_amount
        my_user["paytoday"] = my_user.get("paytoday", 0) + fund_amount

        info["money"] = info.get("money", 0) + fund_amount
        info["in"] = info.get("in", 0) + fund_amount

        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"ギルド「{info['name']}」に {fund_amount:,}G 寄付しました。")

        save_user_full(username, my_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "寄付完了",
            "username": username,
            "message": f"ギルド「{info['name']}」に {fund_amount:,}G 寄付しました。ご協力感謝いたします。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 9. BBS 書き込み
    elif action == "bbs_post":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        message = FORM.get("msg", "").strip()

        if not message:
            error("メッセージを入力してください。")

        # 文字数制限（半角180文字）
        if len(message.encode("cp932", errors="replace")) > 180:
            error("メッセージが長すぎます（最大半角180文字、全角90文字まで）。")

        # 重複・連続投稿の検証
        bbs_posts = info.get("bbs", [])
        for p in bbs_posts:
            # 同一IDによる直近15分以内の同一内容重複チェック
            if p.get("id") == my_user.get("id"):
                if now_time - p.get("t", 0) < 900 and p.get("msg") == message:
                    error("重複投稿はできません。")
                # 10秒以内の連続投稿チェック
                if now_time - p.get("t", 0) < 10:
                    error(f"連続投稿はできません。あと {10 - (now_time - p.get('t', 0))} 秒お待ちください。")

        # 新規発言オブジェクト
        next_no = 1
        if bbs_posts:
            next_no = bbs_posts[0].get("no", 0) + 1

        new_post = {
            "no": next_no,
            "t": now_time,
            "icon": my_user.get("icon", 0),
            "town": "ギルド公館",
            "id": my_user.get("id"),
            "msg": message,
            "shopname": my_user.get("shopname", ""),
            "name": my_user.get("name", "")
        }

        bbs_posts.insert(0, new_post)
        info["bbs"] = bbs_posts[:20]  # 最新20件に制限

        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        # BBS画面へリダイレクト
        redirect(f"action.py?mode=guild&mode=bbs")

    # 10. 軍備増強
    elif action == "force":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]
        is_leader = info.get("leader") == my_user.get("id")
        is_advisor = info.get("military_advisor") == my_user.get("id")
        if not (is_leader or is_advisor):
            error("軍備増強権限がありません。")

        if not my_user.get("user", {}).get("_so_e"):
            error("肩書きが設定されていないと実行できません。")

        # 行動時間チェック (3時間消費)
        usetime = 3 * 3600
        available_time = now_time - my_user.get("time", now_time)
        if available_time < usetime:
            error("行動時間が足りません（3時間必要です）。")

        if info.get("atk", 100) > 990:
            error("軍備増強の必要がありません（すでに攻撃力は最大水準に達しています）。")

        # ギルド資金の 1/4 を消費
        cost = int(info.get("money", 0) / 4)
        if cost <= 0:
            error("ギルド資金が不足しています。")

        info["money"] -= cost
        # 攻撃力強化 (25,000ゴールドにつき +1。最大1000)
        add_atk = int(cost / 25000)
        info["atk"] = min(1000, info.get("atk", 100) + add_atk)

        # 在庫時間を消費
        my_user["time"] = my_user.get("time", now_time) + usetime

        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"ギルド「{info['name']}」の軍備を増強しました（消費：{cost:,}G、攻撃力上昇：+{add_atk}）。")

        save_user_full(username, my_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        context = {
            "title": "軍備増強完了",
            "username": username,
            "message": f"ギルドの攻撃力を増強しました（現在値: {info['atk']}）。"
        }
        print_html("guild_success.html", context, cookies_to_set)

    # 11. ギルド襲撃 (ブレイク)
    elif action == "break":
        g_code = my_user.get("guild")
        if not g_code or g_code not in guild_data["guilds"]:
            error("ギルドに所属していません。")

        info = guild_data["guilds"][g_code]

        if not my_user.get("user", {}).get("_so_e"):
            error("肩書きが設定されていないと実行できません。")

        # 行動時間チェック
        usetime = 3 * 3600
        available_time = now_time - my_user.get("time", now_time)
        if available_time < usetime:
            error("行動時間が足りません（3時間必要です）。")

        target_code = FORM.get("tg")
        if not target_code or target_code not in guild_data["guilds"]:
            error("攻撃対象のギルドを指定してください。")
        if target_code == g_code:
            error("自ギルドを攻撃することはできません。")

        target_info = guild_data["guilds"][target_code]

        # 標的ギルドの資金が自ギルドの資金より多いか確認
        if target_info.get("money", 0) <= info.get("money", 0):
            error("自ギルドより資金が少ないギルドへ攻撃することはできません。")

        # 在庫時間の消費
        my_user["time"] = my_user.get("time", now_time) + usetime

        import random
        # 戦闘パワー差計算
        powerdeg = info.get("atk", 100) - target_info.get("def", 100) + random.randint(0, 49)

        # 自ギルドの攻撃力は 1 割減退、標的ギルドの防御力は 2 割減退
        info["atk"] = int(info.get("atk", 100) * 9 / 10)
        target_info["def"] = int(target_info.get("def", 100) * 4 / 5)

        if powerdeg <= 0:
            # 防御され失敗
            push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), f"ギルド「{info['name']}」が「{target_info['name']}」を襲撃しましたが、防衛されました！")
            
            save_user_full(username, my_user)
            save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

            error(f"「{target_info['name']}」の防衛力に阻まれ、襲撃は失敗しました。")

        # 襲撃成功、資金強奪
        attack_amount = int((target_info.get("money", 0) + 1000000) * powerdeg / 1600)
        if attack_amount <= 0:
            attack_amount = 0

        target_info["money"] -= attack_amount
        target_info["out"] = target_info.get("out", 0) + attack_amount

        # 実行者の報奨金 (強奪した資金の1割 + 1,000ゴールド)
        income = int(attack_amount / 10) + 1000
        my_user["money"] += income
        my_user["saletoday"] = my_user.get("saletoday", 0) + income

        # 残りの9割が自ギルドの資金へ
        guild_gain = int(attack_amount * 9 / 10)
        info["money"] = info.get("money", 0) + guild_gain
        info["in"] = info.get("in", 0) + guild_gain

        log_msg = f"ギルド「{info['name']}」のブレイク！ 「{target_info['name']}」から {attack_amount:,}G を奪取しました！"
        push_global_log(guild_data, my_user.get("id"), my_user.get("shopname"), log_msg)

        # 標的ギルドが滅亡したか判定
        destroyed = False
        if target_info.get("money", 0) < 0:
            # ギルド滅亡
            destroyed = True
            # ギルドの画像を削除
            img_path = os.path.join(PROJECT_ROOT, "image", "guild", f"{target_code}.gif")
            if os.path.exists(img_path):
                try:
                    os.remove(img_path)
                except Exception:
                    pass

            # 所属メンバーのクリア
            for u_idx in users_index:
                if u_idx.get("guild") == target_code:
                    u_full = load_user_full(u_idx["name"], users_index)
                    if u_full:
                        u_full["guild"] = ""
                        if "_so_e" in u_full.get("user", {}):
                            del u_full["user"]["_so_e"]
                        save_user_full(u_idx["name"], u_full)

            del guild_data["guilds"][target_code]

            # 自ギルドの防御力が 1.5 倍強化
            info["def"] = min(1000, int(info.get("def", 100) * 3 / 2))

            dest_msg = f"ギルド「{target_info['name']}」は資金が尽きて滅びました。"
            push_global_log(guild_data, 0, "★システム", dest_msg)

        save_user_full(username, my_user)
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

        msg = f"襲撃に成功し、相手ギルドから {attack_amount:,}G を奪い取りました！<br>"
        msg += f"功績報酬として、あなたの個人資金に {income:,}G が加算されました。"
        if destroyed:
            msg += f"<br><strong>相手ギルド「{target_info['name']}」は滅びました！</strong>"

        context = {
            "title": "ブレイク成功",
            "username": username,
            "message": msg
        }
        print_html("guild_success.html", context, cookies_to_set)

    else:
        error("無効なアクションです。")
