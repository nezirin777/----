import os
import sys
import time
import math
import random
from typing import Any

import sub_def.file_ops as file_ops
from sub_def.file_ops import (
    load_system_data,
    save_system_data,
    load_users_index,
    save_users_index,
    load_user_full,
    save_user_full,
    push_log
)
from sub_def.item_data import get_all_items, get_item_by_id

# ギルドデータ関連のインポート
from cgi_py.shop.guild import load_guild_data, save_guild_data

# 定数定義
# 売上計算などのシミュレーションパラメータ
SALE_SPEED = 2.0
POP_DOWN_RATE = 1.5
EXP_DOWN_RATE = 10
EXP_DOWN_POINT = 1
EXPIRE_TIME = 86400 * 14  # 14日間放置で自動閉店
ONE_DAY_TIME = 86400  # 1日

SHOWCASE_COST = [0, 50, 150, 450, 1350, 4050, 12150]

def safe_int(val: Any, default: int = 0) -> int:
    if val is None:
        return default
    if isinstance(val, (int, float)):
        return int(val)
    val_str = str(val).strip()
    if not val_str:
        return default
    if val_str.startswith("-") and val_str[1:].isdigit():
        return int(val_str)
    if val_str.isdigit():
        return int(val_str)
    return default

def process_turn(system_data: dict) -> None:
    """
    自動ターン進行処理のエントリポイント。
    5分以上経過していれば、1ターン(300秒)ずつ時間を進めて処理を行う。
    """
    now = time.time()
    lasttime = system_data.get("lasttime", now)
    
    # 経過秒数
    elapsed = int(now - lasttime)
    if elapsed < 300:
        return

    # 何ターン処理するか
    turns = elapsed // 300
    
    # ロック下で実行されることが前提 (呼出元でロックを取得しているため、ここではロックを再取得しない)
    for _ in range(turns):
        # 1ターン (300秒) 進める
        next_time = lasttime + 300
        
        # ターン処理の実行
        _run_single_turn(system_data, 300)
        
        # 日付境界を跨いだかどうか
        if int(lasttime / 86400) < int(next_time / 86400):
            # 日次決済処理 (期間更新) の実行
            _run_period_update(system_data)
            
        lasttime = next_time

    # 時間を最新に更新
    system_data["lasttime"] = lasttime

