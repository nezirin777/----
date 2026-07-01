import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.wis as wis_module
import cgi_py.user.main as main_module
import sub_def.file_ops as file_ops
from sub_def.crypto import hash_password

class TestWisActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_wis_")
        
        # パス設定変更
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")

        # ダミーユーザー (point や rank は load_users_index 時のソートで使用されるため必須)
        self.user1 = {
            "id": 100,
            "name": "user1",
            "shopname": "店舗A",
            "pass": hash_password("pass123"),
            "money": 10000,
            "wis": "",
            "time": time.time(),
            "dignity": 0,
            "rank": 5000,
            "point": 1000,
            "trush": 0,
            "showcasecount": 1,
            "showcase": [],
            "item": []
        }
        self.user2 = {
            "id": 101,
            "name": "user2",
            "shopname": "店舗B",
            "pass": hash_password("pass123"),
            "money": 20000,
            "wis": "",
            "time": time.time(),
            "dignity": 0,
            "rank": 6000,
            "point": 2000,
            "trush": 0,
            "showcasecount": 1,
            "showcase": [],
            "item": []
        }

        # フォルダ作成
        os.makedirs(os.path.dirname(file_ops.USERS_INDEX_PATH), exist_ok=True)
        os.makedirs(file_ops.USERS_DETAIL_DIR, exist_ok=True)

        # save_user_full は自動的に users_index.json に INDEX_KEYS の内容を追記・保存する
        file_ops.save_user_full("user1", self.user1)
        file_ops.save_user_full("user2", self.user2)

    def tearDown(self):
        file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    @patch("cgi_py.shop.wis.print_html")
    def test_wis_view(self, mock_print):
        """
        ささやき送信画面表示のテスト
        """
        FORM = {}
        session = {"username": "user1", "csrf_token": "token123"}
        cookies = []

        wis_module.wis_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertEqual(context["username"], "user1")
        # 自分以外の店舗がリストに含まれていること
        self.assertEqual(len(context["other_shops"]), 1)
        self.assertEqual(context["other_shops"][0]["id"], 101)
        self.assertEqual(context["other_shops"][0]["shopname"], "店舗B")

    @patch("cgi_py.shop.wis.print_html")
    def test_wis_send_success(self, mock_print):
        """
        ささやきの正常送信テスト
        """
        # user1 から user2 (ID: 101) へのささやき
        FORM = {
            "to": "101",
            "msg": "こんにちは、Bさん。"
        }
        session = {"username": "user1", "csrf_token": "token123"}
        cookies = []

        wis_module.wis_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        
        # 宛先 user2 の wis データの検証
        updated_user2 = file_ops.load_user_full("user2")
        self.assertIn("店舗A", updated_user2["wis"])
        self.assertIn("こんにちは、Bさん。", updated_user2["wis"])
        self.assertTrue(updated_user2["wis"].startswith("<span class='wis-sender'>店舗A</span> &gt; <b class='wis-msg'>こんにちは、Bさん。</b>"))

        # 送信側 user1 の資金などに変更がないこと
        updated_user1 = file_ops.load_user_full("user1")
        self.assertEqual(updated_user1["money"], 10000)

    @patch("cgi_py.shop.wis.error")
    def test_wis_send_validation(self, mock_error):
        """
        ささやき送信のバリデーションエラーテスト
        """
        mock_error.side_effect = SystemExit
        session = {"username": "user1", "csrf_token": "token123"}
        cookies = []

        # 1. 相手未指定
        FORM1 = {"to": "-1", "msg": "hello"}
        with self.assertRaises(SystemExit):
            wis_module.wis_action(FORM1, session, cookies)
        mock_error.assert_any_call("相手を指定してください。")

        # 2. メッセージ空
        FORM2 = {"to": "101", "msg": ""}
        with self.assertRaises(SystemExit):
            wis_module.wis_action(FORM2, session, cookies)
        mock_error.assert_any_call("メッセージを入力してください。")

        # 3. 自分宛て
        FORM3 = {"to": "100", "msg": "hello"}
        with self.assertRaises(SystemExit):
            wis_module.wis_action(FORM3, session, cookies)
        mock_error.assert_any_call("自分宛てにささやきを送信することはできません。")

        # 4. 文字数制限オーバー (72文字)
        FORM4 = {"to": "101", "msg": "a" * 73}
        with self.assertRaises(SystemExit):
            wis_module.wis_action(FORM4, session, cookies)
        mock_error.assert_any_call("メッセージの文字数が多いです。")

        # 5. 存在しない宛先
        FORM5 = {"to": "999", "msg": "hello"}
        with self.assertRaises(SystemExit):
            wis_module.wis_action(FORM5, session, cookies)
        mock_error.assert_any_call("存在しない店舗です。")

    @patch("cgi_py.user.main.print_html")
    def test_wis_receive_and_clear(self, mock_print):
        """
        ささやきの受信（表示）と消去（クリア）のテスト
        """
        # 事前に user2 宛てにささやきを格納しておく
        user2 = file_ops.load_user_full("user2")
        user2["wis"] = "<span class='wis-sender'>店舗A</span> &gt; <b class='wis-msg'>秘密のメッセージ</b>"
        file_ops.save_user_full("user2", user2)

        # user2 が店長室 (my_page) にアクセス
        FORM = {}
        session = {"username": "user2", "csrf_token": "token123"}
        cookies = []

        # 1回目アクセス
        main_module.my_page_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        
        # コンテキストにささやきが含まれていること
        self.assertIn("秘密のメッセージ", context["wis"])
        
        # データベース上でささやきがクリアされていること
        cleared_user2 = file_ops.load_user_full("user2")
        self.assertEqual(cleared_user2.get("wis"), "")

        # 2回目アクセス (再読み込み)
        mock_print.reset_mock()
        main_module.my_page_view(FORM, session, cookies)
        context = mock_print.call_args[0][1]
        
        # コンテキストのささやきが空になっていること
        self.assertEqual(context["wis"], "")

if __name__ == "__main__":
    unittest.main()
