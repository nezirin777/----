import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.user.log as log_module
import cgi_py.shop.admin as admin_module
import sub_def.file_ops as file_ops
from sub_def.crypto import hash_password, create_session_cookie

class TestLogAdmin(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_log_admin_")
        
        # パス設定変更
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR
        self.orig_log_json_path = file_ops.LOG_JSON_PATH
        self.orig_log_lock_dir = file_ops.LOG_LOCK_DIR
        self.orig_system_json_path = file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = file_ops.SYSTEM_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        file_ops.LOG_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "log.json")
        file_ops.LOG_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "log_lock")
        file_ops.SYSTEM_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "system.json")
        file_ops.SYSTEM_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "system_lock")

        # フォルダ作成
        os.makedirs(os.path.dirname(file_ops.USERS_INDEX_PATH), exist_ok=True)
        os.makedirs(file_ops.USERS_DETAIL_DIR, exist_ok=True)
        os.makedirs(os.path.dirname(file_ops.LOG_JSON_PATH), exist_ok=True)
        os.makedirs(os.path.dirname(file_ops.SYSTEM_JSON_PATH), exist_ok=True)

        # ダミーユーザーデータ構築 (point と rank を含む)
        self.user1 = {
            "id": 100,
            "name": "user1",
            "shopname": "店舗A",
            "pass": hash_password("pass123"),
            "money": 10000,
            "time": time.time(),
            "dignity": 5,
            "rank": 4000,
            "point": 1500,
            "rankingcount": 2,
            "taxyesterday": 1000,
            "costyesterday": 500,
            "trush": 10,
            "item": [0, 0, 0]
        }
        self.user2 = {
            "id": 101,
            "name": "user2",
            "shopname": "店舗B",
            "pass": hash_password("pass123"),
            "money": 20000,
            "time": time.time(),
            "dignity": 10,
            "rank": 3000,
            "point": 2500,
            "rankingcount": 5,
            "taxyesterday": 2000,
            "costyesterday": 1000,
            "trush": 5,
            "item": [0, 0, 0]
        }

        file_ops.save_user_full("user1", self.user1)
        file_ops.save_user_full("user2", self.user2)

    def tearDown(self):
        file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        file_ops.LOG_JSON_PATH = self.orig_log_json_path
        file_ops.LOG_LOCK_DIR = self.orig_log_lock_dir
        file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_push_log_limits(self):
        """
        push_log でのログ格納および1000件上限での古いログ削除の検証
        """
        # 1005回ログを追加
        for i in range(1005):
            file_ops.push_log(1, 100, f"ログメッセージ {i}")

        logs = file_ops.load_logs()
        # ちょうど1000件であること
        self.assertEqual(len(logs), 1000)
        # 最も新しいのが一番上にきていること
        self.assertEqual(logs[0]["msg"], "ログメッセージ 1004")
        # 最も古いのが消え、1000番目の要素は 'ログメッセージ 5' であること
        self.assertEqual(logs[-1]["msg"], "ログメッセージ 5")

    @patch("cgi_py.user.log.print_html")
    def test_log_view_news(self, mock_print):
        """
        新聞速報ログ (tパラメータなし/検索フィルタ) の検証
        """
        file_ops.push_log(1, 100, "user1が開店しました。")
        file_ops.push_log(1, 101, "user2が改名しました。")

        FORM = {}
        session = {}
        cookies = []

        # 1. フィルタなし
        log_module.log_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertEqual(len(context["logs"]), 2)
        
        # 2. キーワード検索 "開店"
        mock_print.reset_mock()
        FORM_search = {"word": "開店"}
        log_module.log_view(FORM_search, session, cookies)
        context = mock_print.call_args[0][1]
        self.assertEqual(len(context["logs"]), 1)
        self.assertIn("開店", context["logs"][0]["msg"])

        # 3. ターゲットID検索 "101"
        mock_print.reset_mock()
        FORM_id = {"id": "101"}
        log_module.log_view(FORM_id, session, cookies)
        context = mock_print.call_args[0][1]
        self.assertEqual(len(context["logs"]), 1)
        self.assertEqual(context["logs"][0]["id"], 101)

    @patch("cgi_py.user.log.print_html")
    def test_log_view_ranking_overall(self, mock_print):
        """
        全体順位 (t=4) のソート検証
        """
        FORM = {"t": "4"}
        session = {}
        cookies = []

        log_module.log_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        
        # ポイントの高い user2 が先頭に来ていること
        self.assertEqual(context["users"][0]["name"], "user2")
        self.assertEqual(context["users"][1]["name"], "user1")
        self.assertEqual(context["users"][0]["point"], 2500)

    @patch("cgi_py.user.log.print_html")
    def test_log_view_ranking_dignity(self, mock_print):
        """
        爵位順位 (t=5) のソートおよび爵位名付与検証
        """
        FORM = {"t": "5"}
        session = {}
        cookies = []

        log_module.log_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]

        # 爵位値の高い user2 が先頭に来ていること
        self.assertEqual(context["users"][0]["name"], "user2")
        # 実際: DIGNITY_POINTS=[0, 1, 2, 4, 8, 16, 32]
        # index: 0, 1, 2, 3, 4, 5, 6
        # DIGNITY_TITLES=["平民", "士爵", "子爵", "伯爵", "侯爵", "公爵", "大公"]
        # user2 dignity=10 は 8以上16未満 なので index=4 の「侯爵」
        self.assertEqual(context["users"][0]["dignity_title"], "侯爵")
        self.assertEqual(context["users"][1]["dignity_title"], "伯爵") # 5点は index=3 の「伯爵」

    @patch("cgi_py.user.log.print_html")
    def test_log_view_awards(self, mock_print):
        """
        入賞履歴 (t=3) の部門別1位の検証
        """
        FORM = {"t": "3"}
        session = {}
        cookies = []

        log_module.log_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        awards = context["awards"]

        # 長者 (money 20000 の user2)
        self.assertEqual(awards["max_money"]["name"], "user2")
        # 貧民 (money 10000 の user1)
        self.assertEqual(awards["min_money"]["name"], "user1")
        # 最大優勝 (rankingcount 5 の user2)
        self.assertEqual(awards["max_rank"]["name"], "user2")
        # 納税トップ (taxyesterday 2000 の user2)
        self.assertEqual(awards["max_tax"]["name"], "user2")
        # 人気 (rank 3000 の user2、小さい方が上位)
        self.assertEqual(awards["popular"]["name"], "user2")
        # 閑古鳥 (rank 4000 の user1、大きい方が下位)
        self.assertEqual(awards["unpopular"]["name"], "user1")

    @patch("cgi_py.shop.admin.print_html")
    def test_admin_view_auth(self, mock_print):
        """
        管理者画面へのアクセス制限の検証
        """
        FORM = {}
        cookies = []

        # 1. ログインなし
        session = {"username": ""}
        admin_module.admin_view(FORM, session, cookies)
        mock_print.assert_called_with("admin_login.html", unittest.mock.ANY, cookies)

        # 2. ログインあり
        mock_print.reset_mock()
        session_admin = {"username": "soldoutadmin"}
        admin_module.admin_view(FORM, session_admin, cookies)
        mock_print.assert_called_with("admin_menu.html", unittest.mock.ANY, cookies)

    @patch("cgi_py.shop.admin.redirect")
    def test_admin_action_login(self, mock_redirect):
        """
        管理者ログインアクションの検証
        """
        # 正常ログイン
        FORM = {"action_mode": "login", "pw": "admin123"}
        session = {}
        cookies = []

        admin_module.admin_action(FORM, session, cookies)
        self.assertEqual(session.get("username"), "soldoutadmin")
        self.assertEqual(len(cookies), 1) # クッキーが設定されていること
        self.assertTrue(mock_redirect.called)

    @patch("cgi_py.shop.admin.print_html")
    def test_admin_maintenance(self, mock_print):
        """
        メンテナンスモード切り替えの検証
        """
        session = {"username": "soldoutadmin"}
        cookies = []

        # Mente On
        FORM_on = {"action_mode": "menteon"}
        admin_module.admin_action(FORM_on, session, cookies)
        system_data = file_ops.load_system_data()
        self.assertTrue(system_data.get("maintenance"))

        # Mente Off
        FORM_off = {"action_mode": "menteoff"}
        admin_module.admin_action(FORM_off, session, cookies)
        system_data = file_ops.load_system_data()
        self.assertFalse(system_data.get("maintenance"))

    @patch("cgi_py.shop.admin.print_html")
    def test_admin_money_gift(self, mock_print):
        """
        資金授与の検証
        """
        session = {"username": "soldoutadmin"}
        cookies = []

        # user1 (ID: 100) に 50000G 授与
        FORM = {
            "action_mode": "moneygift",
            "target": "100",
            "amount": "50000"
        }
        admin_module.admin_action(FORM, session, cookies)
        
        updated_user1 = file_ops.load_user_full("user1")
        self.assertEqual(updated_user1["money"], 60000)

        # 全員に 10000G 授与
        FORM_all = {
            "action_mode": "moneygift",
            "target": "all",
            "amount": "10000"
        }
        admin_module.admin_action(FORM_all, session, cookies)
        
        updated_user1 = file_ops.load_user_full("user1")
        updated_user2 = file_ops.load_user_full("user2")
        self.assertEqual(updated_user1["money"], 70000)
        self.assertEqual(updated_user2["money"], 30000)

    @patch("cgi_py.shop.admin.print_html")
    def test_admin_item_gift(self, mock_print):
        """
        アイテム授与の検証
        """
        session = {"username": "soldoutadmin"}
        cookies = []

        # user1 (ID: 100) に アイテムID 2 を 5個 授与
        FORM = {
            "action_mode": "itemgift",
            "target": "100",
            "item_id": "2",
            "count": "5"
        }
        admin_module.admin_action(FORM, session, cookies)

        updated_user1 = file_ops.load_user_full("user1")
        self.assertEqual(updated_user1["item"][1], 5)

        # 全員に アイテムID 1 を 10個 授与
        FORM_all = {
            "action_mode": "itemgift",
            "target": "all",
            "item_id": "1",
            "count": "10"
        }
        admin_module.admin_action(FORM_all, session, cookies)

        updated_user1 = file_ops.load_user_full("user1")
        updated_user2 = file_ops.load_user_full("user2")
        self.assertEqual(updated_user1["item"][0], 10)
        self.assertEqual(updated_user2["item"][0], 10)

    @patch("cgi_py.shop.admin.print_html")
    def test_admin_ban_actions(self, mock_print):
        """
        店舗BAN (凍結・解除・追放) の検証
        """
        session = {"username": "soldoutadmin"}
        cookies = []

        # 1. 凍結 (freeze)
        FORM_freeze = {
            "action_mode": "ban",
            "target_id": "100",
            "ban_type": "freeze"
        }
        admin_module.admin_action(FORM_freeze, session, cookies)
        updated_user1 = file_ops.load_user_full("user1")
        self.assertEqual(updated_user1.get("blocklogin"), 1)

        # 2. 解除 (unfreeze)
        FORM_unfreeze = {
            "action_mode": "ban",
            "target_id": "100",
            "ban_type": "unfreeze"
        }
        admin_module.admin_action(FORM_unfreeze, session, cookies)
        updated_user1 = file_ops.load_user_full("user1")
        self.assertEqual(updated_user1.get("blocklogin"), 0)

        # 3. 追放 (delete)
        FORM_delete = {
            "action_mode": "ban",
            "target_id": "101",
            "ban_type": "delete"
        }
        admin_module.admin_action(FORM_delete, session, cookies)
        
        # インデックスから user2 が削除されていること
        users_index = file_ops.load_users_index()
        self.assertEqual(len(users_index), 1)
        self.assertEqual(users_index[0]["name"], "user1")
        # 詳細ファイルも削除されていること
        self.assertFalse(os.path.exists(os.path.join(file_ops.USERS_DETAIL_DIR, "user2.json")))

if __name__ == "__main__":
    unittest.main()
