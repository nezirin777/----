import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.move as move_module
import cgi_py.shop.lord as lord_module
import cgi_py.shop.manor as manor_module
import sub_def.file_ops as file_ops
from sub_def.crypto import hash_password

class TestMoveLordManorActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_lord_")
        
        # パス設定変更
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR
        self.orig_system_json_path = file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = file_ops.SYSTEM_LOCK_DIR
        self.orig_letter_json_path = file_ops.LETTER_JSON_PATH
        self.orig_letter_lock_dir = file_ops.LETTER_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        file_ops.SYSTEM_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "system.json")
        file_ops.SYSTEM_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "system_lock")
        file_ops.LETTER_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "letter.json")
        file_ops.LETTER_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "letter_lock")

        # ダミーのユーザーデータ構築
        self.user_data = {
            "id": 100,
            "name": "testuser",
            "shopname": "テストの店",
            "pass": hash_password("mypass123"),
            "money": 500000,
            "moneystock": 0,
            "time": time.time() - 36000, # 10時間前の経営時間
            "rank": 5000,
            "job": "book",
            "item": [0] * 100,
            "exp": {},
            "showcase": [],
            "price": [],
            "town_code": "normal",
            "_so_move_in": 0,
            "foundation": time.time() - 86400 * 30, # 30日前
            "guild": 0,
            "taxmode": 0
        }

        # ターゲット店 (取り締まりや個別税率設定のテスト用)
        self.target_user_data = {
            "id": 101,
            "name": "targetshop",
            "shopname": "ライバル店",
            "pass": hash_password("mypass123"),
            "money": 100000,
            "moneystock": 0,
            "time": time.time(),
            "rank": 6000,
            "job": "tool",
            "item": [0] * 100,
            "exp": {},
            "showcase": [],
            "price": [],
            "town_code": "normal",
            "taxmode": 0
        }

        file_ops.save_user_full("testuser", self.user_data)
        file_ops.save_user_full("targetshop", self.target_user_data)

        # システムデータ初期設定 (領主: testuser)
        self.system_data = {
            "lasttime": time.time(),
            "people": 500000,
            "nextid": 102,
            "blockip": "",
            "taxrate": 20,
            "state": {
                "leader": 100, # testuser
                "money": 5000000, # 街の資金
                "in": 0,
                "out": 0,
                "develop": 5000,
                "devem": 0,
                "safety": 5000,
                "safem": 0,
                "army": 2500, # 護衛軍正規兵
                "robina": 500,
                "robinb": 0
            },
            "wholestore": [],
            "event": {},
            "town": {}
        }
        file_ops.save_system_data(self.system_data)

    def tearDown(self):
        file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        file_ops.LETTER_JSON_PATH = self.orig_letter_json_path
        file_ops.LETTER_LOCK_DIR = self.orig_letter_lock_dir
        
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    # --- 1. 引越し（move）のテスト ---

    @patch("cgi_py.shop.move.print_html")
    def test_move_view(self, mock_print):
        """
        移転都市一覧画面の表示テスト
        """
        FORM = {}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        move_module.move_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertEqual(context["curr_town_name"], "始まりの街")
        self.assertTrue(len(context["towns"]) > 0)

    @patch("cgi_py.shop.move.print_html")
    def test_move_form_view_conditions(self, mock_print):
        """
        条件クリア時と条件未クリア時の移転フォーム表示テスト
        """
        # subtown への移転確認 (testuser は資金50万のため subtown 移転可能)
        FORM = {"towncode": "subtown"}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        move_module.move_form_view(FORM, session, cookies)
        context = mock_print.call_args[0][1]
        self.assertTrue(context["can_move"])
        self.assertEqual(len(context["warnings"]), 0)

        # 資金をゼロにして条件エラーにする
        user = file_ops.load_user_full("testuser")
        user["money"] = 10
        file_ops.save_user_full("testuser", user)

        move_module.move_form_view(FORM, session, cookies)
        context = mock_print.call_args[0][1]
        self.assertFalse(context["can_move"])
        self.assertTrue(len(context["warnings"]) > 0)

    @patch("cgi_py.shop.move.print_html")
    def test_move_action_success(self, mock_print):
        """
        移転実行の正常系および手紙データ削除検証
        """
        # ダミー手紙データの準備
        letter_json = file_ops.LETTER_JSON_PATH
        letter_lock = file_ops.LETTER_LOCK_DIR
        os.makedirs(os.path.dirname(letter_json), exist_ok=True)
        letter_data = {
            "next_id": 2,
            "letters": [
                {
                    "id": 1,
                    "to_id": 100, # testuser 宛て
                    "from_id": 101,
                    "to_deleted": False
                }
            ]
        }
        file_ops.save_data_atomically(letter_data, letter_json, letter_lock)

        FORM = {"towncode": "subtown", "pass": "mypass123"}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        move_module.move_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # 移転先の街コード更新の検証
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["town_code"], "subtown")
        self.assertTrue(updated_user["_so_move_in"] > 0)

        # 手紙が削除されているかの検証
        updated_letters = file_ops.load_data_atomically(letter_json, letter_lock)
        self.assertTrue(updated_letters["letters"][0]["to_deleted"])

    # --- 2. 領主（lord）のテスト ---

    @patch("cgi_py.shop.lord.print_html")
    def test_lord_view(self, mock_print):
        """
        領主邸画面の表示テスト
        """
        FORM = {}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        lord_module.lord_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertEqual(context["leader_name"], "testuser")
        self.assertEqual(context["taxrate"], 20)
        self.assertTrue(context["is_leader"])

    @patch("cgi_py.shop.lord.print_html")
    def test_lord_action_inside_setting(self, mock_print):
        """
        領主による税率・対策費の変更テスト
        """
        FORM = {
            "mode": "inside",
            "taxrate": "30",
            "devem": "500000",
            "safem": "600000"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        lord_module.lord_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # システムデータ更新の検証
        updated_sys = file_ops.load_system_data()
        self.assertEqual(updated_sys["taxrate"], 30)
        self.assertEqual(updated_sys["state"]["devem"], 500000)
        self.assertEqual(updated_sys["state"]["safem"], 600000)

    @patch("cgi_py.shop.lord.print_html")
    def test_lord_action_taxside_and_reset(self, mock_print):
        """
        個別店舗の免税設定および一括リセットテスト
        """
        # targetshop (ID: 101) を免税にする
        FORM = {
            "mode": "taxside",
            "tg": "101",
            "md": "free"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        lord_module.lord_action(FORM, session, cookies)

        # ターゲット店の taxmode 更新検証
        updated_target = file_ops.load_user_full("targetshop")
        self.assertEqual(updated_target["taxmode"], 1)

        # 一括リセット
        FORM_RESET = {"mode": "treset"}
        lord_module.lord_action(FORM_RESET, session, cookies)

        updated_target = file_ops.load_user_full("targetshop")
        self.assertEqual(updated_target["taxmode"], 0)

    @patch("cgi_py.shop.lord.print_html")
    def test_lord_action_expose_shop(self, mock_print):
        """
        領主による店舗取り締まり（expose）のテスト
        """
        # 条件：正規兵 2000人以上 (2500人), 街資金100万以上 (500万), 対象店人気度2000以上 (6000)
        FORM = {
            "mode": "expose",
            "tg": "101"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        lord_module.lord_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # 対象店舗の人気度 (rank) が 10分の1 になっているかの検証
        updated_target = file_ops.load_user_full("targetshop")
        self.assertEqual(updated_target["rank"], 600) # 6000 / 10

        # 街資金と治安が更新されたかの検証
        updated_sys = file_ops.load_system_data()
        self.assertEqual(updated_sys["state"]["money"], 4000000) # 500万 - 100万
        self.assertEqual(updated_sys["state"]["safety"], 5500) # 5000 + 500

    @patch("cgi_py.shop.lord.print_html")
    def test_lord_action_army_hire_and_discharge(self, mock_print):
        """
        正規兵の増強・削減テスト
        """
        # 正規兵を 1000人 雇用する (1人1200円、計120万)
        FORM_HIRE = {
            "mode": "outside",
            "cnt1": "1000",
            "cnt2": "0"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        lord_module.lord_action(FORM_HIRE, session, cookies)

        updated_sys = file_ops.load_system_data()
        self.assertEqual(updated_sys["state"]["army"], 3500) # 2500 + 1000
        self.assertEqual(updated_sys["state"]["money"], 3800000) # 500万 - 120万

        # 1500人 解雇する
        FORM_DEL = {
            "mode": "outdel",
            "cnt1": "0",
            "cnt2": "1500"
        }
        lord_module.lord_action(FORM_DEL, session, cookies)

        updated_sys = file_ops.load_system_data()
        self.assertEqual(updated_sys["state"]["army"], 2000) # 3500 - 1500

    # --- 3. 荘園（manor）のテスト ---

    @patch("cgi_py.shop.manor.print_html")
    def test_manor_view_and_ripe(self, mock_print):
        """
        荘園の成熟判定と画面表示テスト
        """
        # ダミーの種育成中データをセット (成熟時刻を過去に設定)
        user = file_ops.load_user_full("testuser")
        user["seed"] = {
            "base0": 5, # 未成熟エミナ
            "time0": time.time() - 3600, # 1時間前に成熟完了
            "ripe0": 10  # 既存の成熟エミナ
        }
        file_ops.save_user_full("testuser", user)

        FORM = {}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        manor_module.manor_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # 成熟完了判定が走り、成熟作物へ移行されているかの検証
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["seed"].get("ripe0"), 15) # 10 + 5
        self.assertNotIn("base0", updated_user["seed"])
        self.assertNotIn("time0", updated_user["seed"])

    @patch("cgi_py.shop.manor.print_html")
    def test_manor_buy_action_seed(self, mock_print):
        """
        荘園での種の購入テスト (正常系)
        """
        # 領主 testuser の _lord 荘園設定（エミナの種 在庫20個、価格1000円）
        leader_user = file_ops.load_user_full("testuser")
        leader_user["_lord"] = {
            "count0": 20,
            "price0": 1000,
            "cost0": 5000,
            "stock0": 0
        }
        file_ops.save_user_full("testuser", leader_user)

        # 5個購入
        FORM = {
            "buy": "0",
            "count": "5"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        manor_module.manor_buy_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # 購入後データの検証
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["money"], 495000) # 50万 - 5000
        self.assertEqual(updated_user["seed"]["base0"], 5)
        self.assertTrue(updated_user["seed"]["time0"] > time.time())

        # 領主の在庫減
        updated_leader = file_ops.load_user_full("testuser")
        self.assertEqual(updated_leader["_lord"]["count0"], 15) # 20 - 5

    @patch("cgi_py.shop.manor.print_html")
    def test_manor_sell_action_ripe(self, mock_print):
        """
        収穫物の売却テスト
        """
        # 成熟エミナ 10個所持
        user = file_ops.load_user_full("testuser")
        user["seed"] = {"ripe0": 10}
        file_ops.save_user_full("testuser", user)

        # 領主 _lord 設定 (エミナの買取価格 5000円、計5万円)
        leader_user = file_ops.load_user_full("testuser")
        leader_user["_lord"] = {
            "count0": 20,
            "price0": 1000,
            "cost0": 5000,
            "stock0": 5 # 既存の領主側買取在庫
        }
        file_ops.save_user_full("testuser", leader_user)

        FORM = {}
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        manor_module.manor_sell_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # プレイヤーの売却完了後データの検証
        updated_user = file_ops.load_user_full("testuser")
        self.assertEqual(updated_user["money"], 550000) # 50万 + 5万
        self.assertNotIn("ripe0", updated_user["seed"])

        # 領主の荘園倉庫の検証
        updated_leader = file_ops.load_user_full("testuser")
        self.assertEqual(updated_leader["_lord"]["stock0"], 15) # 5 + 10

        # 街資金と発展度の検証
        updated_sys = file_ops.load_system_data()
        self.assertEqual(updated_sys["state"]["money"], 4950000) # 500万 - 5万
        self.assertEqual(updated_sys["state"]["develop"], 5010) # 5000 + 10

    @patch("cgi_py.shop.manor.print_html")
    def test_manor_outside_generate_item(self, mock_print):
        """
        領主による収穫物からのアイテム生成テスト
        """
        # 領主 _lord の荘園倉庫にエミナ (必要数 50個) を 120個 用意 (2個生成可能)
        # 領主の倉庫には 資金調達の方法 (ID 13) は現在 0
        leader_user = file_ops.load_user_full("testuser")
        leader_user["_lord"] = {
            "count0": 20,
            "price0": 1000,
            "cost0": 5000,
            "stock0": 120
        }
        file_ops.save_user_full("testuser", leader_user)

        FORM = {
            "mode": "outside"
        }
        session = {"username": "testuser", "csrf_token": "token123"}
        cookies = []

        manor_module.manor_form_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # 生成完了後データの検証
        updated_leader = file_ops.load_user_full("testuser")
        self.assertEqual(updated_leader["_lord"]["stock0"], 70) # 120 - 50
        self.assertEqual(updated_leader["item"][12], 1) # ID 13 (index 12) が 1個追加

if __name__ == "__main__":
    unittest.main()
