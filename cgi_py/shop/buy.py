import os
import sys
import time
from sub_def.file_ops import load_data_atomically, save_data_atomically, load_system_data, load_users_index, load_user_full
from sub_def.item_data import get_item_by_id
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def get_market_showcase(wholestore: list[int]) -> list[dict]:
    """
    市場の在庫が 0 より大きい商品の擬似陳列棚リストを構築する
    """
    showcase = []
    # Perl: foreach my $i (sort {$sortkey[$a]<=>$sortkey[$b]} @wholelist)
    for i, stock_val in enumerate(wholestore):
        try:
            stock = int(stock_val)
        except (ValueError, TypeError):
            stock = 0
        if stock > 0:
            item_id = i + 1
            item_info = get_item_by_id(item_id)
            if not item_info:
                continue

            price = item_info.get("price", 0)
            pricehalf = item_info.get("pricehalf")
            pricebase = item_info.get("pricebase", 0)
            
            # 変動価格計算
            if pricehalf:
                try:
                    pricehalf_val = float(pricehalf)
                    price = int(price / (((stock - pricebase) / pricehalf_val) + 1.0))
                except (ValueError, ZeroDivisionError):
                    pass
                if price <= 0 and item_info.get("price", 0) > 0:
                    price = 1

            showcase.append({
                "item_id": item_id,
                "name": item_info.get("name", "Unknown"),
                "price": price,
                "base_price": item_info.get("price", 0),
                "stock": stock,
                "info": item_info.get("info", ""),
                "limit": item_info.get("limit", "20/10"),
                "scale": item_info.get("scale", "個")
            })
    return showcase

def parse_item_limit(limit_str: str) -> tuple[int, int]:
    """
    "20/10" などの制限文字から (倉庫上限数, 1回仕入れ上限数) をパースして返す。
    デフォルトは (20, 10)。
    """
    if not limit_str:
        return 20, 10
    if "/" in limit_str:
        parts = limit_str.split("/", 1)
        try:
            return int(parts[0]), int(parts[1])
        except ValueError:
            return 20, 10
    try:
        val = int(limit_str)
        return val, val
    except ValueError:
        return 20, 10

def calculate_time_deal(price_total: int, item_id: int, count: int, is_market: bool) -> int:
    """
    取引にかかる所要時間 (秒) を計算
    """
    time_send_item = 1200 # 基本20分 (1200秒)
    if is_market:
        time_send_item = 600 # 市場なら半分 (600秒)
        
    item_info = get_item_by_id(item_id)
    if not item_info or count <= 0:
        return 0
        
    master_price = item_info.get("price", 0)
    mul = 1.0
    
    if price_total and master_price:
        unit_price = price_total / float(count)
        mul = 2.0 - (unit_price / float(master_price))
        
    if (not price_total and master_price) or mul > 2.0:
        mul = 2.0
    elif mul < 0.5:
        mul = 0.5
        
    return int(time_send_item * mul)

