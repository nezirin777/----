#!D:\Python\Python314\python.exe
import sys
import os
import importlib
import cgi

# 文字コード再設定
sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.append(PROJECT_ROOT)

from sub_def.crypto import get_session, verify_csrf_token, refresh_csrf_token, create_session_cookie
from sub_def.utils import error, redirect, print_html
from sub_def.file_ops import load_system_data, save_system_data, SYSTEM_LOCK_DIR

# モードとモジュール/関数のマッピング
FUNCTION_MAP = {
    "new_form": ("cgi_py.user.new", "new_shop_form_view"),
    "new_register": ("cgi_py.user.new", "register_new_shop"),
    "my_page": ("cgi_py.user.main", "my_page_view"),
    "comment": ("cgi_py.user.main", "update_comment"),
    "login": ("cgi_py.user.new", "login_shop"), # ログインアクション
    "logout": ("cgi_py.user.new", "logout_shop"), # ログアウトアクション
    "stock": ("cgi_py.shop.stock", "stock_view"),
    "buy": ("cgi_py.shop.buy", "buy_view"),
    "buy_action": ("cgi_py.shop.buy", "buy_action"),
    "market": ("cgi_py.shop.buy", "market_view"),
    "showcase": ("cgi_py.shop.showcase", "showcase_view"),
    "showcase_detail": ("cgi_py.shop.showcase", "showcase_detail_view"),
    "item_detail": ("cgi_py.shop.item", "item_detail_view"),
    "showcase_action": ("cgi_py.shop.showcase", "showcase_action"),
    "town": ("cgi_py.user.town", "town_view"),
    "hometown": ("cgi_py.user.town", "hometown_view"),
    "sweep": ("cgi_py.shop.sweep", "sweep_view"),
    "sweep_action": ("cgi_py.shop.sweep", "sweep_action"),
    "other": ("cgi_py.user.other", "other_view"),
    "other_action": ("cgi_py.user.other", "other_action"),
    "balance": ("cgi_py.shop.balance", "balance_view"),
    "library": ("cgi_py.user.library", "library_view"),
    "bbs": ("cgi_py.user.bbs", "bbs_view"),
    "bbs_action": ("cgi_py.user.bbs", "bbs_action"),
    "letter": ("cgi_py.user.letter", "letter_view"),
    "letter_action": ("cgi_py.user.letter", "letter_action"),
    "dwarf": ("cgi_py.shop.dwarf", "dwarf_view"),
    "dwarf_action": ("cgi_py.shop.dwarf", "dwarf_action"),
    "req": ("cgi_py.user.req", "req_view"),
    "req_action": ("cgi_py.user.req", "req_action"),
    "slime": ("cgi_py.shop.slime", "slime_view"),
    "slime_action": ("cgi_py.shop.slime", "slime_action"),
    "guild": ("cgi_py.shop.guild", "guild_view"),
    "guild_action": ("cgi_py.shop.guild", "guild_action"),
    "item_m": ("cgi_py.shop.item", "item_m_view"),
    "item_s": ("cgi_py.shop.item", "item_s_action"),
    # 第十フェーズ：移動・領主・荘園機能
    "move": ("cgi_py.shop.move", "move_view"),
    "move_f": ("cgi_py.shop.move", "move_form_view"),
    "move_s": ("cgi_py.shop.move", "move_action"),
    "lord": ("cgi_py.shop.lord", "lord_view"),
    "lord_f": ("cgi_py.shop.lord", "lord_form_view"),
    "lord_s": ("cgi_py.shop.lord", "lord_action"),
    "manor": ("cgi_py.shop.manor", "manor_view"),
    "manor_f": ("cgi_py.shop.manor", "manor_form_view"),
    "manor_m": ("cgi_py.shop.manor", "manor_seed_view"),
    "manor_r": ("cgi_py.shop.manor", "manor_sell_action"),
    "manor_s": ("cgi_py.shop.manor", "manor_buy_action"),
    # 第十一フェーズ：宮殿・おねだり（住宅・結婚）機能
    "palace": ("cgi_py.shop.palace", "palace_view"),
    "palace-s": ("cgi_py.shop.palace", "palace_action"),
    "bride": ("cgi_py.shop.bride", "bride_view"),
    "bride_action": ("cgi_py.shop.bride", "bride_action"),
    # 第十二フェーズ：ウィスパー（ささやき）機能
    "wis": ("cgi_py.shop.wis", "wis_view"),
    "wis_action": ("cgi_py.shop.wis", "wis_action"),
    # 第十三フェーズ：管理室・新聞機能
    "log": ("cgi_py.user.log", "log_view"),
    "admin": ("cgi_py.shop.admin", "admin_view"),
    "admin_action": ("cgi_py.shop.admin", "admin_action"),
    # 第十五フェーズ：防衛軍（傭兵・反乱）機能
    "army": ("cgi_py.shop.army", "army_view"),
    "army-s": ("cgi_py.shop.army", "army_action"),
    # 第十六フェーズ：他店舗一覧・商品カタログ・市場調査機能
    "shop-a": ("cgi_py.shop.directory", "shop_a_view"),
    "shop-b": ("cgi_py.shop.directory", "shop_b_view"),
    "shop-c": ("cgi_py.shop.directory", "shop_c_view"),
}

