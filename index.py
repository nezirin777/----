#!D:\Python\Python314\python.exe

import sys
import os
import time

# 文字コード再設定
sys.stdout.reconfigure(encoding="utf-8")

# パスを通す
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.append(PROJECT_ROOT)

from sub_def.file_ops import load_system_data, save_system_data, load_users_index, SYSTEM_LOCK_DIR
from sub_def.crypto import get_session
from sub_def.utils import print_html, redirect

def calculate_point(user: dict) -> int:
    """
    Perl版 GetDTPoint 互換のポイント計算
    """
    rank = user.get("rank", 0)
    profitstock = user.get("profitstock", 0)
    saletoday = user.get("saletoday", 0)
    taxtoday = user.get("taxtoday", 0)
    paytoday = user.get("paytoday", 0)
    rankingcount = user.get("rankingcount", 0)
    
    p = (profitstock * 3 + saletoday - taxtoday - paytoday) / 500000.0 + 1.0
    r = 0.5 + (5.0 / (rankingcount + 10.0))
    
    if p > 10.0:
        p = 15.0 - (50.0 / p)
    elif p < 1.0:
        # ゼロ除算防止
        if p == 2.0:
            p = 1.99
        p = 1.0 / (2.0 - p)
        
    return int(rank * r * p)

def get_ranking(users: list[dict], limit: int = 5) -> list[dict]:
    """
    ポイント順にランキングをソートして取得
    """
    ranked_users = []
    for user in users:
        u_copy = user.copy()
        u_copy["calculated_point"] = user.get("point", user.get("rank", 0))
        
        # 移行用フォールバック: インデックスに money がない場合は詳細からロード
        if "money" not in u_copy or u_copy["money"] is None:
            from sub_def.file_ops import load_user_detail
            detail = load_user_detail(u_copy["name"])
            if detail:
                u_copy["money"] = detail.get("money", 0)
            else:
                u_copy["money"] = 0
                
        ranked_users.append(u_copy)
    
    # ポイント降順でソート
    ranked_users.sort(key=lambda x: x["calculated_point"], reverse=True)
    return ranked_users[:limit]

def main() -> None:
    session = get_session()
    cookies_to_set = []

    # すでにログイン済みセッションがあれば店長室へ
    if session and session.get("username"):
        redirect("action.py?mode=my_page")

    # セッションがない場合の初期化 (ログイン用のCSRFトークン発行のため)
    if not session:
        import secrets
        from sub_def.crypto import refresh_csrf_token
        session = {
            "username": "",
            "session_id": secrets.token_hex(16),
            "csrf_token": secrets.token_hex(16),
            "expires": time.time() + 3600 * 24 * 7
        }
        cookie_str = refresh_csrf_token(session)
        cookies_to_set.append(cookie_str)

    # データロード
    system_data = load_system_data()
    
    # メンテナンスチェック
    if system_data.get("maintenance", False):
        if not session or session.get("username") != "soldoutadmin":
            print_html("maintenance.html", {"title": "メンテナンス中"}, cookies_to_set)
            return

    # 自動ターン進行
    from exLock import exLock
    from cgi_py.user.turn import process_turn
    
    sys_lock = exLock(SYSTEM_LOCK_DIR)
    if sys_lock.lock():
        try:
            # ロック獲得後に最新データで処理
            system_data = load_system_data()
            process_turn(system_data)
            save_system_data(system_data)
        finally:
            sys_lock.unlock()

    # ターン進行後の最新インデックスを読み込む
    users_index = load_users_index()

    # 各種パラメータ取得
    max_user = 50
    user_count = len(users_index)
    remaining_slots = max_user - user_count
    
    # ランキング取得
    top_ranking = get_ranking(users_index, limit=5)

    # テンプレートに渡すコンテキスト
    context = {
        "title": "商人物語",
        "user_count": user_count,
        "max_user": max_user,
        "remaining_slots": remaining_slots,
        "top_ranking": top_ranking,
        "title_comment": "Python 3 CGIにリファクタリング移植された商人物語です。",
        "csrf_token": session.get("csrf_token", "")
    }

    # 画面描画
    print_html("index.html", context, cookies_to_set)

if __name__ == "__main__":
    main()
