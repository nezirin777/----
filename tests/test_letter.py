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

import cgi_py.user.letter as letter_module
import sub_def.file_ops
from sub_def.file_ops import save_data_atomically, load_data_atomically

class TestLetterActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_letter_")
        
        # パス設定変更
        self.orig_save_data_dir = sub_def.file_ops.SAVE_DATA_DIR
        self.orig_system_json_path = sub_def.file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = sub_def.file_ops.SYSTEM_LOCK_DIR
        self.orig_users_index_path = sub_def.file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = sub_def.file_ops.USERS_INDEX_LOCK_DIR
        self.orig_users_detail_dir = sub_def.file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = sub_def.file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_letter_json_path = sub_def.file_ops.LETTER_JSON_PATH
        self.orig_letter_lock_dir = sub_def.file_ops.LETTER_LOCK_DIR

        sub_def.file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        sub_def.file_ops.SYSTEM_JSON_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "system.json")
        sub_def.file_ops.SYSTEM_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "system_lock")
        sub_def.file_ops.USERS_INDEX_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "users_index.json")
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        sub_def.file_ops.USERS_DETAIL_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "users")
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        sub_def.file_ops.LETTER_JSON_PATH = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "letter.json")
        sub_def.file_ops.LETTER_LOCK_DIR = os.path.join(sub_def.file_ops.SAVE_DATA_DIR, "locks", "letter_lock")

        self.letter_file_path = sub_def.file_ops.LETTER_JSON_PATH
        self.letter_lock_dir = sub_def.file_ops.LETTER_LOCK_DIR

        # ダミーのユーザーデータ構築
        self.play_data = {
            "users": [
                {
                    "id": 101,
                    "name": "sender_user",
                    "shopname": "送り手の店"
                },
                {
                    "id": 102,
                    "name": "receiver_user",
                    "shopname": "受け手の店"
                }
            ]
        }
        for u in self.play_data["users"]:
            sub_def.file_ops.save_user_full(u["name"], u)

        # letter.json 初期化
        self.letter_data = {
            "next_id": 1,
            "letters": []
        }
        save_data_atomically(self.letter_data, self.letter_file_path, self.letter_lock_dir)

    def tearDown(self):
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        sub_def.file_ops.LETTER_JSON_PATH = self.orig_letter_json_path
        sub_def.file_ops.LETTER_LOCK_DIR = self.orig_letter_lock_dir

        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_letter_send_success(self):
        """
        手紙送信の正常系テスト
        """
        FORM = {
            "action": "send",
            "to_id": "102",  # 宛先: receiver_user
            "title": "こんにちは",
            "msg": "お取引お願いします！"
        }
        session = {"username": "sender_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            letter_module.letter_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("送信完了", output)

        # データ検証
        updated = load_data_atomically(self.letter_file_path, self.letter_lock_dir)
        letters = updated.get("letters", [])
        self.assertEqual(len(letters), 1)
        self.assertEqual(letters[0]["title"], "こんにちは")
        self.assertEqual(letters[0]["from_name"], "sender_user")
        self.assertEqual(letters[0]["from_shop"], "送り手の店")
        self.assertEqual(letters[0]["to_name"], "receiver_user")
        self.assertEqual(letters[0]["to_shop"], "受け手の店")
        self.assertFalse(letters[0]["is_read"])

    def test_letter_inbox_view_and_read_success(self):
        """
        受信箱の表示により、未読メッセージが既読化されることの検証
        """
        # 手紙が1件届いている状態を作る
        self.letter_data = {
            "next_id": 2,
            "letters": [
                {
                    "no": 1,
                    "time": int(time.time()) - 100,
                    "from_id": 101,
                    "from_name": "sender_user",
                    "from_shop": "送り手の店",
                    "to_id": 102,
                    "to_name": "receiver_user",
                    "to_shop": "受け手の店",
                    "title": "未読の手紙",
                    "msg": "テストメッセージ",
                    "is_read": False,
                    "from_deleted": False,
                    "to_deleted": False
                }
            ]
        }
        save_data_atomically(self.letter_data, self.letter_file_path, self.letter_lock_dir)

        # 受信者で受信箱を閲覧
        FORM = {"tab": "inbox"}
        session = {"username": "receiver_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            letter_module.letter_view(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("未読の手紙", output)

        # 既読に更新されているか確認
        updated = load_data_atomically(self.letter_file_path, self.letter_lock_dir)
        self.assertTrue(updated["letters"][0]["is_read"])

    def test_letter_delete_one_sided_and_both_sided(self):
        """
        手紙の個別削除および双方削除によるデータクリーンアップの検証
        """
        self.letter_data = {
            "next_id": 2,
            "letters": [
                {
                    "no": 1,
                    "time": int(time.time()) - 100,
                    "from_id": 101,
                    "from_name": "sender_user",
                    "from_shop": "送り手の店",
                    "to_id": 102,
                    "to_name": "receiver_user",
                    "to_shop": "受け手の店",
                    "title": "削除用手紙",
                    "msg": "テストメッセージ",
                    "is_read": True,
                    "from_deleted": False,
                    "to_deleted": False
                }
            ]
        }
        save_data_atomically(self.letter_data, self.letter_file_path, self.letter_lock_dir)

        # 1. 受信者 (receiver_user) が削除
        FORM = {
            "action": "delete",
            "del_1": "1"  # No.1 を削除
        }
        session = {"username": "receiver_user", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            letter_module.letter_action(FORM, session, cookies)

        # 検証: 受信側は削除されるが、データレコード自体はまだ残る (送信側は残っているため)
        updated = load_data_atomically(self.letter_file_path, self.letter_lock_dir)
        letters = updated.get("letters", [])
        self.assertEqual(len(letters), 1)
        self.assertTrue(letters[0]["to_deleted"])
        self.assertFalse(letters[0]["from_deleted"])

        # 2. 送信者 (sender_user) が削除
        session_sender = {"username": "sender_user", "csrf_token": "token123"}
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            letter_module.letter_action(FORM, session_sender, cookies)

        # 検証: 双方削除により、データからレコードが完全に消去される
        updated_final = load_data_atomically(self.letter_file_path, self.letter_lock_dir)
        self.assertEqual(len(updated_final.get("letters", [])), 0)

if __name__ == "__main__":
    unittest.main()
