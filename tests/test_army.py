import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.army as army_module
import sub_def.file_ops as file_ops
from sub_def.crypto import hash_password

class TestArmySystem(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_army_")
        
        # パス設定の差し替え
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR
        self.orig_system_json_path = file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = file_ops.SYSTEM_LOCK_DIR
        self.orig_log_json_path = file_ops.LOG_JSON_PATH
        self.orig_log_lock_dir = file_ops.LOG_LOCK_DIR
        self.orig_army_json_path = file_ops.ARMY_JSON_PATH
        self.orig_army_lock_dir = file_ops.ARMY_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        file_ops.SYSTEM_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "system.json")
        file_ops.SYSTEM_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "system_lock")
        file_ops.LOG_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "log.json")
        file_ops.LOG_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "log_lock")
        file_ops.ARMY_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "army.json")
        file_ops.ARMY_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "army_lock")

        # フォルダ作成
        os.makedirs(file_ops.USERS_DETAIL_DIR, exist_ok=True)
        os.makedirs(os.path.dirname(file_ops.SYSTEM_JSON_PATH), exist_ok=True)
        os.makedirs(os.path.dirname(file_ops.ARMY_JSON_PATH), exist_ok=True)

        self.now_base = time.time()

        # テスト用ユーザーデータ
        # user1: 爵位 10 (上限10000人)、資金 5000000G
        self.user1 = {
            "id": 100,
            "name": "user1",
            "shopname": "店舗A",
            "pass": hash_password("pass123"),
            "money": 5000000,
            "time": self.now_base,
            "dignity": 10,
            "rank": 5000,
            "point": 2000,
            "showcasecount": 1,
            "showcase": [0],
            "price": [0],
            "item": [0] * 100,
            "foundation": self.now_base,
            "lastlogin": self.now_base
        }
        
        # user2 (領主): 爵位 5 (上限5000人)、資金 30000G
        self.user2 = {
            "id": 101,
            "name": "user2",
            "shopname": "店舗B",
            "pass": hash_password("pass123"),
            "money": 30000,
            "time": self.now_base,
            "dignity": 5,
            "rank": 4000,
            "point": 1000,
            "showcasecount": 1,
            "showcase": [0],
            "price": [0],
            "item": [0] * 100,
            "foundation": self.now_base,
            "lastlogin": self.now_base
        }

        file_ops.save_user_full("user1", self.user1)
        file_ops.save_user_full("user2", self.user2)

        # システムデータ初期状態 (領主は user2(id:101))
        self.system_data = {
            "lasttime": self.now_base,
            "state": {
                "leader": 101,
                "money": 100000,
                "army": 5000,
                "robina": 0,
                "develop": 5000,
                "safety": 6000
            },
            "event": {
                "rebel": 0
            }
        }
        file_ops.save_system_data(self.system_data)

        # 傭兵データ初期状態 (user1: 1000人, user2: 0人)
        self.army_data = {
            "armies": {
                "100": 1000
            },
            "riots": []
        }
        file_ops.save_army_data(self.army_data)

        self.session = {"username": "user1", "csrf_token": "token123"}
        self.cookies = []

    def tearDown(self):
        file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        file_ops.LOG_JSON_PATH = self.orig_log_json_path
        file_ops.LOG_LOCK_DIR = self.orig_log_lock_dir
        file_ops.ARMY_JSON_PATH = self.orig_army_json_path
        file_ops.ARMY_LOCK_DIR = self.orig_army_lock_dir
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    @patch("cgi_py.shop.army.print_html")
    def test_army_view_success(self, mock_print):
        """
        傭兵所画面(GET)のレンダリング変数の検証
        """
        # 現在時間から 2時間経過した状態でアクセス (持ち時間: 2時間)
        with patch("time.time", return_value=self.now_base + 7200):
            army_module.army_view({}, self.session, self.cookies)
            
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        print("\nDEBUG target_user:", file_ops.load_user_full("user1"))
        
        self.assertEqual(context["current_army"], 1000)
        self.assertEqual(context["price"], 1000) # 通常価格
        self.assertEqual(context["limit_max"], 10000)
        # dignity=10 は DIGNITY_POINTS=[0,1,2,4,8,16,32] のうち 8以上16未満なのでレベル4 (侯爵)
        self.assertEqual(context["level_name"], "侯爵")
        self.assertEqual(context["is_riot"], False)
        self.assertEqual(context["is_rebel_active"], False)
        
        # 雇用最大は limit = 10000 - 1000 = 9000。
        # 資金最大は 50000 // 1000 = 50。
        # 資金最大は 5000000 // 1000 = 5000。
        # 選択肢には 5000 (資金最大) が含まれているはず。
        options_buy_vals = [opt["value"] for opt in context["options_buy"]]
        self.assertIn(5000, options_buy_vals)

    @patch("cgi_py.shop.army.print_html")
    def test_army_buy_success(self, mock_print):
        """
        兵士雇用の検証 (通常価格 1000G、40分消費)
        """
        form = {
            "mode": "plus",
            "cnt1": "5000",
            "cnt2": ""
        }
        
        # 2時間経過した状態で実行 (持ち時間: 7200秒)
        with patch("time.time", return_value=self.now_base + 7200):
            army_module.army_action(form, self.session, self.cookies)
            
        # データのロードと検証
        updated_user = file_ops.load_user_full("user1")
        updated_army = file_ops.load_army_data()
        
        # 雇用数: 1000 + 5000 = 6000 人
        self.assertEqual(updated_army["armies"]["100"], 6000)
        # 費用: 5000 * 1000 = 50000G 消費。残額: 50000 - 50000 = 0G
        self.assertEqual(updated_user["money"], 0)
        # 時間: 40分 (2400秒) 消費。 time = now_base + 2400
        self.assertEqual(updated_user["time"], self.now_base + 2400)

    @patch("cgi_py.shop.army.print_html")
    def test_army_fire_success(self, mock_print):
        """
        兵士解雇の検証 (10分消費)
        """
        form = {
            "mode": "fire",
            "cnt1": "0",
            "cnt2": "500" # 直接入力で 500人解雇
        }
        
        with patch("time.time", return_value=self.now_base + 7200):
            army_module.army_action(form, self.session, self.cookies)
            
        updated_user = file_ops.load_user_full("user1")
        updated_army = file_ops.load_army_data()
        
        # 解雇数: 1000 - 500 = 500人
        self.assertEqual(updated_army["armies"]["100"], 500)
        # 時間: 10分 (600秒) 消費
        self.assertEqual(updated_user["time"], self.now_base + 600)

    @patch("cgi_py.shop.army.print_html")
    def test_army_rebelon_success(self, mock_print):
        """
        武装蜂起(反乱開始)の検証 (傭兵 2500人以上必要、30分消費、治安減衰)
        """
        # user1 の兵士数をあらかじめ 3000 人にしておく
        army_data = file_ops.load_army_data()
        army_data["armies"]["100"] = 3000
        file_ops.save_army_data(army_data)
        
        form = {
            "mode": "rebelon",
            "cmd": "rebel"
        }
        
        with patch("time.time", return_value=self.now_base + 7200) as mock_time:
            army_module.army_action(form, self.session, self.cookies)
            
        updated_user = file_ops.load_user_full("user1")
        updated_army = file_ops.load_army_data()
        updated_system = file_ops.load_system_data()
        
        # 自分が riots に含まれていること
        self.assertIn("100", updated_army["riots"])
        # 反乱期限が time.time() + 86400 * 3 にセットされること
        self.assertEqual(updated_system["event"]["rebel"], int(self.now_base + 7200 + 86400 * 3))
        # 治安が 6000 から 5400 に減衰 (6000 * 0.9 = 5400)
        self.assertEqual(updated_system["state"]["safety"], 5400)
        # 時間: 30分 (1800秒) 消費
        self.assertEqual(updated_user["time"], self.now_base + 1800)
        
        # ニュースログが記録されていること
        logs = file_ops.load_logs()
        self.assertTrue(any("武装蜂起" in log["msg"] for log in logs))

    @patch("cgi_py.shop.army.print_html")
    def test_army_rside_success(self, mock_print):
        """
        反乱加勢の検証 (反乱発生中のみ、20分消費)
        """
        # 反乱イベントをあらかじめ発生させる
        system_data = file_ops.load_system_data()
        system_data["event"]["rebel"] = self.now_base + 86400 * 2
        file_ops.save_system_data(system_data)
        
        form = {
            "mode": "rside",
            "cmd": "rebel"
        }
        
        with patch("time.time", return_value=self.now_base + 7200):
            army_module.army_action(form, self.session, self.cookies)
            
        updated_user = file_ops.load_user_full("user1")
        updated_army = file_ops.load_army_data()
        
        # 自分が riots に含まれること
        self.assertIn("100", updated_army["riots"])
        # 時間: 20分 (1200秒) 消費
        self.assertEqual(updated_user["time"], self.now_base + 1200)

    @patch("cgi_py.shop.army.print_html")
    def test_army_lside_normal_player(self, mock_print):
        """
        一般店舗による護衛協力(領主への義勇兵派遣)の検証
        (傭兵数が 0 にクリアされ、応援軍 robina に全数加算)
        """
        # 反乱を発生させておく
        system_data = file_ops.load_system_data()
        system_data["event"]["rebel"] = self.now_base + 86400 * 2
        file_ops.save_system_data(system_data)
        
        form = {
            "mode": "lside"
        }
        
        with patch("time.time", return_value=self.now_base + 7200):
            army_module.army_action(form, self.session, self.cookies)
            
        updated_user = file_ops.load_user_full("user1")
        updated_army = file_ops.load_army_data()
        updated_system = file_ops.load_system_data()
        
        # 自分の傭兵数がクリア (0)
        self.assertNotIn("100", updated_army["armies"])
        # 街の応援軍 robina に 1000 人が加算される (0 + 1000 = 1000)
        self.assertEqual(updated_system["state"]["robina"], 1000)
        # 時間: 20分 (1200秒) 消費
        self.assertEqual(updated_user["time"], self.now_base + 1200)

    @patch("cgi_py.shop.army.print_html")
    def test_army_lside_leader_player(self, mock_print):
        """
        領主自身による護衛協力(派遣)の検証
        (自分の傭兵数が 0 にクリアされ、防衛軍 army に全数加算)
        """
        # セッションを user2 (領主) に切り替える
        self.session = {"username": "user2", "csrf_token": "token123"}
        
        # user2 の傭兵数を 2000 人にしておく
        army_data = file_ops.load_army_data()
        army_data["armies"]["101"] = 2000
        file_ops.save_army_data(army_data)
        
        # 反乱を発生させておく
        system_data = file_ops.load_system_data()
        system_data["event"]["rebel"] = self.now_base + 86400 * 2
        file_ops.save_system_data(system_data)
        
        form = {
            "mode": "lside"
        }
        
        with patch("time.time", return_value=self.now_base + 7200):
            army_module.army_action(form, self.session, self.cookies)
            
        updated_user = file_ops.load_user_full("user2")
        updated_army = file_ops.load_army_data()
        updated_system = file_ops.load_system_data()
        
        # 領主の傭兵数がクリア (0)
        self.assertNotIn("101", updated_army["armies"])
        # 街の防衛軍 army に 2000 人が加算される (5000 + 2000 = 7000)
        self.assertEqual(updated_system["state"]["army"], 7000)
        # 時間: 20分 (1200秒) 消費
        self.assertEqual(updated_user["time"], self.now_base + 1200)

if __name__ == "__main__":
    unittest.main()