def _run_single_turn(system_data: dict, timespan: int) -> None:
    """
    1ターン (通常300秒) の処理
    """
    users_index = load_users_index()
    if not users_index:
        return

    # 全ユーザーデータをロード
    users = []
    for item in users_index:
        full = load_user_full(item["name"], users_index)
        if full:
            users.append(full)

    if not users:
        return

    items_master = get_all_items()
    # ID引き用のマップ
    items_by_id = {it["no"]: it for it in items_master}

    # 商品マスタの人気度総和
    itemranksum = sum(it.get("popular", 0) for it in items_master if "popular" in it)

    # 専門店ボーナスの算出と dtranksum の計算
    dtranksum = 0
    for u in users:
        u["temprank"] = u.get("rank", 5000)
        
        # 専門店判定：出品している全商品の type が同じか
        showcase_count = u.get("showcasecount", 1)
        showcase = u.get("showcase", [])[:showcase_count]
        
        group = -1
        is_specialist = True
        has_items = False
        
        for item_id in showcase:
            if item_id and item_id in items_by_id:
                has_items = True
                it_type = items_by_id[item_id].get("type", -1)
                if group != -1 and group != it_type:
                    is_specialist = False
                    break
                group = it_type
                
        if has_items and is_specialist and group != -1:
            u["temprank"] += 1000
            
        dtranksum += u["temprank"]

    if dtranksum == 0:
        dtranksum = 1

    # 各商品のベース購入顧客数 (buypeople) の計算
    people = system_data.get("people", 100000)
    state = system_data.get("state", {})
    taxrate = state.get("taxrate", 0.0)

    buypeople_by_item = {}
    for it in items_master:
        it_id = it.get("no")
        popular = safe_int(it.get("popular", 0))
        if popular > 0:
            buypeople_by_item[it_id] = people * SALE_SPEED / popular * timespan / 86400.0
        else:
            buypeople_by_item[it_id] = 0.0

    # 各出品商品の価格比 (buypeoplebase) の集計
    buypeoplebase_by_item = {}
    for u in users:
        showcase_count = u.get("showcasecount", 1)
        showcase = u.get("showcase", [])[:showcase_count]
        price_list = u.get("price", [])[:showcase_count]
        user_items = u.get("item", [])

        for idx, item_id in enumerate(showcase):
            if item_id and item_id in items_by_id:
                # 倉庫在庫がある場合のみ
                if len(user_items) >= item_id and user_items[item_id - 1] > 0:
                    price = price_list[idx] if idx < len(price_list) else 0
                    base_price = safe_int(items_by_id[item_id].get("price", 1000))
                    if price > 0:
                        pow_val = 4 if idx == 0 else 3
                        ratio = base_price / price
                        buypeoplebase_by_item[item_id] = buypeoplebase_by_item.get(item_id, 0.0) + (ratio ** pow_val)

    # 実際の売上処理
    count_DT = len(users)
    for u in users:
        showcase_count = u.get("showcasecount", 1)
        showcase = u.get("showcase", [])[:showcase_count]
        price_list = u.get("price", [])[:showcase_count]
        user_items = u.get("item", [])
        
        # 今日売れたもの統計用
        itemtoday = u.get("itemtoday", {})

        rankup = 0.0
        rankdown = 0.0
        salesum = 0
        
        # 出品中の商品の重複カウント (維持費計算用)
        showcaseitemno = {}
        for item_id in showcase:
            if item_id:
                showcaseitemno[item_id] = showcaseitemno.get(item_id, 0) + 1

        for idx, item_id in enumerate(showcase):
            if item_id and item_id in items_by_id:
                if len(user_items) >= item_id and user_items[item_id - 1] > 0:
                    price = price_list[idx] if idx < len(price_list) else 0
                    if price <= 0:
                        continue

                    base_price = safe_int(items_by_id[item_id].get("price", 1000))
                    
                    # イチ押し補正
                    ichioshi = 4 if idx == 0 else 3
                    
                    # 購入顧客数期待値の算出
                    bp_item = buypeople_by_item.get(item_id, 0.0)
                    bp_base = buypeoplebase_by_item.get(item_id, 0.0)
                    
                    buypeopletemp = bp_item * ((base_price / price) ** ichioshi) / (bp_base + 1.0)
                    buypeople_store = (u["temprank"] / (dtranksum / count_DT)) * buypeopletemp
                    
                    # 乱数による実際の販売数
                    ratio = base_price / price
                    if ratio < 1:
                        # 割高な場合のさらに急激な減衰
                        diff = price - base_price
                        if diff > 0:
                            ratio = ratio / (diff / 10000.0)
                    
                    sale = 0
                    if buypeople_store > 0:
                        sale = random.uniform(0, buypeople_store * (ratio if ratio > 1.0 else 1.0))
                    
                    if 0.0 < sale < 1.0:
                        if random.random() < sale:
                            sale = 1
                        else:
                            sale = 0
                    sale = int(sale)
                    
                    if sale > 0:
                        # 倉庫在庫の上限チェック
                        if sale > user_items[item_id - 1]:
                            sale = user_items[item_id - 1]
                            
                        # 売上金額
                        saleprice = sale * price
                        # 税金 (四捨五入)
                        tax = int(saleprice * taxrate)
                        
                        u["money"] = u.get("money", 0) + (saleprice - tax)
                        u["saletoday"] = u.get("saletoday", 0) + saleprice
                        u["taxtoday"] = u.get("taxtoday", 0) + tax
                        
                        # 在庫減算
                        user_items[item_id - 1] -= sale
                        
                        # 本日の売上統計
                        itemtoday[str(item_id)] = itemtoday.get(str(item_id), 0) + sale
                        
                        # 人気 (rank) の上昇
                        rankupmulti = ((10.0 - (u.get("rank", 5000) / 1000.0)) ** 2) / 5.0
                        marketprice = items_by_id[item_id].get("marketprice", base_price)
                        pricerate = min(2.0, marketprice / price)
                        
                        uppoint = safe_int(items_by_id[item_id].get("uppoint", 10))
                        point = safe_int(items_by_id[item_id].get("point", 1))
                        
                        if uppoint > 0:
                            rankupsale = random.uniform(0, rankupmulti / uppoint * point / 10.0 * sale * pricerate)
                        else:
                            rankupsale = 0.0
                            
                        rankupsale = min(timespan / 3.0, rankupsale)
                        rankup += rankupsale
                        
                        # 売り切れ時の人気低下
                        if user_items[item_id - 1] == 0:
                            rankdown += (u.get("rank", 5000) / 100.0) ** 3 / 1000.0
                            
                        salesum += sale

        # 時間経過による人気の減衰
        rankdown += math.sqrt(timespan) * ((u.get("rank", 5000) / 1000.0) ** POP_DOWN_RATE) / (pow(5.0, POP_DOWN_RATE) * 20.0) * showcase_count
        
        # 人気の上下決定
        rankupdown = abs(rankup - rankdown)
        if rankupdown < 1.0 and rankdown > 0.0:
            if random.random() < rankupdown:
                rankupdown = 1.0
            else:
                rankupdown = 0.0
                
        if rankup > rankdown:
            u["rank"] = u.get("rank", 5000) + int(rankupdown)
        else:
            u["rank"] = u.get("rank", 5000) - int(rankupdown)
            
        u["rank"] = max(0, min(10000, u["rank"]))

        # 在庫維持費の計算
        costsum = 0
        for it_id, it in items_by_id.items():
            if len(user_items) >= it_id and user_items[it_id - 1] > 0:
                cnt = user_items[it_id - 1]
                # 出品中のものは維持費が 1/10 に軽減される
                if showcaseitemno.get(it_id, 0) > 0:
                    cnt /= 10.0
                costsum += safe_int(it.get("cost", 10)) * cnt
                
        # costtoday に累積
        cost_inc = costsum * timespan / 86400.0
        u["costtoday"] = u.get("costtoday", 0.0) + cost_inc
        u["trush"] = u.get("trush", 0) + int(cost_inc)

        # 反映
        u["item"] = user_items
        u["itemtoday"] = itemtoday
        
        # ユーザーデータ保存
        save_user_full(u["name"], u)

    # 市場在庫 (wholestore) の補充・消費
    wholestore = [safe_int(x) for x in system_data.get("wholestore", [])]
    while len(wholestore) < len(items_master):
        wholestore.append(0)

    for it in items_master:
        it_id = it.get("no")
        plus = safe_int(it.get("plus", 0))
        if plus != 0:
            add = (timespan / abs(plus)) * people / (100000.0 / ((50 + count_DT - 1) * 0.2 + 1.0))
            if add > 0:
                add = add / 2.0 + random.uniform(0, add / 2.0)
            else:
                add = 0
                
            if 0 < add < 1:
                if random.random() < add:
                    add = 1
                else:
                    add = 0
            add = int(add)

            idx = it_id - 1
            if plus > 0:
                wholestore[idx] += add
            else:
                wholestore[idx] -= add
                
            # 在庫範囲クリップ
            wholestore[idx] = max(0, min(999999, wholestore[idx]))

    system_data["wholestore"] = wholestore


