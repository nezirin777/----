import os
import sys
import unittest
import time
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.palace as palace_module
import cgi_py.shop.bride as bride_module
import sub_def.file_ops as file_ops
from sub_def.crypto import hash_password

class TestPalaceBrideActions(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_palace_bride_")
        
        # パス設定退避と変更
        self.orig_save_data_dir = file_ops.SAVE_DATA_DIR
        self.orig_users_detail_dir = file_ops.USERS_DETAIL_DIR
        self.orig_users_detail_lock_dir = file_ops.USERS_DETAIL_LOCK_DIR
        self.orig_users_index_path = file_ops.USERS_INDEX_PATH
        self.orig_users_index_lock_dir = file_ops.USERS_INDEX_LOCK_DIR
        self.orig_system_json_path = file_ops.SYSTEM_JSON_PATH
        self.orig_system_lock_dir = file_ops.SYSTEM_LOCK_DIR
        self.orig_bride_json_path = file_ops.BRIDE_JSON_PATH
        self.orig_bride_lock_dir = file_ops.BRIDE_LOCK_DIR

        file_ops.SAVE_DATA_DIR = os.path.join(self.test_dir, "save_data")
        file_ops.USERS_DETAIL_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "users")
        file_ops.USERS_DETAIL_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_detail_lock")
        file_ops.USERS_INDEX_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "users_index.json")
        file_ops.USERS_INDEX_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "users_index_lock")
        file_ops.SYSTEM_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "system.json")
        file_ops.SYSTEM_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "system_lock")
        file_ops.BRIDE_JSON_PATH = os.path.join(file_ops.SAVE_DATA_DIR, "bride.json")
        file_ops.BRIDE_LOCK_DIR = os.path.join(file_ops.SAVE_DATA_DIR, "locks", "bride_lock")

        # テスト用ユーザーデータ構築 (A: 夫側, B: 妻側)
        self.user_a = {
            "id": 100,
            "name": "usera",
            "shopname": "Aの道具屋",
            "pass": hash_password("pass123"),
            "money": 20000000, # 2000万
            "rank": 25000, # 名声ポイント25000 (宮殿面会可能)
            "point": 25000,
            "dignity": 1,
            "item": [0] * 100,
            "town_code": "normal"
        }
        self.user_b = {
            "id": 101,
            "name": "userb",
            "shopname": "Bの武器屋",
            "pass": hash_password("pass123"),
            "money": 8000000, # 800万
            "rank": 5000, # 名声不足 (宮殿門前払い)
            "point": 5000,
            "dignity": 0,
            "item": [0] * 100,
            "town_code": "normal"
        }

        file_ops.save_user_full("usera", self.user_a)
        file_ops.save_user_full("userb", self.user_b)

        # システムデータ初期設定
        self.system_data = {
            "lasttime": time.time(),
            "people": 50000,
            "nextid": 102,
            "blockip": "",
            "taxrate": 20,
            "state": {
                "leader": 100,
                "money": 5000000,
                "in": 0,
                "out": 0,
                "develop": 5000
            },
            "evt": 0, # 王様の最初の使命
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
        file_ops.BRIDE_JSON_PATH = self.orig_bride_json_path
        file_ops.BRIDE_LOCK_DIR = self.orig_bride_lock_dir

        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    # --- 1. 宮殿 (Palace) テスト ---

    @patch("cgi_py.shop.palace.print_html")
    def test_palace_view_deny(self, mock_print):
        """
        名声ポイント不足による宮殿門前払い画面の表示検証
        """
        FORM = {}
        session = {"username": "userb", "csrf_token": "token123"}
        cookies = []

        palace_module.palace_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertFalse(context["can_meet"])
        self.assertEqual(context["point"], 5000)

    @patch("cgi_py.shop.palace.print_html")
    def test_palace_view_meet(self, mock_print):
        """
        名声ポイント十分時の宮殿謁見画面・使命表示の検証
        """
        FORM = {}
        session = {"username": "usera", "csrf_token": "token123"}
        cookies = []

        palace_module.palace_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertTrue(context["can_meet"])
        self.assertEqual(context["need_item_id"], 57)
        self.assertEqual(context["need_count"], 300)

    @patch("cgi_py.shop.palace.error")
    @patch("cgi_py.shop.palace.print_html")
    def test_palace_action_fail_lack_item(self, mock_print, mock_error):
        """
        対象アイテム不足時の使命達成失敗（エラー）の検証
        """
        FORM = {}
        session = {"username": "usera", "csrf_token": "token123"}
        cookies = []

        palace_module.palace_action(FORM, session, cookies)
        self.assertTrue(mock_error.called)
        self.assertIn("揃っていません", mock_error.call_args[0][0])

    @patch("cgi_py.shop.palace.print_html")
    def test_palace_action_success(self, mock_print):
        """
        使命達成の正常系検証 (アイテム減算、名声加算、イベント変更)
        """
        # usera にアイテム 57 (index 56) を 350個 持たせる
        user = file_ops.load_user_full("usera")
        user["item"][56] = 350
        file_ops.save_user_full("usera", user)

        FORM = {}
        session = {"username": "usera", "csrf_token": "token123"}
        cookies = []

        palace_module.palace_action(FORM, session, cookies)
        self.assertTrue(mock_print.called)

        # ユーザーデータ確認
        updated_user = file_ops.load_user_full("usera")
        self.assertEqual(updated_user["item"][56], 50) # 350 - 300
        self.assertEqual(updated_user["dignity"], 2) # 1 + 1

        # 次のイベント選出確認
        updated_sys = file_ops.load_system_data()
        self.assertTrue(0 <= updated_sys["evt"] < len(palace_module.PALACE_MISSIONS))

    # --- 2. おねだり・住宅・結婚 (Bride) テスト ---

    @patch("cgi_py.shop.bride.print_html")
    def test_bride_list_view(self, mock_print):
        """
        独身状態での教会一覧表示画面の検証
        """
        FORM = {}
        session = {"username": "usera", "csrf_token": "token123"}
        cookies = []

        bride_module.bride_view(FORM, session, cookies)
        self.assertTrue(mock_print.called)
        context = mock_print.call_args[0][1]
        self.assertFalse(context["married"])
        self.assertIsNone(context["my_bride_no"])

    @patch("cgi_py.shop.bride.error")
    @patch("cgi_py.shop.bride.print_html")
    def test_propose_and_accept_divorce_scenario(self, mock_print, mock_error):
        """
        プロポーズ送信 -> 承諾 -> 倉庫操作 -> 住宅建築 -> 増築 -> 離婚の一連のシナリオ検証
        """
        # 1. usera から userb へプロポーズ (mode = new)
        FORM_NEW = {"mode": "new", "tg": "101"}
        session_a = {"username": "usera", "csrf_token": "token123"}
        cookies = []

        bride_module.bride_action(FORM_NEW, session_a, cookies)
        
        # usera 資金減少、プロポーズデータ作成
        updated_a = file_ops.load_user_full("usera")
        self.assertEqual(updated_a["money"], 15000000) # 2000万 - 500万

        brides_data = bride_module.get_bride_data()
        self.assertEqual(len(brides_data["brides"]), 1)
        self.assertEqual(brides_data["brides"][0]["mode"], 0)
        self.assertEqual(brides_data["brides"][0]["ida"], 100)
        self.assertEqual(brides_data["brides"][0]["idb"], 101)

        bride_no = brides_data["brides"][0]["no"]

        # 2. userb が承諾 (mode = agree)
        FORM_AGREE = {"mode": "agree", "idx": str(bride_no)}
        session_b = {"username": "userb", "csrf_token": "token123"}

        bride_module.bride_action(FORM_AGREE, session_b, cookies)

        # userb 資金減少、夫婦資金が 1000万 になり、mode が 1 (共用倉庫)
        updated_b = file_ops.load_user_full("userb")
        self.assertEqual(updated_b["money"], 3000000) # 800万 - 500万

        brides_data = bride_module.get_bride_data()
        self.assertEqual(brides_data["brides"][0]["mode"], 1)
        self.assertEqual(brides_data["brides"][0]["money"], 10000000) # 夫婦資金 1000万

        # 3. 共用倉庫に資金を保管 (mplus) と 取出 (mminus)
        # usera が 100万G 預ける
        FORM_MPLUS = {"mode": "plus", "idx": str(bride_no), "it": "-1", "num": "1000000"}
        bride_module.bride_action(FORM_MPLUS, session_a, cookies)

        updated_a = file_ops.load_user_full("usera")
        self.assertEqual(updated_a["money"], 14000000) # 1500万 - 100万
        brides_data = bride_module.get_bride_data()
        self.assertEqual(brides_data["brides"][0]["money"], 11000000) # 1000万 + 100万

        # userb が 50万G 引き出す
        FORM_MMINUS = {"mode": "minus", "idx": str(bride_no), "it": "-1", "num": "500000"}
        bride_module.bride_action(FORM_MMINUS, session_b, cookies)

        updated_b = file_ops.load_user_full("userb")
        self.assertEqual(updated_b["money"], 3500000) # 300万 + 50万
        brides_data = bride_module.get_bride_data()
        self.assertEqual(brides_data["brides"][0]["money"], 10500000) # 1100万 - 50万

        # 4. 住宅建築 (mode = con)
        # 夫婦資金が 1050万 なので、足りない (1500万必要)。
        # まずは預入で資金を追加して 1550万G にする。
        # usera が 500万G 預ける
        FORM_MPLUS_ADD = {"mode": "plus", "idx": str(bride_no), "it": "-1", "num": "5000000"}
        bride_module.bride_action(FORM_MPLUS_ADD, session_a, cookies)

        # 建築実行 (place = 1番地)
        FORM_CON = {"mode": "con", "idx": str(bride_no), "place": "1"}
        bride_module.bride_action(FORM_CON, session_a, cookies)

        brides_data = bride_module.get_bride_data()
        self.assertEqual(brides_data["brides"][0]["mode"], 3) # 住宅建築後
        self.assertEqual(brides_data["brides"][0]["place"], 1)
        self.assertEqual(brides_data["brides"][0]["money"], 500000) # 1550万 - 1500万

        # 5. 共用倉庫にアイテム保管 (plus) と 取出 (minus)
        # usera がアイテム 1 (index 0) を 10個 所持
        user_a_detail = file_ops.load_user_full("usera")
        user_a_detail["item"][0] = 10
        file_ops.save_user_full("usera", user_a_detail)

        # 保管 (item_id 1, 数量 4)
        FORM_IPLUS = {"mode": "plus", "idx": str(bride_no), "it": "1", "num": "4"}
        bride_module.bride_action(FORM_IPLUS, session_a, cookies)

        # 確認
        updated_a = file_ops.load_user_full("usera")
        self.assertEqual(updated_a["item"][0], 6) # 10 - 4
        brides_data = bride_module.get_bride_data()
        self.assertEqual(brides_data["brides"][0]["stock"][0], 1)
        self.assertEqual(brides_data["brides"][0]["cnt"][0], 4)

        # 取出 (slot 0, 数量 2)
        FORM_IMINUS = {"mode": "minus", "idx": str(bride_no), "it": "0", "num": "2"}
        bride_module.bride_action(FORM_IMINUS, session_a, cookies)

        # 確認
        updated_a = file_ops.load_user_full("usera")
        self.assertEqual(updated_a["item"][0], 8) # 6 + 2
        brides_data = bride_module.get_bride_data()
        self.assertEqual(brides_data["brides"][0]["cnt"][0], 2) # 4 - 2

        # 6. 増築 (mode = more)
        # 費用 3000万G 必要。資金不足エラーを確認
        FORM_MORE = {"mode": "more", "idx": str(bride_no)}
        bride_module.bride_action(FORM_MORE, session_a, cookies)
        self.assertTrue(mock_error.called)
        self.assertIn("必要です", mock_error.call_args[0][0])

        # 7. 離婚 (mode = divorce)
        FORM_DIVORCE = {"mode": "divorce", "idx": str(bride_no)}
        bride_module.bride_action(FORM_DIVORCE, session_a, cookies)

        brides_data = bride_module.get_bride_data()
        self.assertEqual(len(brides_data["brides"]), 0) # レコード消滅

if __name__ == "__main__":
    unittest.main()