def main() -> None:
    # フォームデータの取得
    form = cgi.FieldStorage()
    FORM = {}
    for k in form.keys():
        fileitem = form[k]
        if isinstance(fileitem, list):
            FORM[k] = form.getfirst(k)
        elif getattr(fileitem, "filename", None):
            FORM[k] = fileitem
        else:
            FORM[k] = form.getfirst(k)

    # モード判定 (mode または key パラメータ)
    mode = FORM.get("mode") or FORM.get("key")
    if not mode:
        mode = "my_page"

    if mode not in FUNCTION_MAP:
        error(f"無効なモードです: {mode}")

    # セッション取得
    session = get_session()
    cookies_to_set = []

    # メンテナンスチェック
    system_data = load_system_data()
    if system_data.get("maintenance", False):
        if mode not in ("admin", "admin_action"):
            if not session or session.get("username") != "soldoutadmin":
                print_html("maintenance.html", {"title": "メンテナンス中"}, cookies_to_set)
                return

    # 自動ターン進行
    from exLock import exLock
    from cgi_py.user.turn import process_turn

    sys_lock = exLock(SYSTEM_LOCK_DIR)
    if sys_lock.lock():
        try:
            # 最新データをロード
            system_data = load_system_data()
            process_turn(system_data)
            save_system_data(system_data)
        finally:
            sys_lock.unlock()

    # セッションがない場合の初期化 (新規開店画面やログイン画面等でのCSRF用)
    if not session:
        import secrets
        import time
        # 匿名一時セッションを自前で作成 (username は空文字列)
        session = {
            "username": "",
            "session_id": secrets.token_hex(16),
            "csrf_token": secrets.token_hex(16),
            "expires": time.time() + 3600 * 24 * 7
        }
        cookie_str = refresh_csrf_token(session)
        cookies_to_set.append(cookie_str)

    # ログイン必須チェック
    needs_session = mode not in ("new_form", "new_register", "login", "town", "library", "bbs", "bbs_action", "req", "slime", "guild", "log", "admin", "admin_action", "shop-a", "shop-b", "shop-c")
    if needs_session:
        if not session or not session.get("username"):
            # ログインしていない場合はトップページへリダイレクト
            redirect("index.py")

    # POST 時の CSRF 検証
    is_post = os.environ.get("REQUEST_METHOD", "GET").upper() == "POST"
    
    if is_post:
        # ログアウト時はCSRF検証をスキップしてもよいが、基本は検証する
        form_csrf = FORM.get("s") or FORM.get("csrf_token")
        if not verify_csrf_token(form_csrf, session):
            error("CSRFトークンが無効または有効期限切れです。ページを再読み込みしてください。")
        
        # POST処理成功後に再利用を防ぐために再生成
        if session:
            csrf_cookie = refresh_csrf_token(session)
            cookies_to_set.append(csrf_cookie)

    # 個別モジュールの遅延インポートと実行
    module_path, func_name = FUNCTION_MAP[mode]
    try:
        module = importlib.import_module(module_path)
        func = getattr(module, func_name)
        func(FORM, session, cookies_to_set)
    except Exception as e:
        import traceback
        error_msg = f"システムエラーが発生しました: {e}<br><pre>{traceback.format_exc()}</pre>"
        error(error_msg)

if __name__ == "__main__":
    main()