def _run_period_update(system_data: dict) -> None:
    """
    日次更新 (日付の境界を跨いだときの決済処理)
    """
    users_index = load_users_index()
    if not users_index:
        return

    # ギルドデータのロード
    guild_data = load_guild_data()

    # 全ユーザーデータのロード
    users = []
    for item in users_index:
        full = load_user_full(item["name"], users_index)
        if full:
            users.append(full)

    if not users:
        return

    # ポイント順ソート
    users.sort(key=lambda u: safe_int(u.get("point", u.get("rank", 0))), reverse=True)

    # 1. 優勝者 (ポイント1位) の rankingcount 加算と新聞ログ
    top_user = users[0]
    top_user["rankingcount"] = top_user.get("rankingcount", 0) + 1
    
    count_str = "初優勝" if top_user["rankingcount"] == 1 else f"{top_user['rankingcount']}回目の優勝"
    push_log(1, 0, f"【新聞】本日の優勝は「{top_user.get('shopname')}」でした！{count_str}、おめでとうございます！")
    push_log(1, 0, f"【新聞】優勝時ポイント: {top_user.get('point', 0)}点")

    # 2. 各種日次決済、維持費徴収、ギルド会費徴収、放置店舗削除
    taxin = 0
    now = time.time()
    
    # 削除対象店舗
    deleted_names = []
    
    # 詳細アイテム読み込み用
    items_master = get_all_items()
    items_by_id = {it["no"]: it for it in items_master}

    for idx, u in enumerate(users):
        # 放置店舗チェック
        foundation = u.get("foundation", now)
        lastlogin = u.get("lastlogin", now)
        
        if (now - foundation > 43200) and (u.get("blocklogin") != "stop"):
            if lastlogin + EXPIRE_TIME < now:
                # 経営放棄による強制閉店
                deleted_names.append(u["name"])
                push_log(1, 0, f"【システム】店舗「{u.get('shopname')}」は長期不在（経営放棄）のため強制閉店となりました。")
                
                # 詳細ファイルの削除
                old_file = os.path.join(file_ops.USERS_DETAIL_DIR, f"{u['name']}.json")
                if os.path.exists(old_file):
                    try:
                        os.remove(old_file)
                    except Exception:
                        pass
                continue

        # 竜の収支
        dragon_val = u.get("dragon", 0)
        if dragon_val != 0:
            sign = "+" if dragon_val > 0 else ""
            push_log(0, u["id"], f"竜の維持費/報酬の収支 {sign}{dragon_val}円")
            u["money"] = u.get("money", 0) + dragon_val
            u["drmoney"] = u.get("drmoney", 0) + dragon_val
            if dragon_val > 0:
                u["saletoday"] = u.get("saletoday", 0) + dragon_val
            else:
                u["paytoday"] = u.get("paytoday", 0) - dragon_val
            # 決済したのでクリア
            u["dragon"] = 0

        # 維持費の徴収 (costtoday ＋ 陳列数基本維持費)
        cost = int(u.get("costtoday", 0.0))
        showcase_count = u.get("showcasecount", 1)
        if 0 < showcase_count <= len(SHOWCASE_COST):
            cost += SHOWCASE_COST[showcase_count - 1]
            
        u["money"] = u.get("money", 0) - cost
        u["paytoday"] = u.get("paytoday", 0) + cost
        
        u["costyesterday"] = cost
        u["costtoday"] = 0.0

        # 日次売上・納税データのローテーション
        saletoday = u.get("saletoday", 0)
        paytoday = u.get("paytoday", 0)
        taxtoday = u.get("taxtoday", 0)
        itemtoday = u.get("itemtoday", {})

        # profitstock の更新
        profitstock = u.get("profitstock", 0)
        u["profitstock"] = int((profitstock * 6 + saletoday - paytoday) / 7)

        u["saleyesterday"] = saletoday
        u["saletoday"] = 0
        u["payyesterday"] = paytoday
        u["paytoday"] = 0
        u["taxyesterday"] = taxtoday
        u["taxtoday"] = 0
        u["itemyesterday"] = itemtoday
        u["itemtoday"] = {}

        # 街への納税額の蓄積
        taxin += u["taxyesterday"]

        # 倉庫アイテムの上限チェック
        user_items = u.get("item", [])
        for it_id, it in items_by_id.items():
            if len(user_items) >= it_id:
                limit = safe_int(it.get("limit", 999))
                if user_items[it_id - 1] > limit:
                    user_items[it_id - 1] = limit
        u["item"] = user_items

        # ギルド会費の徴収
        guild_code = u.get("guild", "")
        if guild_code and guild_code in guild_data.get("guilds", {}):
            g_info = guild_data["guilds"][guild_code]
            feerate = safe_int(g_info.get("feerate", 0))
            fee_money = int(saletoday * feerate / 1000)
            
            if fee_money > 0:
                u["money"] = u.get("money", 0) - fee_money
                g_info["money"] = g_info.get("money", 0) + fee_money
                
            # ギルド防御力・攻撃力の自然減衰と加算
            g_info["atk"] = int(g_info.get("atk", 0) * 24 / 25)
            g_info["def"] = int(g_info.get("def", 0) * 9 / 10) + int(fee_money / 800)
            g_info["def"] = min(1000, g_info["def"])

        # 熟練度 (exp) の自然減衰
        exp = u.get("exp", {})
        keys_to_delete = []
        for k, val in exp.items():
            if val > 0:
                val -= int(val * EXP_DOWN_RATE / 1000) + EXP_DOWN_POINT
                if val <= 0:
                    keys_to_delete.append(k)
                else:
                    exp[k] = val
        for k in keys_to_delete:
            del exp[k]
        u["exp"] = exp

        # 爵位 (dignity) の自然減衰 (25% の確率)
        dignity = u.get("dignity", 0)
        if dignity > 0 and random.randint(1, 100) <= 25:
            dignity -= int(dignity / 12) + 1
            u["dignity"] = max(0, dignity)

        # 順位記録 (1-based)
        u["rankingyesterday"] = idx + 1
        
        # ユーザーデータ保存
        if u["name"] not in deleted_names:
            save_user_full(u["name"], u)

    # 放置店舗を index から削除
    if deleted_names:
        new_index = [item for item in users_index if item["name"] not in deleted_names]
        save_users_index(new_index)
        # 再ロード
        users_index = new_index

    # ギルドデータの保存
    save_guild_data(guild_data)

    # 3. 街の人口、資金、発展度、治安の更新
    state = system_data.get("state", {})
    state["money"] = state.get("money", 0) + taxin
    state["in"] = taxin
    
    # 街の人口計算
    dt_count = len(users_index)
    people = 24000 * dt_count + 100000 + state.get("develop", 5000) * 30 + state.get("safety", 5000) * 20
    system_data["people"] = people

    # 発展度、治安の更新
    devem = state.get("devem", 0)
    safem = state.get("safem", 0)
    
    develop = state.get("develop", 5000)
    safety = state.get("safety", 5000)
    
    develop += int((devem / people * 200) - (develop / 10) - random.randint(0, 199))
    safety += int((safem / people * 200) - (safety / 10) - random.randint(0, 199))
    
    # 警備軍不足ペナルティ
    army = state.get("army", 0)
    robina = state.get("robina", 0)
    if army + robina < 10000:
        safety -= int((10000 - army - robina) / 20)
        push_log(2, 0, "【警告】街の防衛軍が不足しているため、治安が悪化しています！")

    state["develop"] = max(1000, develop)
    state["safety"] = max(1000, safety)

    # 支出計算 (防衛軍維持費など)
    army_cost = 200 - int(state["safety"] / 100)
    out_val = (army * army_cost) + devem + safem
    state["out"] = out_val
    state["money"] = state.get("money", 0) - out_val
    
    # 街資金枯渇時の警備解雇
    if state["money"] < 0:
        push_log(2, 0, "【警告】街の資金が枯渇したため、防衛軍の維持費が払えず規模が縮小しました。")
        state["army"] = int(state.get("army", 0) / 3)
        state["money"] = 0

    system_data["state"] = state

    # 反乱軍襲撃 (RebelRobin) チェック
    _check_rebel_robin(system_data, dt_count)