def buy_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    購入（仕入れ）確認画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    buy_param = FORM.get("buy")
    if not buy_param or "!" not in buy_param:
        error("無効な仕入れ指定です。")

    try:
        seller_id_str, showcase_idx_str, item_id_str = buy_param.split("!", 2)
        seller_id = int(seller_id_str)
        showcase_idx = int(showcase_idx_str)
        expected_item_id = int(item_id_str)
    except ValueError:
        error("仕入れパラメータが不正です。")

    try:
        system_data = load_system_data()
        users_index = load_users_index()
        my_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not my_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    seller_name = ""
    seller_shopname = ""
    item_id = 0
    price = 0
    stock = 0
    guild_type = 0
    guild_margin = 0
    base_price = 0

    if seller_id == 0:
        # 市場から仕入れ
        seller_name = "マスター"
        seller_shopname = "市場"
        
        # 市場陳列棚を構築
        wholestore = system_data.get("wholestore", [])
        market_showcase = get_market_showcase(wholestore)
        if showcase_idx >= len(market_showcase):
            error("市場に指定された陳列商品は存在しません。")
            
        target_showcase = market_showcase[showcase_idx]
        item_id = target_showcase["item_id"]
        price = target_showcase["price"]
        stock = target_showcase["stock"]
        base_price = price
    else:
        # 他プレイヤー店から仕入れ
        target_seller_idx = None
        for u in users_index:
            if u.get("id") == seller_id:
                target_seller_idx = u
                break
        if not target_seller_idx:
            error("指定された販売店舗が存在しません。")
            
        seller_name = target_seller_idx.get("name", "")
        try:
            target_seller = load_user_full(seller_name, users_index)
        except Exception as e:
            error(f"売り手データロードに失敗しました: {e}")
            
        if not target_seller:
            error("指定された販売店舗が存在しません。")
            
        seller_shopname = target_seller.get("shopname", "")
        
        showcase_list = target_seller.get("showcase", [])
        price_list = target_seller.get("price", [])
        
        if showcase_idx >= len(showcase_list):
            error("指定された陳列棚は空です。")
            
        item_id = showcase_list[showcase_idx]
        price = price_list[showcase_idx]
        
        # ギルド補正の適用
        from cgi_py.shop.guild import check_guild_deal, load_guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR
        guild_data = load_guild_data(GUILD_JSON_PATH, GUILD_LOCK_DIR)
        guild_type, guild_rate, guild_margin = check_guild_deal(
            my_user.get("guild"), target_seller.get("guild"), price, guild_data
        )
        base_price = price
        if guild_type == 1:
            price = base_price - guild_margin
        elif guild_type == 2:
            price = base_price + guild_margin
        
        # 在庫数は売り手の倉庫の数
        seller_items = target_seller.get("item", [])
        stock = seller_items[item_id - 1] if item_id - 1 < len(seller_items) else 0

    if item_id != expected_item_id or item_id == 0:
        error("陳列の商品が変化したか、売り切れました。")

    item_info = get_item_by_id(item_id)
    if not item_info:
        error("商品マスタデータが見つかりません。")

    # 倉庫制限
    limit_total = item_info.get("limit", 20)
    limit_deal = item_info.get("wslimit", 10)
    my_items = my_user.get("item", [])
    my_count = my_items[item_id - 1] if item_id - 1 < len(my_items) else 0
    warehouse_left = limit_total - my_count

    # 資金制限
    my_money = my_user.get("money", 0)
    money_limit = my_money // price if price > 0 else stock

    # 取引可能数上限
    deal_max = min(stock, warehouse_left, limit_deal, money_limit)

    # 持ち時間確認
    now = time.time()
    action_time = now - my_user.get("time", now)
    
    # 簡易時間HMS表記
    def get_time_hms(sec):
        h = sec // 3600
        m = (sec % 3600) // 60
        s = sec % 60
        return f"{h:02d}:{m:02d}:{s:02d}"

    # 代表的な仕入れ数オプションの算出
    qty_options = []
    for qty in (1, 10, 100, 1000):
        if qty <= deal_max:
            usetime = calculate_time_deal(price * qty, item_id, qty, seller_id == 0)
            qty_options.append({
                "qty": qty,
                "label": f"{qty} {item_info.get('scale', '個')}",
                "usetime_str": get_time_hms(usetime)
            })
            
    # 全力・倉庫最大・資金最大などを追加
    special_qtys = [("全部", stock), ("倉庫最大", warehouse_left), ("資金最大", money_limit)]
    for label, qty in special_qtys:
        if 0 < qty <= deal_max and qty not in (1, 10, 100, 1000):
            usetime = calculate_time_deal(price * qty, item_id, qty, seller_id == 0)
            qty_options.append({
                "qty": qty,
                "label": f"{qty} ({label})",
                "usetime_str": get_time_hms(usetime)
            })

    # 表示用コンテキスト
    context = {
        "title": "仕入れ確認",
        "username": username,
        "shopname": my_user.get("shopname", ""),
        "seller_id": seller_id,
        "seller_shopname": seller_shopname,
        "seller_name": seller_name,
        "item_id": item_id,
        "item_name": item_info.get("name", ""),
        "item_info": item_info.get("info", ""),
        "scale": item_info.get("scale", "個"),
        "price": price,
        "stock": stock,
        "my_count": my_count,
        "limit_total": limit_total,
        "warehouse_left": warehouse_left,
        "deal_max": deal_max,
        "qty_options": qty_options,
        "showcase_idx": showcase_idx,
        "guild_type": guild_type,
        "guild_margin": guild_margin,
        "base_price": base_price,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("buy.html", context, cookies_to_set)

def buy_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    仕入れ実行処理 (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    # パラメータ取得
    try:
        seller_id = int(FORM.get("seller_id", "-1"))
        showcase_idx = int(FORM.get("showcase_idx", "-1"))
        item_id = int(FORM.get("item_id", "-1"))
        expected_price = int(FORM.get("price", "-1"))
    except ValueError:
        error("パラメータが不正です。")

    # 仕入れ数
    num1_str = FORM.get("num1", "0")
    num2_str = FORM.get("num2", "")
    
    qty_str = num2_str.strip() if num2_str.strip() else num1_str
    try:
        qty = int(qty_str)
    except ValueError:
        error("仕入れ数量には半角数字を入力してください。")

    if qty <= 0:
        error("仕入れ数量は1個以上にしてください。")
    
    from sub_def.file_ops import load_user_full, save_user_full, load_system_data, save_system_data, load_users_index
    from cgi_py.shop.guild import GUILD_JSON_PATH, GUILD_LOCK_DIR, load_guild_data, save_guild_data
    from exLock import exLock
    
    guild_lock = exLock(GUILD_LOCK_DIR)
    if not guild_lock.lock():
        error("システムロックに失敗しました(guild)。")

    try:
        guild_data = load_guild_data(GUILD_JSON_PATH, GUILD_LOCK_DIR)

        # 1. 買い手取得
        buyer = load_user_full(username)
        if not buyer:
            error("ユーザーデータが見つかりません。再度ログインしてください。")

        # 2. 売り手情報と価格・在庫の検証
        seller_user = None
        seller_name = ""
        stock = 0
        price = 0
        guild_type = 0
        guild_margin = 0
        base_price = 0

        if seller_id == 0:
            # 市場
            system_data = load_system_data()
            wholestore = system_data.get("wholestore", [])
            market_showcase = get_market_showcase(wholestore)
            if showcase_idx >= len(market_showcase):
                error("市場の陳列商品が見つかりません。")
                
            target_showcase = market_showcase[showcase_idx]
            if target_showcase["item_id"] != item_id:
                error("市場の陳列商品が変更されたか売り切れました。")
                
            price = target_showcase["price"]
            base_price = price
            stock = target_showcase["stock"]
        else:
            # 一般店舗
            users_index = load_users_index()
            for u in users_index:
                if u.get("id") == seller_id:
                    seller_name = u.get("name")
                    break
            if not seller_name:
                error("売り手店舗が見つかりません。")
                
            seller_user = load_user_full(seller_name, users_index)
            if not seller_user:
                error("売り手店舗が見つかりません。")
                
            showcase_list = seller_user.get("showcase", [])
            price_list = seller_user.get("price", [])
            
            if showcase_idx >= len(showcase_list) or showcase_list[showcase_idx] != item_id:
                error("陳列棚の商品が変更されたか売り切れました。")
                
            price = price_list[showcase_idx]
            
            # ギルド補正の適用
            from cgi_py.shop.guild import check_guild_deal
            guild_type, guild_rate, guild_margin = check_guild_deal(
                buyer.get("guild"), seller_user.get("guild"), price, guild_data
            )
            base_price = price
            if guild_type == 1:
                price = base_price - guild_margin
            elif guild_type == 2:
                price = base_price + guild_margin
                
            seller_items = seller_user.get("item", [])
            stock = seller_items[item_id - 1] if item_id - 1 < len(seller_items) else 0

        if price != expected_price:
            error(f"商品の価格が変動しました。元の画面に戻ってやり直してください。(現在: {price}円)")

        if qty > stock:
            error(f"販売在庫数が足りません。(在庫: {stock}個)")

        # 3. 買い手の制限チェック
        item_info = get_item_by_id(item_id)
        if not item_info:
            error("商品マスタデータが見つかりません。")

        limit_total = item_info.get("limit", 20)
        limit_deal = item_info.get("wslimit", 10)
        buyer_items = buyer.get("item", [])
        buyer_count = buyer_items[item_id - 1] if item_id - 1 < len(buyer_items) else 0
        
        if buyer_count + qty > limit_total:
            error(f"倉庫の上限数({limit_total}個)を超えてしまうため仕入れできません。(現在: {buyer_count}個所持)")
            
        if qty > limit_deal:
            error(f"1回の仕入れ上限数({limit_deal}個)を超えています。")

        # 資金チェック
        price_total = price * qty
        if buyer.get("money", 0) < price_total:
            error("手元資金が足りません。")

        # 時間チェック
        usetime = calculate_time_deal(price_total, item_id, qty, seller_id == 0)
        now = time.time()
        buyer_time = buyer.get("time", now)
        available_time = now - buyer_time
        
        if available_time < usetime:
            error("行動時間が足りません。回復を待つか、数量を減らしてください。")

        # 4. トランザクション処理 (データ書き換え)
        # 買い手
        buyer["money"] -= price_total
        buyer["time"] = buyer_time + usetime
        # 倉庫に加算
        while len(buyer["item"]) < item_id:
            buyer["item"].append(0)
        
        try:
            buyer_stock = int(buyer["item"][item_id - 1])
        except (ValueError, TypeError):
            buyer_stock = 0
        buyer["item"][item_id - 1] = buyer_stock + qty

        # 売り手
        if seller_id == 0:
            # 市場在庫を減算
            try:
                market_stock = int(system_data["wholestore"][item_id - 1])
            except (ValueError, TypeError):
                market_stock = 0
            system_data["wholestore"][item_id - 1] = market_stock - qty
            # システムデータ書き込み
            save_system_data(system_data)
        else:
            # 他プレイヤー (通常陳列価格 base_price で受取る)
            seller_user["money"] += base_price * qty
            # 倉庫から減算
            try:
                seller_stock = int(seller_user["item"][item_id - 1])
            except (ValueError, TypeError):
                seller_stock = 0
            seller_user["item"][item_id - 1] = seller_stock - qty

            # ギルド資金の決済移動
            if guild_type == 1:
                bg = buyer.get("guild")
                if bg and bg in guild_data.get("guilds", {}):
                    guild_data["guilds"][bg]["money"] -= guild_margin * qty
                    guild_data["guilds"][bg]["out"] = guild_data["guilds"][bg].get("out", 0) + guild_margin * qty
            elif guild_type == 2:
                sg = seller_user.get("guild")
                if sg and sg in guild_data.get("guilds", {}):
                    guild_data["guilds"][sg]["money"] += guild_margin * qty
                    guild_data["guilds"][sg]["in"] = guild_data["guilds"][sg].get("in", 0) + guild_margin * qty

        # 売り手データ書き込み
        if seller_id != 0 and seller_user:
            save_user_full(seller_name, seller_user)

        # 買い手データ書き込み
        save_user_full(username, buyer)

        # ギルドデータ書き込み
        save_guild_data(guild_data, GUILD_JSON_PATH, GUILD_LOCK_DIR)

    except Exception as e:
        error(f"仕入れ処理中にエラーが発生しました: {e}")
    finally:
        guild_lock.unlock()

    context = {
        "title": "仕入れ完了",
        "username": username,
        "shopname": buyer.get("shopname", ""),
        "item_name": item_info.get("name", ""),
        "qty": qty,
        "scale": item_info.get("scale", "個"),
        "price_total": price_total,
        "usetime_str": f"{usetime // 60}分{usetime % 60}秒"
    }
    print_html("buy_success.html", context, cookies_to_set)

def market_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    市場（仕入れ先）の商品リスト画面 (GET)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    from sub_def.file_ops import load_system_data, load_user_full
    try:
        system_data = load_system_data()
        my_user = load_user_full(username)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not my_user:
        error("ユーザーデータが見つかりません。再度ログインしてください。")

    data = system_data

    wholestore = data.get("wholestore", [])
    market_showcase = get_market_showcase(wholestore)
    
    # 自分の所持数を各商品に追加
    my_items = my_user.get("item", [])
    for item in market_showcase:
        item_id = item["item_id"]
        my_count = my_items[item_id - 1] if item_id - 1 < len(my_items) else 0
        item["my_count"] = my_count

    context = {
        "title": "市場 (仕入れ)",
        "username": username,
        "shopname": my_user.get("shopname", ""),
        "money": my_user.get("money", 0),
        "market_list": market_showcase,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("market.html", context, cookies_to_set)

