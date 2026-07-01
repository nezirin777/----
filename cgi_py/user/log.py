import os
import sys
import time
from sub_def.file_ops import load_users_index, load_user_full, load_logs
from sub_def.utils import print_html, error, redirect
from cgi_py.shop.palace import get_dignity_title, get_dignity_img

def log_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    t_param = FORM.get("t")
    
    # ユーザーデータの全ロード (ランキング・入賞履歴用)
    users_index = load_users_index()
    
    # t=3, 4, 5 の場合はユーザーデータのソート・集計を行う
    if t_param in ("3", "4", "5"):
        users = []
        for item in users_index:
            full = load_user_full(item["name"], users_index)
            if full:
                # 必要なキーが欠落している場合のデフォルト値設定
                full["point"] = full.get("point") or 0
                full["dignity"] = full.get("dignity") or 0
                full["money"] = full.get("money") or 0
                full["rankingcount"] = full.get("rankingcount") or 0
                full["taxyesterday"] = full.get("taxyesterday") or 0
                full["costyesterday"] = full.get("costyesterday") or 0
                full["trush"] = full.get("trush") or 0
                full["rank"] = full.get("rank") or 5000
                users.append(full)

        # 3: 入賞履歴 (部門別1位)
        if t_param == "3":
            awards = {}
            if users:
                # 1. 最大優勝 (rankingcount が最大)
                awards["max_rank"] = max(users, key=lambda u: u["rankingcount"])
                # 2. 納税トップ (taxyesterday が最大)
                awards["max_tax"] = max(users, key=lambda u: u["taxyesterday"])
                # 3. 長者 (money が最大)
                awards["max_money"] = max(users, key=lambda u: u["money"])
                # 4. 貧民 (money が最小)
                awards["min_money"] = min(users, key=lambda u: u["money"])
                # 5. 仕入れ王 (costyesterday が最大)
                awards["max_cost"] = max(users, key=lambda u: u["costyesterday"])
                # 6. ポイ捨て王 (trush が最大)
                awards["max_trush"] = max(users, key=lambda u: u["trush"])
                # 7. 殿堂人気 (rank が最小、値が小さいほど上位)
                awards["popular"] = min(users, key=lambda u: u["rank"])
                # 8. 閑古鳥 (rank が最大)
                awards["unpopular"] = max(users, key=lambda u: u["rank"])
            else:
                awards = {
                    "max_rank": None, "max_tax": None, "max_money": None, "min_money": None,
                    "max_cost": None, "max_trush": None, "popular": None, "unpopular": None
                }

            context = {
                "title": "入賞履歴",
                "awards": awards,
                "t": 3,
                "username": session.get("username", "")
            }
            print_html("ranking_3.html", context, cookies_to_set)
            return

        # 4: 全体順位 (point 順)
        elif t_param == "4":
            # point 降順ソート
            users.sort(key=lambda u: u["point"], reverse=True)
            context = {
                "title": "全体順位",
                "users": users,
                "t": 4,
                "username": session.get("username", "")
            }
            print_html("ranking.html", context, cookies_to_set)
            return

        # 5: 爵位順位 (dignity 順)
        elif t_param == "5":
            # dignity 降順ソート
            users.sort(key=lambda u: u["dignity"], reverse=True)
            # 各自の爵位名とアイコンを設定
            for u in users:
                u["dignity_title"] = get_dignity_title(u["dignity"])
                u["dignity_img"] = get_dignity_img(u["dignity"])
            context = {
                "title": "爵位順位",
                "users": users,
                "t": 5,
                "username": session.get("username", "")
            }
            print_html("ranking_2.html", context, cookies_to_set)
            return

    # デフォルト: 全体ログ (速報ログ) の表示
    all_logs = load_logs()
    
    # 検索キーワードフィルタ
    word = FORM.get("word", "").strip()
    if word:
        all_logs = [log for log in all_logs if word.lower() in log.get("msg", "").lower()]

    # ターゲットユーザーIDフィルタ
    target_id_str = FORM.get("id", "").strip()
    target_id = None
    if target_id_str.isdigit():
        target_id = int(target_id_str)
        all_logs = [log for log in all_logs if log.get("id") == target_id]

    # ページネーション (1ページ50件)
    try:
        page = int(FORM.get("page", "1"))
    except ValueError:
        page = 1
    if page < 1:
        page = 1

    per_page = 50
    total_logs = len(all_logs)
    total_pages = (total_logs + per_page - 1) // per_page
    if total_pages == 0:
        total_pages = 1
    if page > total_pages:
        page = total_pages

    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    paginated_logs = all_logs[start_idx:end_idx]

    # 各ログの日時フォーマット変換
    for log in paginated_logs:
        t_val = log.get("time", 0)
        log["formatted_time"] = time.strftime("%m/%d %H:%M:%S", time.localtime(t_val))

    context = {
        "title": "新聞速報",
        "logs": paginated_logs,
        "word": word,
        "target_id": target_id_str,
        "page": page,
        "total_pages": total_pages,
        "total_logs": total_logs,
        "t": 1,
        "username": session.get("username", "")
    }
    print_html("log_view.html", context, cookies_to_set)
