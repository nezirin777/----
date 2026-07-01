import os
import sys
import time
from sub_def.file_ops import load_data_atomically, save_data_atomically, load_user_full
from sub_def.crypto import verify_password
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

KIND_LIST = ["(選択)", "アドバイス", "質問", "取引", "参考", "依頼", "意見", "雑談", "重要", "お祝い", "その他"]

def load_bbs_data(json_path: str, lock_dir: str) -> dict:
    """
    BBS データを読み込む。存在しなければ初期構造を返す。
    """
    data = load_data_atomically(json_path, lock_dir)
    if not data:
        data = {"next_id": 1, "posts": []}
    return data

def bbs_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    掲示板画面表示 (GET)
    """
    mode = FORM.get("mode") or "list"
    if mode == "bbs":
        mode = FORM.get("action") or "list"
    page_str = FORM.get("page", "0")
    try:
        page = int(page_str)
    except ValueError:
        page = 0

    json_path = os.path.join(PROJECT_ROOT, "data", "treebbs.json")
    lock_dir = os.path.join(PROJECT_ROOT, "data", "locks", "bbs_lock")
    
    bbs_data = load_bbs_data(json_path, lock_dir)
    posts = bbs_data.get("posts", [])

    username = session.get("username", "")

    # スレッド一覧 (list)
    if mode == "list":
        # 親発言 (reno == 0) のみを集約してページネーション
        threads = [p for p in posts if p.get("reno") == 0]
        p_tree = 10
        total_threads = len(threads)
        
        # 指定ページのスレッドを抽出
        start_idx = page
        end_idx = page + p_tree
        current_threads = threads[start_idx:end_idx]

        # 描画用に、各親発言に属する全返信ツリーを展開したリストを作成する
        display_posts = []
        for thread in current_threads:
            thread_id = thread.get("no")
            # 親を追加
            display_posts.append(thread)
            # その次の要素から、oya が同じで且つ reno != 0 のものを追加
            try:
                thread_idx = posts.index(thread)
                for p in posts[thread_idx + 1:]:
                    if p.get("oya") == thread_id and p.get("reno") != 0:
                        display_posts.append(p)
                    else:
                        break
            except ValueError:
                pass

        context = {
            "title": "掲示板",
            "username": username,
            "posts": display_posts,
            "page": page,
            "p_tree": p_tree,
            "total_threads": total_threads,
            "kind_list": KIND_LIST,
            "new_time": 24, # 24時間以内はNEWマーク
            "now": int(time.time()),
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("bbs_list.html", context, cookies_to_set)

    # 発言詳細表示 (msgview) または 返信フォーム
    elif mode in ("msgview", "formview"):
        no_str = FORM.get("no", "")
        selected_post = None
        related_posts = []

        if no_str.isdigit():
            no = int(no_str)
            for p in posts:
                if p.get("no") == no:
                    selected_post = p
                    break
        
        # 関連スレッド全体（ツリー）を抽出する
        if selected_post:
            oya_id = selected_post.get("oya")
            for p in posts:
                if p.get("oya") == oya_id:
                    related_posts.append(p)

        # Re: タイトルの自動生成
        res_sub = ""
        if selected_post:
            sub = selected_post.get("sub", "")
            if sub.startswith("Re^"):
                parts = sub.split(":", 1)
                num_str = parts[0][3:]
                try:
                    num = int(num_str) + 1
                    res_sub = f"Re^{num}:{parts[1]}"
                except ValueError:
                    res_sub = f"Re: {sub}"
            elif sub.startswith("Re:"):
                parts = sub.split(":", 1)
                res_sub = f"Re^2:{parts[1]}"
            else:
                res_sub = f"Re: {sub}"

        context = {
            "title": "掲示板 - 詳細",
            "username": username,
            "selected_post": selected_post,
            "related_posts": related_posts,
            "res_sub": res_sub,
            "kind_list": KIND_LIST,
            "page": page,
            "mode": mode,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("bbs_view.html", context, cookies_to_set)

    # 一括表示 (allread)
    elif mode == "allread":
        no_str = FORM.get("no", "")
        oya_id = None
        if no_str.isdigit():
            oya_id = int(no_str)

        related_posts = []
        if oya_id is not None:
            for p in posts:
                if p.get("oya") == oya_id:
                    related_posts.append(p)

        context = {
            "title": "掲示板 - 一括読込",
            "username": username,
            "posts": related_posts,
            "page": page,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("bbs_all.html", context, cookies_to_set)

    else:
        error("無効なモードです。")

def bbs_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    掲示板投稿・返信処理 (POST)
    """
    name = FORM.get("name", "").strip()
    sub = FORM.get("sub", "").strip()
    message = FORM.get("message", "").strip()
    smail_str = FORM.get("smail", "0") # 区分インデックス
    no_val = FORM.get("no", "new") # new または 返信先ポストID
    oya_val = FORM.get("oya", "") # 親スレッドID

    # バリデーション
    if not message:
        error("メッセージを入力してください。")
    if not sub:
        error("タイトルを入力してください。")

    # 区分
    try:
        smail = int(smail_str)
        if smail < 0 or smail >= len(KIND_LIST):
            smail = 0
    except ValueError:
        smail = 0

    # ユーザー名と所属（町名/店名）の設定
    username = session.get("username")
    town = ""

    if username:
        # ログイン済み：セッション情報とユーザーデータから設定
        name = username
        user_data = load_user_full(username)
        if not user_data:
            error("ユーザーデータが見つかりません。")
        town = user_data.get("shopname", "")
    else:
        # 未ログイン（ゲスト）：名前とパスワード入力による検証
        if not name:
            error("お名前を入力してください。")
        password = FORM.get("password", "").strip()
        if not password:
            error("投稿するにはパスワードを入力してください（店長登録時のパスワード）。")

        user_data = load_user_full(name)
        if not user_data:
            error("指定されたお名前の店長が見つかりません。")
        
        if not verify_password(password, user_data.get("pass", "")):
            error("パスワードが違います。")

        town = user_data.get("shopname", "")

    # BBSデータ更新 (排他ロック下で実行)
    json_path = os.path.join(PROJECT_ROOT, "data", "treebbs.json")
    lock_dir = os.path.join(PROJECT_ROOT, "data", "locks", "bbs_lock")

    bbs_data = load_bbs_data(json_path, lock_dir)
    posts = bbs_data.get("posts", [])
    next_id = bbs_data.get("next_id", 1)

    new_post = {
        "no": next_id,
        "reno": 0 if no_val == "new" else int(no_val),
        "lx": 0,
        "sub": sub,
        "town": town,
        "name": name,
        "msg": message,
        "t": int(time.time()),
        "oya": next_id,
        "sml": smail
    }

    # 投稿挿入ロジック
    if no_val == "new":
        # 新規スレッド：先頭に挿入
        posts.insert(0, new_post)
    else:
        # 返信
        try:
            parent_no = int(no_val)
            oya_no = int(oya_val)
        except ValueError:
            error("不正なパラメータです。")

        # 親発言を検索
        parent_post = None
        for p in posts:
            if p.get("no") == parent_no:
                parent_post = p
                break
        
        if not parent_post:
            error("返信先の発言が見つかりません。")

        new_post["lx"] = parent_post.get("lx", 0) + 1
        new_post["oya"] = oya_no
        new_post["reno"] = parent_no

        # 挿入位置の特定
        insert_idx = -1
        try:
            parent_idx = posts.index(parent_post)
            parent_lx = parent_post.get("lx", 0)

            for idx in range(parent_idx + 1, len(posts)):
                if posts[idx].get("lx", 0) <= parent_lx:
                    insert_idx = idx
                    break
        except ValueError:
            pass
        
        if insert_idx == -1:
            # 末尾に追加
            posts.append(new_post)
        else:
            posts.insert(insert_idx, new_post)

    # スレッド最大数の制限 (スレッド単位で50件に制限)
    max_threads = 50
    threads = [p for p in posts if p.get("reno") == 0]
    if len(threads) > max_threads:
        thread_ids_to_keep = [t.get("no") for t in threads[:max_threads]]
        posts = [p for p in posts if p.get("oya") in thread_ids_to_keep]

    # 保存
    bbs_data["posts"] = posts
    bbs_data["next_id"] = next_id + 1
    
    try:
        save_data_atomically(bbs_data, json_path, lock_dir)
    except Exception as e:
        error(f"掲示板データの保存に失敗しました: {e}")

    # 投稿完了画面
    context = {
        "title": "投稿完了",
        "username": username or name,
        "message": "掲示板への書き込みが完了しました。"
    }
    print_html("bbs_success.html", context, cookies_to_set)
