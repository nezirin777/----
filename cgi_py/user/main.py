import os
import sys
import time
from sub_def.validation import CommentForm, DummyMultiDict
from sub_def.file_ops import load_data_atomically, save_data_atomically
from sub_def.utils import print_html, error, redirect
from sub_def.crypto import refresh_csrf_token

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_dignity_info(dignity_point: int) -> dict:
    """
    爵位ポイントから爵位の名前と画像パスを返す
    """
    dig_points = [0, 1, 2, 4, 8, 16, 32]
    dignity_names = ["平民", "士爵", "子爵", "伯爵", "侯爵", "公爵", "大公"]
    
    num = 0
    for i, pt in enumerate(dig_points):
        if i == 0:
            continue
        if dignity_point < pt:
            break
        num = i
        
    return {
        "name": dignity_names[num] if num > 0 else "平民",
        "image": f"./image/dig{num}.png" if num > 0 else ""
    }

def get_time_hms(seconds: int) -> str:
    """
    秒数を H:M:S 表記に変換
    """
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

def my_page_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    店長室メイン画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    from sub_def.file_ops import load_users_index, load_user_full
    try:
        users_index = load_users_index()
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    # ユーザーを検索し、ランキング順位も同時に計算
    # インデックスの point にすでにポイントが入っているため、それでソートする
    users_index.sort(key=lambda x: x.get("point", x.get("rank", 0)), reverse=True)
    
    rank_idx = -1
    for idx, u in enumerate(users_index):
        if u.get("name") == username:
            rank_idx = idx + 1
            break

    try:
        target_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"詳細データロードに失敗しました: {e}")

    if not target_user:
        error("セッションのユーザーが見つかりません。再度ログインしてください。")

    # ささやき (wis) の確認とクリア
    wis_msg = target_user.get("wis", "")
    if wis_msg:
        from exLock import exLock
        from sub_def.file_ops import USERS_DETAIL_LOCK_DIR, save_user_full
        lock = exLock(USERS_DETAIL_LOCK_DIR)
        if lock.lock():
            try:
                curr_user = load_user_full(username)
                if curr_user:
                    curr_user["wis"] = ""
                    save_user_full(username, curr_user)
            finally:
                lock.unlock()

    # 行動残り時間計算
    now = time.time()
    time_diff = now - target_user.get("time", now)
    
    max_stock_time = 72 * 3600  # 72時間
    is_cooltime = False
    time_str = ""

    if time_diff < 0:
        # 行動可能になるまでの残り時間
        is_cooltime = True
        time_str = get_time_hms(int(-time_diff))
    else:
        # 持ち時間
        stock_time = int(time_diff)
        if stock_time > max_stock_time:
            stock_time = max_stock_time
        time_str = get_time_hms(stock_time)

    # 爵位
    dignity_info = get_dignity_info(target_user.get("dignity", 0))

    # 人気（プログレスバー用の %）
    popularity_percent = target_user.get("rank", 0) // 100
    if popularity_percent > 100:
        popularity_percent = 100

    # ごみ
    trush = target_user.get("trush", 0)
    garbage_percent = min(100, trush // 50000)
    # ラベル
    if garbage_percent < 20:
        garbage_label = "綺麗"
    elif garbage_percent < 40:
        garbage_label = "清潔"
    elif garbage_percent < 60:
        garbage_label = "普通"
    elif garbage_percent < 80:
        garbage_label = "不潔"
    else:
        garbage_label = "汚屋敷"

    # 陳列棚数、所持アイテム数など
    showcase_count = target_user.get("showcasecount", 1)
    showcase_list = target_user.get("showcase", [])
    user_items = target_user.get("item", [])

    # ヘルパーとお客さんドットキャラ情報
    chara_info = get_shop_chara_info(target_user, user_items, showcase_list)

    # 未読手紙の取得
    from sub_def.file_ops import LETTER_JSON_PATH, LETTER_LOCK_DIR
    never_r = 0
    try:
        from sub_def.file_ops import load_data_atomically
        letter_data = load_data_atomically(LETTER_JSON_PATH, LETTER_LOCK_DIR)
        if letter_data:
            my_id = target_user.get("id")
            for l in letter_data.get("letters", []):
                if l.get("to_id") == my_id and not l.get("to_deleted", False) and not l.get("is_read", False):
                    never_r += 1
    except Exception:
        pass

    # お手伝いのアドバイス吹き出し判定
    has_showcase_items = False
    for item_id in showcase_list:
        if item_id > 0:
            stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            if stock > 0:
                has_showcase_items = True
                break

    if never_r > 0:
        help_message = f"店長、新しいお手紙が {never_r} 通届いています。郵便箱を開いてみてね。"
    elif now - target_user.get("foundation", now) < 10800:
        help_message = "はじめまして。お店のお手伝いをしてます。まずは図書館で[ゲームのルール]を読んでみませんか？"
    elif target_user.get("trush", 0) > 4000000:
        help_message = "店長、大変です。お店のゴミが溜まっています。そろそろお掃除しましょう。"
    elif not has_showcase_items:
        help_message = "店長、売る物がなくなってしまっています。倉庫に在庫を並べるか、市場へ仕入れに行きましょう。"
    else:
        help_message = "店長、お疲れ様です。お店は今のところ順調です。"

    help_kao = "./image/kao/kaohelp.png"

    # お店の出来事 (ログ) 抽出 (ReadLog相当)
    from sub_def.file_ops import load_logs
    user_logs = []
    try:
        all_logs = load_logs()
        my_id = target_user.get("id")
        my_shop = target_user.get("shopname", "")
        for log in all_logs:
            log_id = log.get("id", -1)
            msg = log.get("msg", "")
            if log_id == my_id or log_id == 0:
                if my_shop.lower() in msg.lower():
                    t_val = log.get("time", 0)
                    log["formatted_time"] = time.strftime("%m/%d %H:%M:%S", time.localtime(t_val))
                    user_logs.append(log)
        user_logs = user_logs[:15]  # 最新15件
    except Exception:
        pass

    context = {
        "title": "店長室",
        "username": username,
        "shopname": target_user.get("shopname", ""),
        "money": target_user.get("money", 0),
        "rank": rank_idx,
        "dignity_name": dignity_info["name"],
        "dignity_image": dignity_info["image"],
        "time_str": time_str,
        "is_cooltime": is_cooltime,
        "popularity_percent": popularity_percent,
        "garbage_percent": garbage_percent,
        "garbage_label": garbage_label,
        "comment": target_user.get("comment", ""),
        "icon": target_user.get("icon", 1),
        "showcase_count": showcase_count,
        "helper": chara_info["helper"],
        "chara_list": chara_info["chara_list"],
        "wis": wis_msg,
        "help_message": help_message,
        "help_kao": help_kao,
        "logs": user_logs,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("main.html", context, cookies_to_set)

def get_shop_chara_info(target_user: dict, user_items: list[int], showcase_list: list[int]) -> dict:
    """
    店長のヘルパーとお客さんキャラのドット絵・セリフ情報を生成する
    """
    has_showcase_items = False
    for item_id in showcase_list:
        if item_id > 0:
            stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            if stock > 0:
                has_showcase_items = True
                break

    now_hour_idx = int(time.time() / 3600) % 3
    
    helper = {}
    chara_list = []

    # 画像パスのプレフィックス
    img_prefix = "./image/map/"

    if not has_showcase_items:
        # 何も売っていない
        helper = {
            "img": f"{img_prefix}c-s0.png",
            "message": "在庫を切らしちゃってるんです。スミマセン…"
        }
        if now_hour_idx == 0:
            chara_list.append({
                "img": f"{img_prefix}c-s1.png",
                "message": "ありゃりゃ，何にも売ってないぞ。困った。"
            })
        elif now_hour_idx == 1:
            chara_list.append({
                "img": f"{img_prefix}c-s2.png",
                "message": "せっかく買いに来たのに何にもない…。どうしよう？"
            })
            chara_list.append({
                "img": f"{img_prefix}c-s3.png",
                "message": "しょうがないね。もうちょっと待ってみる？"
            })
        else:
            chara_list.append({
                "img": f"{img_prefix}c-s4.png",
                "message": "ねぇねぇお姉ちゃん，なんでここには何にもないの？"
            })
    else:
        # 売っている
        # job_id に応じたドット絵
        job_id = target_user.get("job", "0")
        helper = {
            "img": f"{img_prefix}c-s{job_id}.png",
            "message": "いらっしゃいませっ"
        }
        
        if now_hour_idx == 0:
            chara_list.append({
                "img": f"{img_prefix}c-s5.png",
                "message": "どれどれ。今日の買いどころは…"
            })
        elif now_hour_idx == 1:
            chara_list.append({
                "img": f"{img_prefix}c-s6.png",
                "message": "ん～，これくださいな。"
            })
        elif target_user.get("rank", 0) < 5500:
            chara_list.append({
                "img": f"{img_prefix}c-s7.png",
                "message": "うーん，そこそこ良い店ではあるんだけどね…"
            })
            chara_list.append({
                "img": f"{img_prefix}c-s8.png",
                "message": "もう一声っていう感じなのよねぇ…"
            })
        else:
            chara_list.append({
                "img": f"{img_prefix}c-s9.png",
                "message": "ここはなかなか良いところだな。"
            })
            chara_list.append({
                "img": f"{img_prefix}c-s10.png",
                "message": "そうじゃな。わしもよく寄る店じゃ。"
            })

    return {
        "helper": helper,
        "chara_list": chara_list
    }

def update_comment(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    コメント更新処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    form = CommentForm(DummyMultiDict(FORM))
    if not form.validate():
        error("コメントが長すぎるか、使用できない文字が含まれています。")

    new_cmt = form.cmt.data or ""

    from sub_def.file_ops import load_user_full, save_user_full
    try:
        user_full = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not user_full:
        error("ユーザーデータが見つかりません。")

    user_full["comment"] = new_cmt

    try:
        save_user_full(username, user_full)
    except Exception as e:
        error(f"コメントの更新に失敗しました: {e}")

    # 店長室へリダイレクト
    redirect("action.py?mode=my_page", cookies_to_set)
