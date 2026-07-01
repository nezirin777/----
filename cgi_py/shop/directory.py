import os
import sys
import time

from sub_def.file_ops import load_users_index, load_user_detail, load_user_full, load_system_data
from sub_def.item_data import get_all_items, get_item_by_id
from sub_def.utils import print_html, error, redirect

def shop_a_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    商品別一覧 (商品カタログ) (GET)
    """
    username = session.get("username", "")
    my_user = None
    if username:
        my_user = load_user_full(username)
    
    # カテゴリフィルタ (tp)
    try:
        tp = int(FORM.get("tp", "0"))
    except ValueError:
        tp = 0
        
    # 特定商品IDでの検索 (itn)
    try:
        itn = int(FORM.get("itn", "0"))
    except ValueError:
        itn = 0

    users_index = load_users_index()
    # 順位（名声ポイント）の降順でソート
    users_index.sort(key=lambda x: x.get("point", x.get("rank", 0)), reverse=True)
    
    user_ranks = {u["name"]: idx + 1 for idx, u in enumerate(users_index)}

    item_list = []
    
    # 各ユーザーの陳列棚情報を取得
    for u in users_index:
        name = u["name"]
        showcase = u.get("showcase", [])
        prices = u.get("price", [])
        
        # 陳列棚が空なら詳細ファイルをロードしない（I/O最適化）
        has_items = any(item_id > 0 for item_id in showcase)
        if not has_items:
            continue
            
        detail = load_user_detail(name)
        if not detail:
            continue
            
        user_items = detail.get("item", [])
        rank = user_ranks.get(name, 9999)
        
        for idx, item_id in enumerate(showcase):
            if item_id <= 0:
                continue
            
            item_info = get_item_by_id(item_id)
            if not item_info:
                continue
                
            # カテゴリフィルタ
            if tp > 0 and item_info.get("type") != tp:
                continue
                
            # 特定商品検索
            if itn > 0 and item_id != itn:
                continue
                
            price = prices[idx] if idx < len(prices) else 0
            stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            
            item_list.append({
                "seller_id": u["id"],
                "seller_name": name,
                "shopname": u.get("shopname", "無名店舗"),
                "showcase_idx": idx,
                "item_id": item_id,
                "name": item_info.get("name", "Unknown"),
                "price": price,
                "stock": stock,
                "scale": item_info.get("scale", "個"),
                "rank": rank,
                "guild": u.get("guild")
            })

    # 価格の昇順、同額の場合はランク（順位）の昇順（＝名声ポイントの高い店舗が上位）
    item_list.sort(key=lambda x: (x["price"], x["rank"]))

    # ページネーション (1ページ25件)
    try:
        page = int(FORM.get("pg", "0"))
    except ValueError:
        page = 0
    p_rows = 25
    total_items = len(item_list)
    paginated_items = item_list[page:page + p_rows]

    # ドロップダウンリスト用の商品マスタ（指定カテゴリに絞る）
    all_master_items = get_all_items()
    filter_items = []
    for it in all_master_items:
        if tp == 0 or it.get("type") == tp:
            filter_items.append(it)
    filter_items.sort(key=lambda x: x.get("no", 0))

    # カテゴリ一覧
    categories = [
        {"id": 0, "name": "全ジャンル"},
        {"id": 1, "name": "原料"},
        {"id": 2, "name": "本"},
        {"id": 3, "name": "薬"},
        {"id": 4, "name": "剣"},
        {"id": 5, "name": "鎧"},
        {"id": 6, "name": "盾"},
        {"id": 7, "name": "杖"}
    ]

    # 店舗検索用リスト
    all_shops = [{"id": u["id"], "shopname": u["shopname"]} for u in users_index if u["name"] != username]

    context = {
        "title": "商品カタログ (他店)",
        "username": username,
        "my_user": my_user,
        "items": paginated_items,
        "page": page,
        "p_rows": p_rows,
        "total_items": total_items,
        "tp": tp,
        "itn": itn,
        "categories": categories,
        "filter_items": filter_items,
        "all_shops": all_shops,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("shop_a.html", context, cookies_to_set)


def shop_b_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    店舗別一覧 (店舗リスト) (GET)
    """
    username = session.get("username", "")
    my_user = None
    if username:
        my_user = load_user_full(username)

    # 特定店舗の検索 (ds)
    try:
        ds = int(FORM.get("ds", "0"))
    except ValueError:
        ds = 0

    users_index = load_users_index()
    # 順位（名声ポイント）の降順でソート
    users_index.sort(key=lambda x: x.get("point", x.get("rank", 0)), reverse=True)

    shops = []
    for idx, u in enumerate(users_index):
        name = u["name"]
        
        if ds > 0 and u["id"] != ds:
            continue
            
        detail = load_user_detail(name)
        if not detail:
            continue
            
        showcase = u.get("showcase", [])
        prices = u.get("price", [])
        user_items = detail.get("item", [])
        
        showcase_items = []
        for s_idx, item_id in enumerate(showcase):
            if item_id <= 0:
                continue
            item_info = get_item_by_id(item_id)
            if not item_info:
                continue
            stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            price = prices[s_idx] if s_idx < len(prices) else 0
            showcase_items.append({
                "item_id": item_id,
                "name": item_info.get("name", "Unknown"),
                "scale": item_info.get("scale", "個"),
                "stock": stock,
                "price": price,
                "showcase_idx": s_idx,
                "itemtoday": detail.get("itemtoday", {}).get(str(item_id), 0)
            })
            
        shops.append({
            "id": u["id"],
            "name": name,
            "shopname": u.get("shopname", "無名店舗"),
            "rank": idx + 1,
            "icon": u.get("icon", 1),
            "guild": u.get("guild"),
            "showcase": showcase_items,
            "comment": u.get("comment", "")
        })

    # ページネーション (1ページ5件、特定検索時はページネーションなし)
    if ds > 0:
        page = 0
        p_rows = 1
        total_shops = len(shops)
        paginated_shops = shops
    else:
        try:
            page = int(FORM.get("pg", "0"))
        except ValueError:
            page = 0
        p_rows = 5
        total_shops = len(shops)
        paginated_shops = shops[page:page + p_rows]

    all_shops = [{"id": u["id"], "shopname": u["shopname"]} for u in users_index if u["name"] != username]

    # 商品検索用（shop_aへリダイレクトするためのオプション）
    all_master_items = get_all_items()
    all_master_items.sort(key=lambda x: x.get("no", 0))

    context = {
        "title": "店舗一覧 (他店)",
        "username": username,
        "my_user": my_user,
        "shops": paginated_shops,
        "page": page,
        "p_rows": p_rows,
        "total_shops": total_shops,
        "ds": ds,
        "all_shops": all_shops,
        "filter_items": all_master_items,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("shop_b.html", context, cookies_to_set)


def shop_c_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    市場調査画面 (GET)
    """
    username = session.get("username", "")
    my_user = None
    if username:
        my_user = load_user_full(username)

    users_index = load_users_index()
    system_data = load_system_data()

    # 集計辞書の初期化
    stats = {}
    all_items = get_all_items()
    for it in all_items:
        stats[it["no"]] = {
            "todaystock": 0,
            "todayprice": 0,
            "todaysale": 0,
            "yesterdaysale": 0,
            "marketpricelow": None,
            "marketpricehigh": None
        }

    # 各店舗データから陳列・売上を集計
    for u in users_index:
        name = u["name"]
        detail = load_user_detail(name)
        if not detail:
            continue
            
        showcase = u.get("showcase", [])
        prices = u.get("price", [])
        user_items = detail.get("item", [])
        
        # 陳列棚の集計
        for s_idx, item_id in enumerate(showcase):
            if item_id <= 0:
                continue
            stock = user_items[item_id - 1] if item_id - 1 < len(user_items) else 0
            if stock <= 0:
                continue
                
            price = prices[s_idx] if s_idx < len(prices) else 0
            
            it_stats = stats.get(item_id)
            if it_stats:
                it_stats["todaystock"] += stock
                it_stats["todayprice"] += price * stock
                
                low = it_stats["marketpricelow"]
                high = it_stats["marketpricehigh"]
                if low is None or price < low:
                    it_stats["marketpricelow"] = price
                if high is None or price > high:
                    it_stats["marketpricehigh"] = price

        # 今期売上の集計
        itemtoday = detail.get("itemtoday", {})
        for k, v in itemtoday.items():
            try:
                item_id = int(k)
                qty = int(v)
            except ValueError:
                continue
            it_stats = stats.get(item_id)
            if it_stats:
                it_stats["todaysale"] += qty

        # 前期売上の集計
        itemyesterday = detail.get("itemyesterday", {})
        for k, v in itemyesterday.items():
            try:
                item_id = int(k)
                qty = int(v)
            except ValueError:
                continue
            it_stats = stats.get(item_id)
            if it_stats:
                it_stats["yesterdaysale"] += qty

    # 需給バランス計算
    people = system_data.get("people", 500000)
    SALE_SPEED = 12
    seed = people * SALE_SPEED / 150.0
    
    market_list = []
    for it in all_items:
        item_id = it["no"]
        it_stats = stats[item_id]
        
        # 陳列されている商品のみ表示対象とする（Perl仕様）
        if it_stats["todaystock"] == 0:
            continue
            
        stock = it_stats["todaystock"]
        popular = it.get("popular", 0)
        
        if not popular:
            uppoint = 100
        else:
            uppoint = int((stock / seed) * popular)
        
        uppoint = max(10, min(1000, uppoint))
        marketprice = int(it_stats["todayprice"] / stock) if stock > 0 else 0
        
        if uppoint >= 110:
            status_type = "飽和"
            status_class = "saturated"
        elif uppoint <= 90:
            status_type = "不足"
            status_class = "shortage"
        else:
            status_type = "均衡"
            status_class = "balanced"
            
        market_list.append({
            "item_id": item_id,
            "name": it["name"],
            "type": it.get("type", 0),
            "scale": it.get("scale", "個"),
            "todaysale": it_stats["todaysale"],
            "yesterdaysale": it_stats["yesterdaysale"],
            "marketpricelow": it_stats["marketpricelow"] or 0,
            "marketpricehigh": it_stats["marketpricehigh"] or 0,
            "marketprice": marketprice,
            "price": it.get("price", 0),
            "uppoint": uppoint,
            "status_type": status_type,
            "status_class": status_class,
            "sort_val": it.get("sort", 0)
        })

    # 標準の並び順でソート
    market_list.sort(key=lambda x: x["sort_val"])

    # ページネーション (1ページ25件)
    try:
        page = int(FORM.get("pg", "0"))
    except ValueError:
        page = 0
    p_rows = 25
    total_items = len(market_list)
    paginated_items = market_list[page:page + p_rows]

    all_shops = [{"id": u["id"], "shopname": u["shopname"]} for u in users_index if u["name"] != username]
    all_master_items = get_all_items()
    all_master_items.sort(key=lambda x: x.get("no", 0))

    context = {
        "title": "市場調査",
        "username": username,
        "my_user": my_user,
        "items": paginated_items,
        "page": page,
        "p_rows": p_rows,
        "total_items": total_items,
        "all_shops": all_shops,
        "filter_items": all_master_items,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("shop_c.html", context, cookies_to_set)
