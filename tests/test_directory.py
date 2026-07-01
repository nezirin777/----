import os
import sys
import unittest
import shutil
import tempfile
from unittest.mock import patch, MagicMock

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

import cgi_py.shop.directory as directory_module
from sub_def.file_ops import save_data_atomically

class TestShopDirectory(unittest.TestCase):
    def setUp(self):
        # 一時ディレクトリのセットアップ
        self.test_dir = tempfile.mkdtemp(prefix="test_dir_")
        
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

        # ダミーのユーザー登録情報 (users_index.json 用)
        # shop1: 順位最上位 (point=500)、価格 100
        # shop2: 順位中位 (point=300)、価格 100
        # shop3: 順位下位 (point=100)、価格 50
        self.users_index_data = [
            {
                "id": 1,
                "name": "trainer_1",
                "shopname": "一番店",
                "point": 500,
                "rank": 1,
                "guild": "g1",
                "showcase": [10, 0, 0],
                "price": [100, 0, 0]
            },
            {
                "id": 2,
                "name": "trainer_2",
                "shopname": "二番店",
                "point": 300,
                "rank": 2,
                "guild": "",
                "showcase": [10, 20, 0],
                "price": [100, 200, 0]
            },
            {
                "id": 3,
                "name": "trainer_3",
                "shopname": "三番店",
                "point": 100,
                "rank": 3,
                "guild": "g2",
                "showcase": [10, 0, 0],
                "price": [50, 0, 0]
            }
        ]
        sub_def.file_ops.save_users_index(self.users_index_data)

        # 各ユーザーの詳細データの保存 (倉庫アイテム、売上履歴を定義)
        self.user_details = {
            "trainer_1": {
                "id": 1, "name": "trainer_1", "shopname": "一番店",
                "money": 100000, "item": [0]*9 + [5], # アイテム10 (本執筆キット) を 5 個所持
                "itemtoday": {"10": 2}, "itemyesterday": {"10": 1}
            },
            "trainer_2": {
                "id": 2, "name": "trainer_2", "shopname": "二番店",
                "money": 80000, "item": [0]*9 + [10] + [0]*9 + [8], # アイテム10を10個、アイテム20を8個
                "itemtoday": {"10": 1, "20": 4}, "itemyesterday": {"10": 3, "20": 2}
            },
            "trainer_3": {
                "id": 3, "name": "trainer_3", "shopname": "三番店",
                "money": 50000, "item": [0]*9 + [2], # アイテム10 を 2 個所持
                "itemtoday": {"10": 0}, "itemyesterday": {"10": 0}
            }
        }
        for name, data in self.user_details.items():
            sub_def.file_ops.save_user_detail(name, data)

        # システムデータの初期化 (people = 500000)
        self.system_data = {
            "people": 500000,
            "maintenance": False
        }
        sub_def.file_ops.save_system_data(self.system_data)

        # アイテムマスタデータのモック
        self.mock_items = [
            {"no": 10, "name": "本執筆キット", "type": 2, "scale": "個", "price": 5000, "popular": 1728000, "sort": 1},
            {"no": 20, "name": "剣の鍛え方", "type": 4, "scale": "冊", "price": 50000, "popular": 172800, "sort": 2}
        ]
        
        # モックパッチの設定
        self.patcher_all = patch("cgi_py.shop.directory.get_all_items", return_value=self.mock_items)
        self.patcher_id = patch("cgi_py.shop.directory.get_item_by_id", side_effect=self.get_item_by_id_mock)
        self.patcher_print = patch("cgi_py.shop.directory.print_html")

        self.mock_get_all = self.patcher_all.start()
        self.mock_get_id = self.patcher_id.start()
        self.mock_print = self.patcher_print.start()

    def tearDown(self):
        self.patcher_all.stop()
        self.patcher_id.stop()
        self.patcher_print.stop()

        import sub_def.file_ops
        sub_def.file_ops.SAVE_DATA_DIR = self.orig_save_data_dir
        sub_def.file_ops.SYSTEM_JSON_PATH = self.orig_system_json_path
        sub_def.file_ops.SYSTEM_LOCK_DIR = self.orig_system_lock_dir
        sub_def.file_ops.USERS_INDEX_PATH = self.orig_users_index_path
        sub_def.file_ops.USERS_INDEX_LOCK_DIR = self.orig_users_index_lock_dir
        sub_def.file_ops.USERS_DETAIL_DIR = self.orig_users_detail_dir
        sub_def.file_ops.USERS_DETAIL_LOCK_DIR = self.orig_users_detail_lock_dir
        shutil.rmtree(self.test_dir)

    def get_item_by_id_mock(self, item_id):
        for it in self.mock_items:
            if it["no"] == item_id:
                return it
        return None

    def test_shop_a_view_sorting_and_filtering(self):
        """
        shop-a 商品別一覧:
        - 三番店の価格 50 が最初に来るべき。
        - 一番店と二番店は価格 100 で同額なので、順位が上の「一番店 (rank 1)」が「二番店 (rank 2)」より上に来るべき。
        """
        FORM = {"tp": "0", "itn": "0", "pg": "0"}
        session = {"username": "trainer_1", "csrf_token": "token123"}
        cookies_to_set = []

        directory_module.shop_a_view(FORM, session, cookies_to_set)

        self.mock_print.assert_called_once()
        template_name, context, _ = self.mock_print.call_args[0]
        self.assertEqual(template_name, "shop_a.html")

        items = context["items"]
        # アイテム数は、陳列棚に有効登録されている4件 (trainer_1:10, trainer_2:10, trainer_2:20, trainer_3:10)
        self.assertEqual(len(items), 4)

        # 順序の検証:
        # 1位: trainer_3 (item 10, price 50, rank 3)
        # 2位: trainer_1 (item 10, price 100, rank 1)  <- 価格100の中で一番高順位
        # 3位: trainer_2 (item 10, price 100, rank 2)  <- 価格100の中で二番目
        # 4位: trainer_2 (item 20, price 200, rank 2)
        self.assertEqual(items[0]["seller_name"], "trainer_3")
        self.assertEqual(items[0]["price"], 50)

        self.assertEqual(items[1]["seller_name"], "trainer_1")
        self.assertEqual(items[1]["price"], 100)

        self.assertEqual(items[2]["seller_name"], "trainer_2")
        self.assertEqual(items[2]["item_id"], 10)
        self.assertEqual(items[2]["price"], 100)

        self.assertEqual(items[3]["seller_name"], "trainer_2")
        self.assertEqual(items[3]["item_id"], 20)
        self.assertEqual(items[3]["price"], 200)

        # ジャンルフィルタ (tp = 4 => 剣のジャンル = アイテム20のみ)
        self.mock_print.reset_mock()
        FORM_tp = {"tp": "4", "itn": "0"}
        directory_module.shop_a_view(FORM_tp, session, cookies_to_set)
        _, context_tp, _ = self.mock_print.call_args[0]
        self.assertEqual(len(context_tp["items"]), 1)
        self.assertEqual(context_tp["items"][0]["item_id"], 20)

    def test_shop_b_view_shop_list(self):
        """
        shop-b 店舗別一覧:
        - 名声ポイントの降順で店舗が表示されるか。
        - ds 指定時に特定店舗のみが抽出されるか。
        """
        FORM = {"ds": "0", "pg": "0"}
        session = {"username": "trainer_1", "csrf_token": "token123"}
        cookies_to_set = []

        directory_module.shop_b_view(FORM, session, cookies_to_set)

        self.mock_print.assert_called_once()
        template_name, context, _ = self.mock_print.call_args[0]
        self.assertEqual(template_name, "shop_b.html")

        shops = context["shops"]
        self.assertEqual(len(shops), 3)
        # ソート順: trainer_1 (rank 1), trainer_2 (rank 2), trainer_3 (rank 3)
        self.assertEqual(shops[0]["name"], "trainer_1")
        self.assertEqual(shops[1]["name"], "trainer_2")
        self.assertEqual(shops[2]["name"], "trainer_3")

        # trainer_2 の陳列棚にはアイテム10(10個)とアイテム20(8個)があることを検証
        t2_showcase = shops[1]["showcase"]
        self.assertEqual(len(t2_showcase), 2)
        self.assertEqual(t2_showcase[0]["item_id"], 10)
        self.assertEqual(t2_showcase[0]["stock"], 10)
        self.assertEqual(t2_showcase[1]["item_id"], 20)
        self.assertEqual(t2_showcase[1]["stock"], 8)

        # 特定店舗検索 (ds = 3 => trainer_3 のみ)
        self.mock_print.reset_mock()
        FORM_ds = {"ds": "3"}
        directory_module.shop_b_view(FORM_ds, session, cookies_to_set)
        _, context_ds, _ = self.mock_print.call_args[0]
        self.assertEqual(len(context_ds["shops"]), 1)
        self.assertEqual(context_ds["shops"][0]["name"], "trainer_3")

    def test_shop_c_view_market_stats(self):
        """
        shop-c 市場調査:
        - 陳列されているアイテムのみ表示されるか（アイテム10と20）。
        - 在庫数の合計、売上の合計、価格レンジが正しく計算されるか。
        - 需給バランス status_class (不足/飽和/均衡) が正確に判定されるか。
        """
        FORM = {}
        session = {"username": "trainer_1", "csrf_token": "token123"}
        cookies_to_set = []

        directory_module.shop_c_view(FORM, session, cookies_to_set)

        self.mock_print.assert_called_once()
        template_name, context, _ = self.mock_print.call_args[0]
        self.assertEqual(template_name, "shop_c.html")

        items = context["items"]
        # 有効な陳列在庫があるアイテム10とアイテム20の2件が表示される
        self.assertEqual(len(items), 2)

        # アイテム 10 (本執筆キット) の検証
        # 陳列在庫合計: trainer_1:5 + trainer_2:10 + trainer_3:2 = 17
        # 陳列価格合計: 100*5 + 100*10 + 50*2 = 1600. 平均価格 = 1600 / 17 = 94
        # 最安値: 50, 最高値: 100
        # 今期売上合計: 2(t1) + 1(t2) + 0(t3) = 3
        # 前期売上合計: 1(t1) + 3(t2) + 0(t3) = 4
        it10 = next(it for it in items if it["item_id"] == 10)
        self.assertEqual(it10["marketpricelow"], 50)
        self.assertEqual(it10["marketpricehigh"], 100)
        self.assertEqual(it10["marketprice"], 94)
        self.assertEqual(it10["todaysale"], 3)
        self.assertEqual(it10["yesterdaysale"], 4)

        # 需給バランス (uppoint) の検証:
        # stock = 17, seed = 500000 * 12 / 150.0 = 40000. popular = 1728000
        # uppoint = int(17 / 40000 * 1728000) = int(0.000425 * 1728000) = 734
        # 734 >= 110 なので「飽和」
        self.assertEqual(it10["uppoint"], 734)
        self.assertEqual(it10["status_type"], "飽和")
        self.assertEqual(it10["status_class"], "saturated")

        # アイテム 20 (剣の鍛え方) の検証
        # 陳列在庫合計: trainer_2:8 = 8
        # 最安値/最高値/平均: 200
        # 今期売上: 4, 前期売上: 2
        # popular = 172800
        # uppoint = int(8 / 40000 * 172800) = int(0.0002 * 172800) = 34
        # 34 <= 90 なので「不足」
        it20 = next(it for it in items if it["item_id"] == 20)
        self.assertEqual(it20["marketpricelow"], 200)
        self.assertEqual(it20["marketpricehigh"], 200)
        self.assertEqual(it20["marketprice"], 200)
        self.assertEqual(it20["todaysale"], 4)
        self.assertEqual(it20["yesterdaysale"], 2)
        self.assertEqual(it20["uppoint"], 34)
        self.assertEqual(it20["status_type"], "不足")
        self.assertEqual(it20["status_class"], "shortage")

if __name__ == "__main__":
    unittest.main()
