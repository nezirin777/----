import os
import sys
import unittest
import time
import shutil
import tempfile
import json
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.user.bbs as bbs_module
import sub_def.file_ops
from sub_def.file_ops import save_data_atomically, load_data_atomically
from sub_def.crypto import hash_password

class TestBBSActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_bbs_")
        
        # パス設定変更
        self.orig_save_data_dir = sub_def.file_ops.SAVE_DATA_DIR
        self.orig_system_json_path = sub_def.file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = sub_def.file_ops.SYSTEM_LOCK_DIR
        self.orig_users_index_path = sub_def.file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = sub_def.file_ops.USERS_INDEX_LOCK_DIR
        self.orig_users_detail_dir = sub_def.file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = sub_def.file_ops.USERS_DETAIL_LOCK_DIR

        sub_def.file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        sub_def.file_ops.SYSTEM_JSON_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "system.json")
        sub_def.file_ops.SYSTEM_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "system_lock")
        sub_def.file_ops.USERS_INDEX_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "users_index.json")
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        sub_def.file_ops.USERS_DETAIL_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "users")
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")

        self.orig_bbs_root = bbs_module.PROJECT_ROOT
        bbs_module.PROJECT_ROOT = self.test_dir

        self.bbs_file_path = os.path.join(self.test_dir, "data", "treebbs.json")
        self.bbs_lock_dir = os.path.join(self.test_dir, "data", "locks", "bbs_lock")

        # ダミーのユーザーデータ構築
        self.test_user_pass = "mypass123"
        self.test_user_hash = hash_password(self.test_user_pass)
        self.play_data = {
            "users": [
                {
                    "id": 100,
                    "name": "valid_user",
                    "shopname": "よろず屋本舗",
                    "pass": self.test_user_hash,
                    "money": 10000
                }
            ]
        }
        for u in self.play_data["users"]:
            sub_def.file_ops.save_user_full(u["name"], u)

        # BBSデータの初期化
        self.bbs_data = {
            "next_id": 1,
            "posts": []
        }
        save_data_atomically(self.bbs_data, self.bbs_file_path, self.bbs_lock_dir)

    def tearDown(self):
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir

        bbs_module.PROJECT_ROOT = self.orig_bbs_root
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_bbs_post_new_thread_success(self):
        """
        ログインユーザーによる新規スレッド作成テスト
        """
        FORM = {
            "name": "",  # ログイン時は無視される
            "sub": "最初のスレッド",
            "message": "こんにちは、テストです。",
            "smail": "1", # アドバイス
            "no": "new",
            "oya": ""
        }
        session = {"username": "valid_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            bbs_module.bbs_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("Content-type: text/html", output)
            self.assertIn("投稿完了", output)

        # データ検証
        updated_bbs = load_data_atomically(self.bbs_file_path, self.bbs_lock_dir)
        posts = updated_bbs.get("posts", [])
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["sub"], "最初のスレッド")
        self.assertEqual(posts[0]["name"], "valid_user")
        self.assertEqual(posts[0]["town"], "よろず屋本舗")
        self.assertEqual(posts[0]["reno"], 0)
        self.assertEqual(posts[0]["lx"], 0)
        self.assertEqual(posts[0]["sml"], 1)

    def test_bbs_reply_insertion_position(self):
        """
        ツリー構造での返信投稿時の挿入位置テスト
        """
        # 親1, 子1-1, 子1-2, 親2 がある状態を作る
        # 子1-1に返信したとき、親1と親2の間（子1-1の直後、または子1-2の直後）に正しく挿入されるか。
        # 深さ優先探索の順序: 親1 -> 子1-1 -> 子1-1-1 -> 子1-2 -> 親2
        self.bbs_data = {
            "next_id": 5,
            "posts": [
                {"no": 1, "reno": 0, "lx": 0, "sub": "親1", "name": "user", "msg": "m", "t": 100, "oya": 1, "sml": 0},
                {"no": 2, "reno": 1, "lx": 1, "sub": "子1-1", "name": "user", "msg": "m", "t": 101, "oya": 1, "sml": 0},
                {"no": 3, "reno": 1, "lx": 1, "sub": "子1-2", "name": "user", "msg": "m", "t": 102, "oya": 1, "sml": 0},
                {"no": 4, "reno": 0, "lx": 0, "sub": "親2", "name": "user", "msg": "m", "t": 103, "oya": 4, "sml": 0}
            ]
        }
        save_data_atomically(self.bbs_data, self.bbs_file_path, self.bbs_lock_dir)

        # 「子1-1 (No.2)」への返信 (oya=1)
        FORM = {
            "name": "",
            "sub": "子1-1-1",
            "message": "子1-1への返信です",
            "smail": "0",
            "no": "2",  # 返信先: 子1-1
            "oya": "1"
        }
        session = {"username": "valid_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            bbs_module.bbs_action(FORM, session, cookies)

        # データ検証
        updated_bbs = load_data_atomically(self.bbs_file_path, self.bbs_lock_dir)
        posts = updated_bbs.get("posts", [])
        
        # postsの並び順が
        # [親1(no=1), 子1-1(no=2), 子1-1-1(no=5), 子1-2(no=3), 親2(no=4)] になっているはず
        order = [p["no"] for p in posts]
        self.assertEqual(order, [1, 2, 5, 3, 4])
        self.assertEqual(posts[2]["lx"], 2) # 子1-1 (lx=1) の子なので lx=2

    def test_bbs_guest_post_success(self):
        """
        ゲスト（未ログイン）による名前・パスワード投稿成功テスト
        """
        FORM = {
            "name": "valid_user",
            "password": self.test_user_pass,
            "sub": "ゲスト投稿",
            "message": "パスワード認証投稿です。",
            "smail": "0",
            "no": "new",
            "oya": ""
        }
        session = {} # 未ログイン
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            bbs_module.bbs_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("投稿完了", output)

        updated_bbs = load_data_atomically(self.bbs_file_path, self.bbs_lock_dir)
        posts = updated_bbs.get("posts", [])
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0]["sub"], "ゲスト投稿")

    def test_bbs_guest_post_auth_failure(self):
        """
        ゲスト（未ログイン）によるパスワード認証失敗テスト
        """
        FORM = {
            "name": "valid_user",
            "password": "wrong_password",
            "sub": "失敗する投稿",
            "message": "エラーになるはずです。",
            "smail": "0",
            "no": "new",
            "oya": ""
        }
        session = {} # 未ログイン
        cookies = []

        # エラーが発生することを確認
        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            with self.assertRaises(SystemExit):
                bbs_module.bbs_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("パスワードが違います", output)

if __name__ == "__main__":
    unittest.main()
