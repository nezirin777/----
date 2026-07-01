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

import cgi_py.user.req as req_module
from sub_def.file_ops import save_data_atomically, load_data_atomically

def mock_get_item_by_id(item_id):
    if item_id == 1:
        return {"no": 1, "name": "テスト薬草", "price": 100, "scale": "個", "limit": 20, "flag": ""}
    elif item_id == 2:
        return {"no": 2, "name": "テスト剣", "price": 1000, "scale": "本", "limit": 10, "flag": ""}
    elif item_id == 3:
        return {"no": 3, "name": "秘密の薬", "price": 500, "scale": "瓶", "limit": 5, "flag": "r"}
    elif item_id == 4:
        return {"no": 4, "name": "高級鎧", "price": 2000, "scale": "個", "limit": 5, "flag": "o"}
    return None

def mock_get_all_items():
    return [
        {"no": 1, "name": "テスト薬草", "price": 100, "scale": "個", "limit": 20, "flag": ""},
        {"no": 2, "name": "テスト剣", "price": 1000, "scale": "本", "limit": 10, "flag": ""},
        {"no": 3, "name": "秘密の薬", "price": 500, "scale": "瓶", "limit": 5, "flag": "r"},
        {"no": 4, "name": "高級鎧", "price": 2000, "scale": "個", "limit": 5, "flag": "o"}
    ]

    def setUp(self):
        # 一時ディレクトリ作成
        self.test_dir = tempfile.mkdtemp(prefix="test_req_")
        
        # パス設定変更
        import sub_def.file_ops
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

        self.req_file_path = os.path.join(self.test_dir, "data", "request.json")
        self.req_lock_dir = os.path.join(self.test_dir, "data", "locks", "request_lock")

        self.orig_req_root = req_module.PROJECT_ROOT
        req_module.PROJECT_ROOT = self.test_dir

        # ダミーのユーザーデータ構築
        self.play_data = {
            "users": [
                {
                    "id": 101,
                    "name": "req_owner",
                    "shopname": "依頼主の店",
                    "money": 10000,
                    "paytoday": 0,
                    "saletoday": 0,
                    "taxtoday": 0,
                    "item": [0] * 100
                },
                {
                    "id": 102,
                    "name": "req_achiever",
                    "shopname": "達成者の店",
                    "money": 5000,
                    "paytoday": 0,
                    "saletoday": 0,
                    "taxtoday": 0,
                    "item": [0] * 100
                }
            ]
        }
        # 依頼主に「テスト剣 (No.2)」を 3個持たせる (報酬品用)
        self.play_data["users"][0]["item"][1] = 3
        # 達成者に「テスト薬草 (No.1)」を 10個持たせる (依頼品用)
        self.play_data["users"][1]["item"][0] = 10
        
        for u in self.play_data["users"]:
            sub_def.file_ops.save_user_full(u["name"], u)

        # システムデータ初期化
        system_data = sub_def.file_ops.load_system_data()
        system_data["taxrate"] = 10.0
        sub_def.file_ops.save_system_data(system_data)

        # request.json 初期化
        self.requests = []
        save_data_atomically(self.requests, self.req_file_path, self.req_lock_dir)

        # get_item_by_id と get_all_items をモック
        self.patcher1 = patch('cgi_py.user.req.get_item_by_id', side_effect=mock_get_item_by_id)
        self.patcher2 = patch('cgi_py.user.req.get_all_items', side_effect=mock_get_all_items)
        self.patcher1.start()
        self.patcher2.start()

    def tearDown(self):
        self.patcher1.stop()
        self.patcher2.stop()
        import sub_def.file_ops
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir

        req_module.PROJECT_ROOT = self.orig_req_root
        if os.path.exists(self.test_dir):
            shutil.rmtree(self.test_dir)

    def test_req_create_exchange_success(self):
        """
        交換タイプ依頼作成の正常系テスト
        依頼品: テスト薬草 (No.1) &times; 5 (定価 100 * 5 = 500)
        報酬品: テスト剣 (No.2) &times; 1 (定価 1000 * 1 = 1000)
        不釣り合い比率：500 と 1000 は 2倍以内なのでセーフ。
        """
        FORM = {
            "action": "new",
            "prn": "1",  # 依頼品: テスト薬草
            "it": "2",   # 報酬品: テスト剣
            "pr": "5",   # 5個
            "num": "1",  # 1本
            "unit": ""
        }
        session = {"username": "req_owner", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            req_module.req_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("作成完了", output)

        # データ検証
        import sub_def.file_ops
        owner = sub_def.file_ops.load_user_full("req_owner")
        # 報酬品としてテスト剣が 1本減っていること (3 - 1 = 2)
        self.assertEqual(owner["item"][1], 2)
        # 交換タイプなので手数料（税金）は 0円、資金は 10000円のまま
        self.assertEqual(owner["money"], 10000)

        updated_reqs = load_data_atomically(self.req_file_path, self.req_lock_dir)
        self.assertEqual(len(updated_reqs), 1)
        self.assertEqual(updated_reqs[0]["prn"], 1)
        self.assertEqual(updated_reqs[0]["pr"], 5)
        self.assertEqual(updated_reqs[0]["itemno"], 2)
        self.assertEqual(updated_reqs[0]["num"], 1)
        self.assertEqual(updated_reqs[0]["mode"], 0)

    def test_req_create_sale_unit_success(self):
        """
        販売タイプ依頼作成 (単価指定) の正常系テスト
        販売品（報酬品）: テスト剣 (No.2) &times; 2 (定価 1000 * 2 = 2000)
        希望買取価格（依頼品＝資金）: 800円 (単価指定 -> 総額 800 * 2 = 1600円)
        税金：希望価格（1600円）の 10% = 160円
        """
        FORM = {
            "action": "new",
            "prn": "-1",  # 依頼品: 資金
            "it": "2",    # 報酬品: テスト剣
            "pr": "800",  # 単価 800円
            "num": "2",   # 2本
            "unit": "1"   # 単価指定
        }
        session = {"username": "req_owner", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            req_module.req_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("作成完了", output)

        # データ検証
        import sub_def.file_ops
        owner = sub_def.file_ops.load_user_full("req_owner")
        # テスト剣が 2本減っていること (3 - 2 = 1)
        self.assertEqual(owner["item"][1], 1)
        # 税金 160円が引かれていること (10000 - 160 = 9840)
        self.assertEqual(owner["money"], 9840)
        self.assertEqual(owner["taxtoday"], 160)

        updated_reqs = load_data_atomically(self.req_file_path, self.req_lock_dir)
        self.assertEqual(len(updated_reqs), 1)
        self.assertEqual(updated_reqs[0]["pr"], 1600)  # 総額 1600円になっていること

    def test_req_plus_success(self):
        """
        依頼達成 (plus) の正常系テスト
        事前状態: 依頼主が「テスト薬草(No.1) &times; 5」を依頼中。報酬は「テスト剣(No.2) &times; 1」。
        達成者が依頼達成を実行。
        """
        # 事前に依頼を登録
        reqs = [{
            "no": 1,
            "tm": int(time.time()) + 1000,
            "id": 101,  # 依頼主
            "itemno": 2,
            "num": 1,
            "prn": 1,
            "pr": 5,
            "mode": 0
        }]
        save_data_atomically(reqs, self.req_file_path, self.req_lock_dir)

        # 達成者が実行
        FORM = {
            "action": "plus",
            "idx": "1"
        }
        session = {"username": "req_achiever", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            req_module.req_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("取引達成", output)

        # 達成者のデータ検証
        import sub_def.file_ops
        achiever = sub_def.file_ops.load_user_full("req_achiever")
        # 依頼品として提供したテスト薬草が減っていること (10 - 5 = 5)
        self.assertEqual(achiever["item"][0], 5)
        # 報酬のテスト剣が 1本増えていること (0 + 1 = 1)
        self.assertEqual(achiever["item"][1], 1)

        # 依頼のステータス検証
        updated_reqs = load_data_atomically(self.req_file_path, self.req_lock_dir)
        self.assertEqual(updated_reqs[0]["mode"], 102) # 達成者IDがセットされていること

    def test_req_end_success(self):
        """
        未達成依頼の取り下げ (end) の正常系テスト
        """
        # 事前に依頼登録
        reqs = [{
            "no": 1,
            "tm": int(time.time()) + 1000,
            "id": 101,  # 依頼主
            "itemno": 2,
            "num": 1,
            "prn": 1,
            "pr": 5,
            "mode": 0
        }]
        save_data_atomically(reqs, self.req_file_path, self.req_lock_dir)

        FORM = {
            "action": "end",
            "idx": "1"
        }
        session = {"username": "req_owner", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            req_module.req_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("依頼中止", output)

        # 払い戻し検証
        import sub_def.file_ops
        owner = sub_def.file_ops.load_user_full("req_owner")
        # 報酬品（テスト剣 1本）が戻っていること (3 + 1 = 4)
        self.assertEqual(owner["item"][1], 4)

        # レコード削除検証
        updated_reqs = load_data_atomically(self.req_file_path, self.req_lock_dir)
        self.assertEqual(len(updated_reqs), 0)

    def test_req_thank_success(self):
        """
        達成済み依頼の引き取り (thank) の正常系テスト
        """
        # 事前に達成済み依頼登録
        reqs = [{
            "no": 1,
            "tm": int(time.time()) + 1000,
            "id": 101,  # 依頼主
            "itemno": 2,
            "num": 1,
            "prn": 1,
            "pr": 5,
            "mode": 102  # 達成者
        }]
        save_data_atomically(reqs, self.req_file_path, self.req_lock_dir)

        FORM = {
            "action": "thank",
            "idx": "1"
        }
        session = {"username": "req_owner", "csrf_token": "token123"}
        cookies = []

        import io
        with patch('sys.stdout', new=io.StringIO()) as fake_out:
            req_module.req_action(FORM, session, cookies)
            output = fake_out.getvalue()
            self.assertIn("引き取り完了", output)

        # 依頼品の回収検証
        import sub_def.file_ops
        owner = sub_def.file_ops.load_user_full("req_owner")
        # 依頼品のテスト薬草 5個が加算されていること (0 + 5 = 5)
        self.assertEqual(owner["item"][0], 5)

        # レコード削除検証
        updated_reqs = load_data_atomically(self.req_file_path, self.req_lock_dir)
        self.assertEqual(len(updated_reqs), 0)

if __name__ == "__main__":
    unittest.main()