def _check_rebel_robin(system_data: dict, dt_count: int) -> None:
    """
    反乱軍（義賊ロビンフッド）の襲撃判定
    """
    state = system_data.get("state", {})
    leader = state.get("leader", "")
    
    if not leader:
        return
        
    develop = state.get("develop", 5000)
    safety = state.get("safety", 5000)
    money = state.get("money", 0)
    
    i_val = int(15000 - develop - safety - random.randint(0, 2499))
    ii_val = int(50000000 - money - random.randint(0, 4999999))
    
    if i_val > 1000 and ii_val > 5000000:
        # 反乱条件を満たさない
        return
        
    if i_val > 0 and ii_val > 0:
        # 街は平和
        push_log(2, 0, "【治安】義賊ロビンフッド：現在のところ、街は比較的平和に保たれています。")
        return
        
    # 一定確率 (30%) で反乱軍イベント発生
    if random.randint(1, 100) < 30:
        # 反乱フラグを3日間有効にする
        event = system_data.get("event", {})
        event["rebel"] = int(time.time() + 86400 * 3)
        system_data["event"] = event
        
        state["robinb"] = 10000
        system_data["state"] = state
        push_log(2, 0, "【警告】義賊ロビンフッド：街の政情への不満から、反乱軍が蜂起しました！")
