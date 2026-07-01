import os
import sys
import time
import random
import re
from sub_def.file_ops import load_data_atomically, save_data_atomically
from sub_def.item_data import get_item_by_id
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SAVE_DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "save_data")
DRAGON_JSON_PATH = os.path.join(SAVE_DATA_DIR, "dragon.json")
DRAGON_LOCK_DIR = os.path.join(SAVE_DATA_DIR, "locks", "dragon_lock")


# ドラゴンレース定数・設定
DRTIME_LIMITS = [3, 23, 22] # [調教(3時), 登竜(23時), 重賞(22時)]
TZ_JST = 9 * 3600

# 牧場・ドラゴンなどの各種定数
RC_EST_COST = 1000000     # 牧場設立費用
ST_EST_COST = 500000      # 厩舎設立費用
JK_EST_COST = 500000      # 騎手雇用費用
DR_BUY_COST = 500000      # ドラゴン購入費用
ST_MAINT_COST = 100000    # 厩舎預託料(調教維持費)

DR_RETIRE_TIME = 86400 * 10 # 引退年齢基準
PR_CYCLE_TIME = 86400 * 3   # 交配クールタイム
ST_LIFE_TIME = 86400 * 50   # 厩舎寿命
JK_LIFE_TIME = 86400 * 50   # 騎手寿命
PR_ENTRY_PRIZE = 300       # 繁殖入り賞金基準(300万)
RACE_ENTRY_FEE = 300       # レース登録料(300G)

MAX_MY_DRAGON = 3          # 所有競争竜の上限

WEATHER_LIST = ["晴", "雨"]
FIELD_LIST = ["芝生", "ダート"]
RACE_TERMS = ["登竜レース", "重賞レース"]
STRATEGY_LIST = ["逃げ", "先行", "差し", "追込", "自在"]
JK_SPECIALS = [
    "なし",
    "牝竜の騎乗が得意",
    "牡竜の騎乗が得意",
    "芝のレースに強い",
    "ダートのレースに強い",
    "大舞台に強い",
    "雨のレースに強い",
    "勝利すると竜の成長を促す"
]
COLOR_LIST = ["紅毛", "青毛", "碧毛", "芦毛", "漆毛"]
VALUE_LEVELS = ["Ｅ", "Ｄ", "Ｃ", "Ｂ", "Ａ", "Ｓ", "Ｓ"]
VALUE_EVALS = ["×", "△", "○", "◎", "◎"]

# レーススケジュール一覧
# [名称, ランク, ハンデ, 馬場種, 終盤坂, 距離, 1着賞金, 2着賞金, 3着賞金, 定員]
RACE_SCHEDULE = [
    # 0: 登竜レース
    [
        ["若葉新竜", 5, 0, 0, 1, 1600, 50, 30, 20, 10],
        ["かさぶらんか杯", 4, 20, 0, 0, 1600, 100, 50, 30, 10],
        ["かさぶらんかダート杯", 4, 20, 1, 1, 1600, 100, 50, 30, 10],
        ["未勝利2600ダート", 5, 0, 1, 0, 2600, 50, 30, 20, 10],
        ["あじさいカップ", 3, 50, 0, 0, 2800, 150, 70, 50, 10],
        ["あじさいダートカップ", 3, 50, 1, 0, 2800, 150, 70, 50, 10],
        ["彩花新竜", 5, 0, 0, 0, 2200, 50, 30, 20, 10],
        ["かえで杯", 4, 20, 0, 0, 2000, 100, 50, 30, 10],
        ["かえでダート杯", 4, 20, 1, 1, 2000, 100, 50, 30, 10],
        ["未勝利1600ダート", 5, 0, 1, 1, 1600, 50, 30, 20, 10],
        ["あやめカップ", 3, 50, 0, 1, 1400, 150, 70, 50, 10],
        ["あやめダートカップ", 3, 50, 1, 0, 1400, 150, 70, 50, 10],
    ],
    # 1: 重賞レース
    [
        ["酒場杯ハンデ", 2, 100, 0, 0, 2600, 200, 100, 80, 10],
        ["水花賞", 2, 100, 1, 0, 2200, 200, 100, 80, 10],
        ["新月杯", 2, 100, 0, 0, 1600, 200, 100, 80, 10],
        ["蒼天杯", 2, 100, 0, 0, 2000, 200, 100, 80, 10],
        ["領主チャレンジカップ", 1, 200, 0, 1, 2800, 300, 150, 100, 10],
        ["桃花賞", 1, 200, 1, 0, 2200, 300, 150, 100, 10],
        ["名月トライアルカップ", 1, 200, 0, 0, 1400, 300, 150, 100, 10],
        ["黄天トライアルカップ", 1, 200, 0, 1, 2000, 300, 150, 100, 10],
        ["新千年国王賞", 0, 0, 0, 0, 3000, 400, 200, 100, 10],
        ["春花賞", 0, 0, 1, 1, 2400, 400, 200, 100, 10],
        ["秋月賞", 0, 0, 0, 1, 1600, 400, 200, 100, 10],
        ["霹靂賞", 0, 0, 0, 0, 2000, 400, 200, 100, 10],
    ]
]


def load_dragon_data(json_path: str, lock_dir: str) -> dict:
    """
    共有のドラゴンレースデータを読み込む。
    """
    data = load_data_atomically(json_path, lock_dir)
    if not data:
        data = {
            "ranch": [],
            "stable": [],
            "jock": [],
            "dragon": [],
            "parent": [],
            "race_0": {
                "rds": [0, 0, 0], # [phase, race_index, weather]
                "entries": [],
                "log": ""
            },
            "race_1": {
                "rds": [0, 0, 0],
                "entries": [],
                "log": ""
            },
            "dralog_0": [], # 登竜公式ニュース
            "dralog_1": [], # 重賞公式ニュース
            "dr_time": [0, 0, 0] # [調教更新時間, 登竜レース更新時間, 重賞レース更新時間]
        }
    return data

def get_next_update_time(now: float, hour_set: int) -> int:
    return int(now + 86400 - ((now + TZ_JST - hour_set * 3600) % 86400))

def get_user_by_name(users_index: list[dict], name: str) -> dict | None:
    from sub_def.file_ops import load_user_full
    return load_user_full(name, users_index)

def get_user_by_id(users_index: list[dict], user_id: int) -> dict | None:
    from sub_def.file_ops import load_user_full
    for u in users_index:
        if u.get("id") == user_id:
            return load_user_full(u.get("name"), users_index)
    return None

def push_dra_log(dragon_data: dict, rcode: int, message: str) -> None:
    """
    公式ニュースログを追加（上限50件）
    """
    log_key = f"dralog_{rcode}"
    if log_key not in dragon_data:
        dragon_data[log_key] = []
    
    formatted_msg = f"[{time.strftime('%m/%d %H:%M')}] {message}"
    dragon_data[log_key].insert(0, formatted_msg)
    dragon_data[log_key] = dragon_data[log_key][:50]

def get_race_apt_desc(apt: int, fl: int) -> str:
    m1 = max(1200, int((apt - fl * 8 - 150) / 10) * 10)
    m2 = min(3200, int((apt + fl * 8 + 150) / 10) * 10)
    return f"{m1}～{m2}m"

def get_race_apt_diff(apt: int, fl: int, target_dist: int) -> int:
    m1 = max(1200, int((apt - fl * 8 - 150) / 10) * 10)
    m2 = min(3200, int((apt + fl * 8 + 150) / 10) * 10)
    if target_dist < m1:
        return m1 - target_dist
    if target_dist > m2:
        return m2 - target_dist
    return 0

def get_race_strategy(sr: int, ag: int) -> int:
    if sr > ag * 3 and sr > 80:
        return 0 # 逃げ
    if sr > ag * 1.2:
        return 1 # 先行
    if ag > sr * 3 and ag > 80:
        return 3 # 追込
    if ag > sr * 1.2:
        return 2 # 差し
    return 4 # 自在

def get_race_time_str(time_val: int) -> str:
    hour = int(time_val / 60)
    min_val = time_val % 60
    return f"{hour:02d}.{min_val:02d}"


# ==================== 自動更新処理 (アクセス駆動) ====================

def update_training(users_index: list[dict], dragon_data: dict, now: int) -> None:
    """
    調教（成長、維持費徴収、厩舎・ドラゴン老朽化）の更新処理
    """
    dragons = dragon_data.get("dragon", [])
    stables = dragon_data.get("stable", [])

    # 厩舎O(1)検索用
    st_by_id = {st["no"]: st for st in stables if st.get("name")}
    from sub_def.file_ops import save_user_full

    grow_params = ["sp", "spp", "sr", "srp", "ag", "agp", "pw", "pwp", "hl", "hlp", "fl", "flp"]

    # 1. ドラゴンの調教・成長
    active_dragons = []
    for dra in dragons:
        if not dra.get("name"):
            continue
        
        # 落選状態(1)を待機(0)に戻す
        if dra.get("race") == 1:
            dra["race"] = 0

        # 出走中(3)のドラゴンは調教なし
        if dra.get("race") == 3:
            active_dragons.append(dra)
            continue

        # 年齢チェック（引退）
        birth = dra.get("birth", 0)
        if now - birth > DR_RETIRE_TIME * 4:
            push_dra_log(dragon_data, 0, f"競争竜「{dra['name']}」は年齢のため引退しました。")
            continue

        # 体力の限界
        if now - birth > (DR_RETIRE_TIME * 2.5 + dra.get("hl", 0) * 86400 / 10):
            active_dragons.append(dra)
            continue

        # 体重・体調変動
        dra["wt"] = min(62, max(38, dra.get("wt", 50) + random.randint(-1, 1)))
        dra["con"] = min(100, dra.get("con", 100) + random.randint(1, 3) + int(dra.get("hl", 0) / 20))

        # 厩舎預託チェック
        st_id = dra.get("stable", 0)
        if st_id not in st_by_id:
            active_dragons.append(dra)
            continue
        
        st = st_by_id[st_id]
        owner_id = dra.get("owner")
        st_owner_id = st.get("owner")

        # 預託料支払い (オーナー間の資金移動)
        owner_user = get_user_by_id(users_index, owner_id)
        st_owner_user = get_user_by_id(users_index, st_owner_id)

        if owner_user and st_owner_user:
            owner_user["money"] -= ST_MAINT_COST
            owner_user["paytoday"] += ST_MAINT_COST
            st_owner_user["money"] += ST_MAINT_COST
            st_owner_user["saletoday"] += ST_MAINT_COST
            save_user_full(owner_user["name"], owner_user)
            save_user_full(st_owner_user["name"], st_owner_user)

        # 厩舎による体調・体重管理
        dra["con"] = min(100, dra["con"] + int(st.get("con", 0) / 25) + 1)
        if st.get("wt", 0) + 100 > random.randint(0, 199):
            if dra["wt"] < 50:
                dra["wt"] += 2
            elif dra["wt"] > 50:
                dra["wt"] -= 2

        # 成長度の加算
        dra["gr"] = dra.get("gr", 0) + int(st.get("tr", 0) / 10 + random.randint(2, 8))
        if dra["gr"] >= 100:
            dra["gr"] -= 100
            # 成長限界以内の加算
            for n in range(6):
                p_name = grow_params[n * 2]
                pot_name = grow_params[n * 2 + 1]
                p = 0
                if st.get("emp") == n:
                    p += 2 + random.randint(0, 3)
                
                # 厩舎技術による確率
                st_p_level = st.get(p_name, 0)
                if st.get("tr", 0) + 80 + st_p_level * 10 > random.randint(0, 199):
                    p += 1 + random.randint(0, 3)
                
                if n < 1: # スピードは半分
                    p = int(p / 2)
                
                if p > 0:
                    dra[p_name] = min(100, dra.get(p_name, 0) + p)
                    dra[pot_name] = min(100, dra.get(pot_name, 0) + p)

        active_dragons.append(dra)
    
    dragon_data["dragon"] = active_dragons

    # 2. 厩舎の維持費・老朽化
    active_stables = []
    for st in stables:
        if not st.get("name"):
            continue
        if now - st.get("birth", 0) > ST_LIFE_TIME:
            push_dra_log(dragon_data, 0, f"厩舎「{st['name']}」は老朽化のため閉鎖しました。")
            continue
        
        # 維持費徴収
        st_owner = get_user_by_id(users_index, st.get("owner"))
        if st_owner:
            cost = (st.get("sp", 0) + st.get("sr", 0) + st.get("ag", 0) + st.get("pw", 0) + st.get("hl", 0) + st.get("fl", 0)) * ST_MAINT_COST
            st_owner["money"] -= cost
            st_owner["paytoday"] += cost
            save_user_full(st_owner["name"], st_owner)
        
        active_stables.append(st)
    
    dragon_data["stable"] = active_stables


def update_race_phase(users_index: list[dict], dragon_data: dict, rcode: int, now: int) -> None:
    """
    レース進行処理 (フェーズ 0〜4)
    """
    race_key = f"race_{rcode}"
    race = dragon_data.get(race_key)
    if not race:
        return
    
    rds = race.get("rds", [0, 0, 0])
    phase = rds[0]
    race_idx = rds[1]
    
    schedule = RACE_SCHEDULE[rcode][race_idx]
    # [名称, ランク, ハンデ, 馬場種, 終盤坂, 距離, 1着賞金, 2着賞金, 3着賞金, 定員]
    race_name, rank, handi, field_type, slope, distance, p1, p2, p3, capacity = schedule

    # フェーズ 0: 出走確定・締め切り・抽選
    if phase == 0:
        entries = race.get("entries", [])
        if len(entries) < 3:
            # 3頭未満はお流れ
            dragons = dragon_data.get("dragon", [])
            jockeys = dragon_data.get("jock", [])
            dra_by_id = {d["no"]: d for d in dragons}
            jk_by_id = {j["no"]: j for j in jockeys}
            
            for ent in entries:
                d_id = ent.get("dr")
                j_id = ent.get("jock")
                if d_id in dra_by_id:
                    dra_by_id[d_id]["race"] = 1 # 落選
                if j_id in jk_by_id:
                    jk_by_id[j_id]["race"] = 1

            push_dra_log(dragon_data, rcode + 1, f"「{race_name}」は出走竜不足のため開催が見送られました。")
            race["entries"] = []
            race["log"] = ""
            # 次回開催は2日後
            dragon_data["dr_time"][rcode + 1] = now + 86400 * 2
            rds[1] = (race_idx + 1) % len(RACE_SCHEDULE[rcode])
            rds[2] = random.randint(0, 1) # 次回天気
        else:
            # 締め切り・抽選
            push_dra_log(dragon_data, rcode + 1, f"「{race_name}」の出走登録が締め切られました。")
            if len(entries) > capacity:
                for ent in entries:
                    ent["rnd"] = ent.get("prize", 0) * 10000 + random.randint(0, 9999)
                
                # 重賞は賞金順(降順)、登竜は賞金少ない順(昇順)
                entries.sort(key=lambda x: x["rnd"], reverse=(rcode == 1))
                
                # 落選処理
                dragons = dragon_data.get("dragon", [])
                jockeys = dragon_data.get("jock", [])
                dra_by_id = {d["no"]: d for d in dragons}
                jk_by_id = {j["no"]: j for j in jockeys}

                for ent in entries[capacity:]:
                    d_id = ent.get("dr")
                    j_id = ent.get("jock")
                    if d_id in dra_by_id:
                        dra_by_id[d_id]["race"] = 1 # 落選
                    if j_id in jk_by_id:
                        jk_by_id[j_id]["race"] = 1
                
                entries = entries[:capacity]
                push_dra_log(dragon_data, rcode + 1, "出走竜多数のため、抽選が行われました。")
            
            # 枠番決定・出走中(3)に移行
            dragons = dragon_data.get("dragon", [])
            jockeys = dragon_data.get("jock", [])
            dra_by_id = {d["no"]: d for d in dragons}
            jk_by_id = {j["no"]: j for j in jockeys}

            for idx, ent in enumerate(entries):
                ent["no"] = idx + 1
                ent["time"] = 0
                d_id = ent.get("dr")
                j_id = ent.get("jock")
                if d_id in dra_by_id:
                    dra_by_id[d_id]["race"] = 3
                if j_id in jk_by_id:
                    jk_by_id[j_id]["race"] = 3
            
            race["entries"] = entries
            race["log"] = ""
            rds[0] = 1 # フェーズ 1 へ
            dragon_data["dr_time"][rcode + 1] = now + 3600 * 2 # 2時間後に人気・スタート

    # フェーズ 1: スタート・人気決定
    elif phase == 1:
        entries = race.get("entries", [])
        for ent in entries:
            ent["sumsp"] = ent.get("prize", 0) * 100 + random.randint(0, 99)
        entries.sort(key=lambda x: x["sumsp"], reverse=True)
        
        # 人気順位
        for idx, ent in enumerate(entries):
            ent["pop"] = idx + 1
            # 1フェーズ目走行
            ent["time"] += int(distance * 1000 / 4 / ent.get("sp1", 1200))
        
        # 実況生成
        entries.sort(key=lambda x: x["time"])
        log = f"それでは <strong>{race_name}</strong> の出走です！<br>\n"
        if rank == 5:
            log += "初々しい竜たちが勢ぞろい。<br>\n"
        elif rank == 0:
            log += "栄冠を手にするのは 果たしてどの竜なのか。<br>\n"
        if slope:
            log += "このコースの終盤は坂になっています。一波乱あるかもしれません。<br>\n"
        
        log += "いま、スタートです！<br>\n"
        
        first = entries[0]
        if first.get("str", 0) < 2:
            log += f"トップに立ったのは {first['name']}。<br>\n"
            log += "大方の予想通りといったところでしょうか。<br>\n"
        else:
            log += f"なんと {first['name']} がいきなりトップに立ちました！<br>\n"
            log += "これは作戦なのでしょうか。<br>\n"
            
        # 任意の1頭を紹介
        if len(entries) > 1:
            rand_idx = random.randint(1, len(entries) - 1)
            target = entries[rand_idx]
            log += f"現在 {rand_idx + 1}番目を走っているのは、{target['no']}枠 {target['name']}<br>\n"
            if target.get("pop", 1) < 4:
                log += f"{target.get('pop')}番人気の期待を受け、この位置から勝利を狙います。<br>\n"
            else:
                log += f"人気は {target.get('pop')}番となりましたが、果たして伏兵となるでしょうか。<br>\n"

        race["log"] = log
        rds[0] = 2
        dragon_data["dr_time"][rcode + 1] = now + 3600 * 8 # 8時間後に中間

    # フェーズ 2: 中間コーナー
    elif phase == 2:
        entries = race.get("entries", [])
        prev_top_no = entries[0].get("no") if entries else 0
        
        for ent in entries:
            ent["time"] += int(distance * 1000 / 4 / ent.get("sp2", 1200))
        entries.sort(key=lambda x: x["time"])

        log = race.get("log", "")
        log += "<br>最初のコーナーを回りました。<br>\n"
        
        top = entries[0]
        if top.get("no") == prev_top_no:
            log += f"現在トップは変わらず <strong>{top['name']}</strong>！<br>\n"
            log += "この勢いは最後まで続くのでしょうか。<br>\n"
        else:
            log += f"ここでトップが入れ替わります！トップは <strong>{top['name']}</strong>！<br>\n"
            
        log += f"中間 {int(distance/2)}m の通過タイムは {get_race_time_str(top['time'])}。<br>\n"
        
        # 差し馬の1頭を紹介
        sashi_target = entries[0]
        for ent in entries[1:]:
            if ent.get("strate") in (2, 3):
                sashi_target = ent
                break
        if sashi_target != entries[0]:
            log += f"差しを狙う {sashi_target['name']} もいい位置につけています。<br>\n"

        race["log"] = log
        rds[0] = 3
        dragon_data["dr_time"][rcode + 1] = now + 3600 * 8 # 8時間後に第3コーナー

    # フェーズ 3: 第3コーナー
    elif phase == 3:
        entries = race.get("entries", [])
        prev_top_no = entries[0].get("no") if entries else 0
        
        for ent in entries:
            ent["time"] += int(distance * 1000 / 4 / ent.get("sp3", 1200))
        entries.sort(key=lambda x: x["time"])

        log = race.get("log", "")
        log += "<br>後続竜が差を詰めていきます。<br>\n"
        
        top = entries[0]
        if top.get("no") == prev_top_no:
            log += f"トップは変わらず <strong>{top['name']}</strong>！逃げ切る構えです。<br>\n"
        else:
            log += f"ここで <strong>{top['name']}</strong> が前に出た！頭一つ抜け出します！<br>\n"
            
        if len(entries) > 1:
            log += f"追うのは 2番手 {entries[1]['name']}。<br>\n"
            
        race["log"] = log
        rds[0] = 4
        dragon_data["dr_time"][rcode + 1] = now + 3600 * 6 # 6時間後に最終直線

    # フェーズ 4: 最終確定・結果確定
    elif phase == 4:
        entries = race.get("entries", [])
        prev_top_no = entries[0].get("no") if entries else 0
        
        for ent in entries:
            ent["time"] += int(distance * 1000 / 4 / ent.get("sp4", 1200))
        entries.sort(key=lambda x: x["time"])

        log = race.get("log", "")
        log += "<br>最後の直線に入ります！<br>\n"
        
        top = entries[0]
        name1 = f"<strong>{top['name']}</strong>"
        name2 = f"<strong>{entries[1]['name']}</strong>" if len(entries) > 1 else ""
        
        if top.get("no") == prev_top_no:
            log += f"{name1} がそのまま粘る！<br>\n"
            if len(entries) > 1 and entries[1]["time"] - top["time"] < 15:
                log += f"背後から {name2} が猛追するが、{name1} がしのぎきってゴールイン！<br>\n"
            else:
                log += f"後続を引き離し、{name1} が圧倒的な強さで制しました！<br>\n"
        else:
            log += f"外から一気に抜け出したのは {name1}！<br>\n"
            log += f"{name1} が見事な差し切り勝ちを収めました！<br>\n"

        # 公式ニュース書き込み
        push_dra_log(dragon_data, rcode + 1, f"{race_name} で「{top['name']}」が優勝しました。")

        # 各プレイヤーの賞金支払い
        from sub_def.file_ops import save_user_full
        dragons = dragon_data.get("dragon", [])
        jockeys = dragon_data.get("jock", [])
        ranches = dragon_data.get("ranch", [])
        stables = dragon_data.get("stable", [])

        dra_by_id = {d["no"]: d for d in dragons}
        jk_by_id = {j["no"]: j for j in jockeys}
        rc_by_id = {r["no"]: r for r in ranches}
        st_by_id = {s["no"]: s for s in stables}

        # 順位に応じた賞金分配 (1着, 2着, 3着)
        prizes = [p1, p2, p3]
        for rank_idx, ent in enumerate(entries[:3]):
            prz = prizes[rank_idx]
            
            # ドラゴン側
            d_id = ent.get("dr")
            if d_id in dra_by_id:
                dra = dra_by_id[d_id]
                dra["gr"] = min(100, dra.get("gr", 0) + (80 if rank_idx == 0 else (40 if rank_idx == 1 else 20)))
                dra["prize"] = dra.get("prize", 0) + prz
                
                # 賞金支払い（オーナーへの加算）
                owner = get_user_by_id(users_index, dra.get("owner"))
                if owner:
                    owner["money"] += prz * 10000
                    owner["saletoday"] += prz * 10000
                    save_user_full(owner["name"], owner)
                
                # 重賞戦績
                if rank_idx == 0:
                    if rank > 2:
                        dra["sdwin"] = dra.get("sdwin", 0) + 1
                    elif rank == 2:
                        dra["g3win"] = dra.get("g3win", 0) + 1
                    elif rank == 1:
                        dra["g2win"] = dra.get("g2win", 0) + 1
                    else:
                        dra["g1win"] = dra.get("g1win", 0) + 1

            # 牧場
            rc_id = ent.get("ranch")
            if rc_id in rc_by_id:
                rc = rc_by_id[rc_id]
                rc["prize"] = rc.get("prize", 0) + prz
                if rank_idx == 0:
                    if rank > 2:
                        rc["sdwin"] = rc.get("sdwin", 0) + 1
                    elif rank == 2:
                        rc["g3win"] = rc.get("g3win", 0) + 1
                    elif rank == 1:
                        rc["g2win"] = rc.get("g2win", 0) + 1
                    else:
                        rc["g1win"] = rc.get("g1win", 0) + 1

            # 厩舎
            st_id = ent.get("stable")
            if st_id in st_by_id and rank_idx == 0:
                st = st_by_id[st_id]
                st["tr"] = min(100, st.get("tr", 0) + random.randint(0, 19))
                st["con"] = min(100, st.get("con", 0) + random.randint(0, 19))
                st["wt"] = min(100, st.get("wt", 0) + random.randint(0, 19))
                if rank > 2:
                    st["sdwin"] = st.get("sdwin", 0) + 1
                elif rank == 2:
                    st["g3win"] = st.get("g3win", 0) + 1
                elif rank == 1:
                    st["g2win"] = st.get("g2win", 0) + 1
                else:
                    st["g1win"] = st.get("g1win", 0) + 1

            # 騎手
            j_id = ent.get("jock")
            if j_id in jk_by_id and rank_idx == 0:
                jk = jk_by_id[j_id]
                if not jk.get("sp"):
                    jk["sp"] = random.randint(0, len(JK_SPECIALS) - 1)
                
                # 作戦による騎手能力の上昇
                if ent.get("str", 0) > 1:
                    jk["back"] = min(100, jk.get("back", 0) + 15)
                else:
                    jk["ahead"] = min(100, jk.get("ahead", 0) + 15)
                
                if rank > 2:
                    jk["sdwin"] = jk.get("sdwin", 0) + 1
                elif rank == 2:
                    jk["g3win"] = jk.get("g3win", 0) + 1
                elif rank == 1:
                    jk["g2win"] = jk.get("g2win", 0) + 1
                else:
                    jk["g1win"] = jk.get("g1win", 0) + 1

        # レース結果一覧表示
        log += "<br><strong>レース結果:</strong><br>\n"
        for idx, ent in enumerate(entries):
            lose_tag = f" ({ent.get('lose')})" if idx > 0 and ent.get("lose") else ""
            log += f"{idx + 1}着: {get_race_time_str(ent.get('time'))} {STRATEGY_LIST[ent.get('str', 0)]} {ent.get('name')}{lose_tag}<br>\n"
            
            # 出走ドラゴンのステータスリセット・疲労
            d_id = ent.get("dr")
            if d_id in dra_by_id:
                dra = dra_by_id[d_id]
                dra["race"] = 0
                dra["con"] = max(0, dra.get("con", 100) - 40)
                dra["wt"] = max(38, dra.get("wt", 50) - 4)

            # 騎手のリセット
            j_id = ent.get("jock")
            if j_id in jk_by_id:
                jk_by_id[j_id]["race"] = 0

        race["log"] = log
        
        # 次回レースの設定
        rds[0] = 0
        rds[1] = (race_idx + 1) % len(RACE_SCHEDULE[rcode])
        rds[2] = random.randint(0, 1) # 天気
        
        race["entries"] = [] # エントリークリア
        
        # 翌日の開催時刻へ
        dragon_data["dr_time"][rcode + 1] = get_next_update_time(now, DRTIME_LIMITS[rcode + 1])


def check_and_update_dragon(users_index: list[dict], dragon_data: dict) -> None:
    """
    アクセス駆動型自動更新トリガー
    """
    now = int(time.time())
    dr_time = dragon_data.get("dr_time", [0, 0, 0])
    
    # 初回初期化
    if dr_time[0] == 0:
        dr_time[0] = get_next_update_time(now, DRTIME_LIMITS[0])
        dr_time[1] = get_next_update_time(now, DRTIME_LIMITS[1])
        dr_time[2] = get_next_update_time(now, DRTIME_LIMITS[2])
        save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        return

    changed = False

    # 1. 調教自動更新 (dr_time[0])
    if now > dr_time[0]:
        update_training(users_index, dragon_data, now)
        dr_time[0] = get_next_update_time(now, DRTIME_LIMITS[0])
        changed = True

    # 2. 登竜レース自動更新 (dr_time[1])
    if now > dr_time[1]:
        update_race_phase(users_index, dragon_data, 0, now)
        changed = True

    # 3. 重賞レース自動更新 (dr_time[2])
    if now > dr_time[2]:
        update_race_phase(users_index, dragon_data, 1, now)
        changed = True

    if changed:
        save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)


# ==================== 表示処理 (GET) ====================

def slime_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ドラゴンレース場（ドラゴンレース）の各メニュー表示
    """
    username = session.get("username", "")

    # データ一括ロード
    from sub_def.file_ops import load_users_index, load_user_full
    try:
        users_index = load_users_index()
        my_user = load_user_full(username, users_index) if username else None
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    my_id = my_user.get("id") if my_user else None
    dragon_data = load_dragon_data(DRAGON_JSON_PATH, DRAGON_LOCK_DIR)

    # アクセス駆動自動更新チェック
    check_and_update_dragon(users_index, dragon_data)

    mode = FORM.get("mode") or "info"
    if mode == "slime":
        mode = FORM.get("action") or "info"

    # 1. ドラゴンスポ (ニュース / info)
    if mode == "info":
        context = {
            "title": "ドラゴンスポ (ニュース)",
            "username": username,
            "shopname": my_user.get("shopname", "") if my_user else "",
            "money": my_user.get("money", 0) if my_user else 0,
            "dralog_0": dragon_data.get("dralog_0", []),
            "dralog_1": dragon_data.get("dralog_1", []),
        }
        print_html("slime_info.html", context, cookies_to_set)
        return

    # 2. レース出走表・実況・登録 (rd)
    elif mode == "rd":
        rcode = 1 if FORM.get("code") == "1" else 0
        race_key = f"race_{rcode}"
        race = dragon_data.get(race_key, {"rds": [0, 0, 0], "entries": [], "log": ""})
        rds = race.get("rds", [0, 0, 0])
        phase = rds[0]
        race_idx = rds[1]

        # 現在のレース情報
        schedule = RACE_SCHEDULE[rcode][race_idx]
        race_name, rank, handi, field_type, slope, distance, p1, p2, p3, capacity = schedule
        
        # 登録可能な自分のドラゴン一覧
        my_dragons = []
        my_jockeys = []
        
        if my_id:
            for dra in dragon_data.get("dragon", []):
                if dra.get("owner") == my_id and dra.get("race", 0) == 0:
                    # 登竜レースの場合、未勝利チェック
                    if rcode == 0 and rank == 5 and dra.get("prize", 0) > 0:
                        continue
                    my_dragons.append(dra)
            
            for jk in dragon_data.get("jock", []):
                if jk.get("owner") == my_id and jk.get("race", 0) == 0:
                    my_jockeys.append(jk)

        time_left = dragon_data["dr_time"][rcode + 1] - int(time.time())
        hours = max(0, time_left // 3600)
        minutes = max(0, (time_left % 3600) // 60)

        context = {
            "title": RACE_TERMS[rcode],
            "username": username,
            "shopname": my_user.get("shopname", "") if my_user else "",
            "money": my_user.get("money", 0) if my_user else 0,
            "rcode": rcode,
            "race_name": race_name,
            "distance": distance,
            "p1": p1, "p2": p2, "p3": p3,
            "handi": handi,
            "weather": WEATHER_LIST[rds[2]],
            "field": FIELD_LIST[field_type],
            "phase": phase,
            "log": race.get("log", ""),
            "entries": race.get("entries", []),
            "my_dragons": my_dragons,
            "my_jockeys": my_jockeys,
            "strategies": STRATEGY_LIST,
            "time_left_h": hours,
            "time_left_m": minutes,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("slime_race.html", context, cookies_to_set)
        return

    # 3. 牧場管理 (ranch)
    elif mode == "ranch":
        if not my_user:
            error("牧場を利用するにはログインが必要です。")

        ranches = dragon_data.get("ranch", [])
        my_rc_idx = -1
        for idx, rc in enumerate(ranches):
            if rc.get("owner") == my_id:
                my_rc_idx = idx
                break
        
        my_rc = ranches[my_rc_idx] if my_rc_idx != -1 else None

        # 牧場がある場合
        my_dragons = []
        my_parents = []
        all_studs = [] # 全プレイヤーの種牡馬 (交配用)

        if my_rc:
            # 自分の競争ドラゴン
            for dra in dragon_data.get("dragon", []):
                if dra.get("owner") == my_id:
                    my_dragons.append(dra)
            
            # 自分の繁殖ドラゴン(牝)
            for pr in dragon_data.get("parent", []):
                if pr.get("owner") == my_id and pr.get("fm") == 1:
                    my_parents.append(pr)
            
            # 全プレイヤーの種牡馬(牡)
            for pr in dragon_data.get("parent", []):
                if pr.get("fm") == 0:
                    owner_user = get_user_by_id(users_index, pr.get("owner"))
                    pr["owner_name"] = owner_user.get("shopname", "なし") if owner_user else "なし"
                    all_studs.append(pr)

        context = {
            "title": "牧場",
            "username": username,
            "shopname": my_user.get("shopname", ""),
            "money": my_user.get("money", 0),
            "my_rc": my_rc,
            "my_dragons": my_dragons,
            "my_parents": my_parents,
            "all_studs": all_studs,
            "max_my_dragon": MAX_MY_DRAGON,
            "rc_est_cost": RC_EST_COST,
            "dr_buy_cost": DR_BUY_COST,
            "colors": COLOR_LIST,
            "value_levels": VALUE_LEVELS,
            "value_evals": VALUE_EVALS,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("slime_ranch.html", context, cookies_to_set)
        return

    # 4. 厩舎管理 (stable)
    elif mode == "stable":
        if not my_user:
            error("厩舎を利用するにはログインが必要です。")

        stables = dragon_data.get("stable", [])
        my_st_idx = -1
        for idx, st in enumerate(stables):
            if st.get("owner") == my_id:
                my_st_idx = idx
                break
        
        my_st = stables[my_st_idx] if my_st_idx != -1 else None

        # 厩舎がある場合、所属しているドラゴンと他の空きドラゴン
        my_stable_dragons = []
        free_dragons = []

        if my_st:
            for dra in dragon_data.get("dragon", []):
                if dra.get("owner") == my_id:
                    if dra.get("stable") == my_st["no"]:
                        my_stable_dragons.append(dra)
                    elif dra.get("stable") == 0:
                        free_dragons.append(dra)

        context = {
            "title": "厩舎",
            "username": username,
            "shopname": my_user.get("shopname", ""),
            "money": my_user.get("money", 0),
            "my_st": my_st,
            "my_stable_dragons": my_stable_dragons,
            "free_dragons": free_dragons,
            "st_est_cost": ST_EST_COST,
            "st_maint_cost": ST_MAINT_COST,
            "trainings": ["スピード", "勝負根性", "瞬発力", "パワー", "健康", "柔軟性"],
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("slime_stable.html", context, cookies_to_set)
        return

    # 5. 騎手管理 (jock)
    elif mode == "jock":
        if not my_user:
            error("騎手を利用するにはログインが必要です。")

        jockeys = dragon_data.get("jock", [])
        my_jk_idx = -1
        for idx, jk in enumerate(jockeys):
            if jk.get("owner") == my_id:
                my_jk_idx = idx
                break
        
        my_jk = jockeys[my_jk_idx] if my_jk_idx != -1 else None

        context = {
            "title": "騎手",
            "username": username,
            "shopname": my_user.get("shopname", ""),
            "money": my_user.get("money", 0),
            "my_jk": my_jk,
            "jk_est_cost": JK_EST_COST,
            "jk_specials": JKSP_DESC if 'JKSP_DESC' in globals() else JK_SPECIALS,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("slime_jock.html", context, cookies_to_set)
        return

    # 6. ドラゴン詳細 (detail / pr)
    elif mode in ("detail", "pr"):
        dr_id_str = FORM.get("dr") or ""
        if not dr_id_str.isdigit():
            error("無効なドラゴンIDです。")
        dr_id = int(dr_id_str)

        is_pr = (mode == "pr")
        dragon_list = dragon_data.get("parent" if is_pr else "dragon", [])
        
        target_dra = None
        for d in dragon_list:
            if d.get("no") == dr_id:
                target_dra = d
                break
        
        if not target_dra:
            error("指定されたドラゴンが見つかりません。")

        # 厩舎預託用リスト (競争ドラゴンの詳細時のみ)
        my_stables = []
        if not is_pr and my_id:
            for st in dragon_data.get("stable", []):
                if st.get("owner") == my_id:
                    my_stables.append(st)

        owner_user = get_user_by_id(users_index, target_dra.get("owner"))
        owner_name = owner_user.get("shopname", "なし") if owner_user else "なし"

        time_left = target_dra.get("preg", 0) + PR_CYCLE_TIME - int(time.time())
        hours = max(0, time_left // 3600)
        minutes = max(0, (time_left % 3600) // 60)
        breed_ready = (time_left <= 0)

        context = {
            "title": f"ドラゴン詳細: {target_dra.get('name')}",
            "username": username,
            "my_id": my_id,
            "is_pr": is_pr,
            "dra": target_dra,
            "owner_name": owner_name,
            "colors": COLOR_LIST,
            "value_levels": VALUE_LEVELS,
            "value_evals": VALUE_EVALS,
            "my_stables": my_stables,
            "breed_ready": breed_ready,
            "breed_time_h": hours,
            "breed_time_m": minutes,
            "csrf_token": session.get("csrf_token", "")
        }
        print_html("slime_detail.html", context, cookies_to_set)
        return

    else:
        error("無効なモードです。")


# ==================== 変更・実行処理 (POST) ====================

def slime_action(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    ドラゴンレース各種手続きアクション (POST)
    """
    username = session.get("username")
    if not username:
        redirect("index.py", cookies_to_set)

    action_type = FORM.get("action") or ""

    # ユーザーデータとドラゴンデータのロード
    from sub_def.file_ops import load_users_index, load_user_full, save_user_full
    try:
        users_index = load_users_index()
        my_user = load_user_full(username, users_index)
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    if not my_user:
        error("ユーザーデータが見つかりません。")
    my_id = my_user.get("id")

    dragon_data = load_dragon_data(DRAGON_JSON_PATH, DRAGON_LOCK_DIR)

    # 1. 牧場設立 (ranch_new)
    if action_type == "ranch_new":
        name = FORM.get("name", "").strip()
        if not name or len(name) < 2 or len(name) > 20:
            error("牧場名は2文字以上10文字以内で指定してください。")
        if re.search(r"[,:;\t\r\n<>&]", name):
            error("名前に使用できない文字が含まれています。")

        # 既存チェック
        for rc in dragon_data.get("ranch", []):
            if rc.get("owner") == my_id:
                error("すでに牧場を所有しています。")

        if my_user["money"] < RC_EST_COST:
            error(f"資金が不足しています。牧場設立には {RC_EST_COST} 円が必要です。")

        # 資金徴収
        my_user["money"] -= RC_EST_COST
        my_user["paytoday"] += RC_EST_COST

        next_no = 1
        ranches = dragon_data.get("ranch", [])
        if ranches:
            next_no = max(r.get("no", 0) for r in ranches) + 1

        new_rc = {
            "no": next_no,
            "birth": int(time.time()),
            "name": name,
            "town": my_user.get("town", "城下町"),
            "owner": my_id,
            "prize": 0, "sdwin": 0, "g3win": 0, "g2win": 0, "g1win": 0
        }
        ranches.append(new_rc)
        
        push_dra_log(dragon_data, 0, f"新しい牧場「{name}」が設立されました。")

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"牧場の設立に失敗しました: {e}")

        context = {"title": "設立完了", "username": username, "message": f"新しい牧場「{name}」を設立しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 2. 厩舎設立 (stable_new)
    elif action_type == "stable_new":
        name = FORM.get("name", "").strip()
        emp_str = FORM.get("emp", "0")
        if not name or len(name) < 2 or len(name) > 20:
            error("厩舎名は2文字以上10文字以内で指定してください。")
        if re.search(r"[,:;\t\r\n<>&]", name):
            error("名前に使用できない文字が含まれています。")

        emp = int(emp_str) if emp_str.isdigit() else 0

        for st in dragon_data.get("stable", []):
            if st.get("owner") == my_id:
                error("すでに厩舎を所有しています。")

        if my_user["money"] < ST_EST_COST:
            error(f"資金が不足しています。厩舎設立には {ST_EST_COST} 円が必要です。")

        # 資金徴収
        my_user["money"] -= ST_EST_COST
        my_user["paytoday"] += ST_EST_COST

        next_no = 1
        stables = dragon_data.get("stable", [])
        if stables:
            next_no = max(s.get("no", 0) for s in stables) + 1

        new_st = {
            "no": next_no,
            "birth": int(time.time()),
            "name": name,
            "town": my_user.get("town", "城下町"),
            "owner": my_id,
            "emp": emp,
            "sp": 1, "sr": 0, "ag": 0, "pw": 0, "hl": 0, "fl": 0,
            "tr": random.randint(5, 15), "con": random.randint(5, 15), "wt": random.randint(5, 15),
            "sdwin": 0, "g3win": 0, "g2win": 0, "g1win": 0
        }
        stables.append(new_st)
        
        push_dra_log(dragon_data, 0, f"新しい厩舎「{name}」が設立されました。")

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"厩舎の設立に失敗しました: {e}")

        context = {"title": "設立完了", "username": username, "message": f"新しい厩舎「{name}」を設立しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 3. 騎手雇用 (jock_new)
    elif action_type == "jock_new":
        name = FORM.get("name", "").strip()
        if not name or len(name) < 2 or len(name) > 20:
            error("騎手名は2文字以上10文字以内で指定してください。")
        if re.search(r"[,:;\t\r\n<>&]", name):
            error("名前に使用できない文字が含まれています。")

        for jk in dragon_data.get("jock", []):
            if jk.get("owner") == my_id:
                error("すでに専属騎手を雇用しています。")

        if my_user["money"] < JK_EST_COST:
            error(f"資金が不足しています。騎手の雇用には {JK_EST_COST} 円が必要です。")

        # 資金徴収
        my_user["money"] -= JK_EST_COST
        my_user["paytoday"] += JK_EST_COST

        next_no = 1
        jockeys = dragon_data.get("jock", [])
        if jockeys:
            next_no = max(j.get("no", 0) for j in jockeys) + 1

        ahead = random.randint(5, 15)
        back = random.randint(5, 15)
        if ahead > back:
            ahead += 15
        else:
            back += 15

        new_jk = {
            "no": next_no,
            "birth": int(time.time()),
            "name": name,
            "town": my_user.get("town", "城下町"),
            "owner": my_id,
            "race": 0,
            "ahead": ahead,
            "back": back,
            "sp": 0,
            "sdwin": 0, "g3win": 0, "g2win": 0, "g1win": 0
        }
        jockeys.append(new_jk)

        push_dra_log(dragon_data, 0, f"新しい騎手「{name}」がデビューしました。")

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"騎手の雇用に失敗しました: {e}")

        context = {"title": "雇用完了", "username": username, "message": f"新しい騎手「{name}」を雇用しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 4. ドラゴン購入 (buy_dragon)
    elif action_type == "buy_dragon":
        name = FORM.get("name", "").strip()
        fm_str = FORM.get("fm", "0")
        dist_str = FORM.get("dist", "0")

        # 全角カタカナバリデーション
        if not name:
            error("ドラゴンの名前を入力してください。")
        # UTF-8 で カタカナチェック
        if not re.match(r"^[ァ-ヶー\s]+$", name):
            error("名前は全角カタカナで指定してください。")
        if len(name.encode('cp932', errors='replace')) > 20 or len(name.encode('cp932', errors='replace')) < 6:
            error("名前の長さは全角3〜10文字程度に指定してください。")

        # 牧場所有チェック
        ranches = dragon_data.get("ranch", [])
        my_rc = next((r for r in ranches if r.get("owner") == my_id), None)
        if not my_rc:
            error("ドラゴンを購入するには牧場を先に設立してください。")

        # 所持上限チェック
        dragons = dragon_data.get("dragon", [])
        my_dr_count = sum(1 for d in dragons if d.get("owner") == my_id)
        if my_dr_count >= MAX_MY_DRAGON:
            error("これ以上ドラゴンを所有することはできません。")

        if my_user["money"] < DR_BUY_COST:
            error(f"資金が不足しています。購入には {DR_BUY_COST} 円が必要です。")

        fm = int(fm_str) if fm_str.isdigit() else 0
        dist = int(dist_str) if dist_str.isdigit() else 0

        # 資金徴収
        my_user["money"] -= DR_BUY_COST
        my_user["paytoday"] += DR_BUY_COST

        next_no = 1
        if dragons:
            next_no = max(d.get("no", 0) for d in dragons) + 1

        sp = 10 + random.randint(0, 19)
        sr = 5 + random.randint(0, 19)
        ag = 5 + random.randint(0, 19)
        pw = 10 + random.randint(0, 19)
        
        # 特徴付与
        if sr > ag:
            sr += 15
        else:
            ag += 15

        new_dra = {
            "no": next_no,
            "birth": int(time.time()) - 5 * 86400, # 最初から5日経過状態でスタート
            "fm": fm,
            "color": random.randint(0, len(COLOR_LIST) - 1),
            "name": name,
            "town": my_user.get("town", "城下町"),
            "owner": my_id,
            "stable": 0,
            "race": 0,
            "apt": 1400 + (dist * 600) + random.randint(0, 2) * 100,
            "sp": sp, "spp": sp,
            "sr": sr, "srp": sr,
            "ag": ag, "agp": ag,
            "pw": pw, "pwp": pw,
            "hl": 10 + random.randint(0, 39), "hlp": 0,
            "fl": 10 + random.randint(0, 19), "flp": 0,
            "con": 70 + random.randint(0, 19),
            "wt": 49 + random.randint(0, 2),
            "gr": 0, "prize": 0,
            "sdwin": 0, "g3win": 0, "g2win": 0, "g1win": 0
        }
        dragons.append(new_dra)

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"ドラゴンの購入に失敗しました: {e}")

        context = {"title": "購入完了", "username": username, "message": f"新しいドラゴン「{name}」を購入しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 5. 厩舎への預託 (stable_ent)
    elif action_type == "stable_ent":
        dr_id_str = FORM.get("dr", "")
        st_id_str = FORM.get("st", "")
        if not dr_id_str.isdigit() or not st_id_str.isdigit():
            error("無効なリクエストです。")
        
        dr_id = int(dr_id_str)
        st_id = int(st_id_str)

        dragons = dragon_data.get("dragon", [])
        stables = dragon_data.get("stable", [])

        dra = next((d for d in dragons if d.get("no") == dr_id), None)
        st = next((s for s in stables if s.get("no") == st_id), None)

        if not dra or dra.get("owner") != my_id:
            error("自分のドラゴンではありません。")
        if not st or st.get("owner") != my_id:
            error("自分の厩舎ではありません。")

        dra["stable"] = st_id

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"厩舎への預託に失敗しました: {e}")

        context = {"title": "預託完了", "username": username, "message": f"「{dra['name']}」を「{st['name']}」に預けました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 6. 出走登録 (torace)
    elif action_type == "torace":
        dr_id_str = FORM.get("dr", "")
        jk_id_str = FORM.get("jock", "")
        rcode_str = FORM.get("rcode", "0")
        str_str = FORM.get("str", "0")

        if not dr_id_str.isdigit() or not jk_id_str.isdigit():
            error("出走させるドラゴンと騎手を選択してください。")
        
        dr_id = int(dr_id_str)
        jk_id = int(jk_id_str)
        rcode = int(rcode_str) if rcode_str.isdigit() else 0
        strategy = int(str_str) if str_str.isdigit() else 0

        dragons = dragon_data.get("dragon", [])
        jockeys = dragon_data.get("jock", [])
        ranches = dragon_data.get("ranch", [])
        stables = dragon_data.get("stable", [])

        dra = next((d for d in dragons if d.get("no") == dr_id), None)
        jk = next((j for j in jockeys if j.get("no") == jk_id), None)
        my_rc = next((r for r in ranches if r.get("owner") == my_id), None)

        if not dra or dra.get("owner") != my_id:
            error("所有しているドラゴンではありません。")
        if dra.get("race", 0) > 1:
            error("このドラゴンはすでにレースへ登録・出走中です。")
        if not jk or jk.get("owner") != my_id:
            error("専属騎手を選択してください。")
        if jk.get("race", 0) > 1:
            error("その騎手はすでに他のレースに騎乗しています。")
        if not my_rc:
            error("出走登録には牧場を先に設立している必要があります。")

        # レース受付チェック
        race_key = f"race_{rcode}"
        race = dragon_data.get(race_key)
        if not race or race.get("rds", [0, 0, 0])[0] != 0:
            error(f"現在 {RACE_TERMS[rcode]} は出走登録を受け付けていません。")

        schedule = RACE_SCHEDULE[rcode][race.get("rds", [0, 0, 0])[1]]
        race_name, rank, handi, field_type, slope, distance, p1, p2, p3, capacity = schedule

        # 登竜レース未勝利チェック
        if rcode == 0 and rank == 5 and dra.get("prize", 0) > 0:
            error("登竜レース（未勝利）は賞金未獲得のドラゴンのみ出走できます。")

        if my_user["money"] < RACE_ENTRY_FEE:
            error(f"資金が不足しています。出走登録料として {RACE_ENTRY_FEE} 円が必要です。")

        # レース速度計算
        # パワー配分
        pwp = field_type * 4 + race.get("rds", [0, 0, 0])[2] * 3 + 1
        lose = "実力不足"
        sp = dra.get("sp", 10)
        pw = dra.get("pw", 10)
        
        if pwp > 1 and sp < pw:
            lose = "パワー不足"
        
        sp = int((sp * (10 - pwp) + pw * pwp) / 10)
        
        # 体調影響 (con < 60 なら体調不調)
        sp -= int(sp * (100 - dra.get("con", 100)) / 200)
        if dra.get("con", 100) < 60:
            lose = "体調不調"

        # 体重・ハンデ
        wt = abs(dra.get("wt", 50) - 50)
        if handi > 0:
            wt += int(dra.get("prize", 0) / handi)
        sp -= int(sp * wt / 20)
        if wt > 2:
            lose = "重量調整失敗"

        # 基準速度
        sp1 = sp2 = sp3 = sp4 = sp * 6 + 1000
        if slope:
            sp4 = sp * 4 + pw * 2 + 950 # 終盤坂

        # 作戦補正
        sr = dra.get("sr", 10)
        ag = dra.get("ag", 10)
        if strategy == 0: # 逃げ
            sp1 += sr * 6 - ag * 4 + 40
            sp2 += sr * 2 + 50
            if sp1 < sp2: sp1 = sp2
        elif strategy == 1: # 先行
            sp1 += sr * 2 + 50
            sp2 += sr * 4 + 100
        elif strategy == 2: # 差し
            sp3 += ag * 4 + 100
            sp4 += ag * 2 + 50
        else: # 追込
            sp3 += ag * 2 + 50
            sp4 += ag * 6 - sr * 4 + 40
            if sp4 < sp3: sp4 = sp3

        # 距離適性補正
        apt_diff = get_race_apt_diff(dra.get("apt", 2000), dra.get("fl", 50), distance)
        if apt_diff > 0:
            lose = "距離短すぎ"
            apt_diff = min(300, apt_diff)
            sp1 -= apt_diff * 2
            sp2 -= apt_diff
        elif apt_diff < 0:
            lose = "距離長すぎ"
            apt_diff = max(-300, apt_diff)
            sp1 += apt_diff * 2 # 負の値の加算=減算
            sp2 += apt_diff

        # 騎手補正
        jk_name = jk.get("name", "")
        sp1 += int(sp1 * jk.get("ahead", 0) / 20 / 100)
        sp2 += int(sp2 * jk.get("ahead", 0) / 20 / 100)
        sp3 += int(sp3 * jk.get("back", 0) / 20 / 100)
        sp4 += int(sp4 * jk.get("back", 0) / 20 / 100)

        # 登録料の支払い
        my_user["money"] -= RACE_ENTRY_FEE
        my_user["paytoday"] += RACE_ENTRY_FEE

        # エントリー登録
        entries = race.get("entries", [])
        new_ent = {
            "dr": dr_id,
            "birth": dra.get("birth"),
            "fm": dra.get("fm"),
            "color": dra.get("color"),
            "name": dra.get("name"),
            "ranch": my_rc.get("no"),
            "rcname": my_rc.get("name"),
            "stable": dra.get("stable"),
            "stname": next((s.get("name") for s in stables if s.get("no") == dra.get("stable")), ""),
            "jock": jk_id,
            "jkname": jk_name,
            "prize": dra.get("prize"),
            "strate": get_race_strategy(sr, ag),
            "sp1": sp1, "sp2": sp2, "sp3": sp3, "sp4": sp4,
            "str": strategy,
            "lose": lose if strategy != get_race_strategy(sr, ag) else "" # 作戦ミスなど
        }
        entries.append(new_ent)
        race["entries"] = entries

        # ドラゴンと騎手の出走状態更新 (2: 登録済)
        dra["race"] = 2
        jk["race"] = 2

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"出走登録に失敗しました: {e}")

        context = {"title": "登録完了", "username": username, "message": f"「{dra['name']}」を {race_name} に出走登録しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 7. 交配（種付け / preg）
    elif action_type == "preg":
        name = FORM.get("name", "").strip()
        female_id_str = FORM.get("female_id", "")
        male_id_str = FORM.get("male_id", "")

        # 名前チェック
        if not name:
            error("名前を入力してください。")
        if not re.match(r"^[ァ-ヶー\s]+$", name):
            error("名前は全角カタカナで指定してください。")
        if len(name.encode('cp932', errors='replace')) > 20 or len(name.encode('cp932', errors='replace')) < 6:
            error("名前の長さは全角3〜10文字程度に指定してください。")

        if not female_id_str.isdigit() or not male_id_str.isdigit():
            error("交配させる繁殖牝竜と種竜を選択してください。")
        
        female_id = int(female_id_str)
        male_id = int(male_id_str)

        dragons = dragon_data.get("dragon", [])
        parents = dragon_data.get("parent", [])

        # 所持上限チェック
        my_dr_count = sum(1 for d in dragons if d.get("owner") == my_id)
        if my_dr_count >= MAX_MY_DRAGON:
            error("これ以上競争竜を所有することはできません。")

        female_pr = next((p for p in parents if p.get("no") == female_id), None)
        male_pr = next((p for p in parents if p.get("no") == male_id), None)

        if not female_pr or female_pr.get("owner") != my_id or female_pr.get("fm") != 1:
            error("自分の繁殖牝竜ではありません。")
        if not male_pr or male_pr.get("fm") != 0:
            error("有効な種竜を選択してください。")

        # クールタイムチェック
        if int(time.time()) - female_pr.get("preg", 0) < PR_CYCLE_TIME:
            error("前回の交配から十分な時間が経過していません。")

        # パラメータ遺伝
        preg_params = ["apt", "sp", "sr", "ag", "pw", "hl", "fl"]
        child_params = {}
        hr_sum = female_pr.get("hr", 50) + male_pr.get("hr", 50)

        for param in preg_params:
            # 加重平均
            val = int((female_pr.get(param, 50) * female_pr.get("hr", 50) + male_pr.get(param, 50) * male_pr.get("hr", 50)) / hr_sum)
            if param != "apt":
                # ランダムぶれ
                val = int((val * 4 + random.randint(0, val) * 2) / 5)
                val = min(100, val)
            child_params[param] = val

        # 新規ドラゴン追加
        next_no = 1
        if dragons:
            next_no = max(d.get("no", 0) for d in dragons) + 1

        new_child = {
            "no": next_no,
            "birth": int(time.time()),
            "fm": random.randint(0, 1),
            "color": random.randint(0, len(COLOR_LIST) - 1),
            "name": name,
            "town": my_user.get("town", "城下町"),
            "owner": my_id,
            "stable": 0,
            "race": 0,
            "apt": int(child_params["apt"]),
            "sp": child_params["sp"], "spp": child_params["sp"],
            "sr": child_params["sr"], "srp": child_params["sr"],
            "ag": child_params["ag"], "agp": child_params["ag"],
            "pw": child_params["pw"], "pwp": child_params["pw"],
            "hl": child_params["hl"], "hlp": 0,
            "fl": child_params["fl"], "flp": 0,
            "con": 30 + random.randint(0, 9),
            "wt": 43 + random.randint(0, 2),
            "gr": 0, "prize": 0,
            "sdwin": 0, "g3win": 0, "g2win": 0, "g1win": 0
        }
        dragons.append(new_child)

        # 母竜の交配日更新
        female_pr["preg"] = int(time.time())

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"ドラゴンの誕生（交配）に失敗しました: {e}")

        context = {"title": "誕生完了", "username": username, "message": f"おめでとうございます！新しいドラゴン「{name}」が誕生しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 8. ドラゴン引退 (retire)
    elif action_type == "retire":
        dr_id_str = FORM.get("dr", "")
        check = FORM.get("check", "").strip()

        if not dr_id_str.isdigit():
            error("無効なリクエストです。")
        dr_id = int(dr_id_str)

        if check != "retire":
            error("ドラゴンを引退させるには、確認入力欄に「retire」と入力してください。")

        dragons = dragon_data.get("dragon", [])
        dra_idx = next((idx for idx, d in enumerate(dragons) if d.get("no") == dr_id), -1)
        if dra_idx == -1:
            error("ドラゴンが見つかりません。")
        
        dra = dragons[dra_idx]
        if dra.get("owner") != my_id:
            error("自分のドラゴンではありません。")
        if dra.get("race", 0) > 1:
            error("レース中のドラゴンは引退できません。")
        if int(time.time()) - dra.get("birth", 0) < DR_RETIRE_TIME:
            error("現役で活躍可能な年齢です。まだ引退させることはできません。")

        # 繁殖竜入りチェック
        parents = dragon_data.get("parent", [])
        is_pr_entered = (dra.get("prize", 0) >= PR_ENTRY_PRIZE)

        msg = f"ドラゴン「{dra['name']}」を現役引退させました。"
        if is_pr_entered:
            next_pr_no = 1
            if parents:
                next_pr_no = max(p.get("no", 0) for p in parents) + 1
            
            # パラメータ差分から遺伝力を計算
            # PR->sp = DR->sp - DR->spp のように、現在値と上限限界の差分をもとに、種としての引き算遺伝をする
            new_pr = {
                "no": next_pr_no,
                "birth": dra.get("birth"),
                "fm": dra.get("fm"),
                "color": dra.get("color"),
                "name": dra.get("name"),
                "town": my_user.get("town", "城下町"),
                "owner": my_id,
                "apt": dra.get("apt"),
                "hr": random.randint(5, 99),
                "sp": max(0, dra.get("spp", 0) - dra.get("sp", 0)),
                "sr": max(0, dra.get("srp", 0) - dra.get("sr", 0)),
                "ag": max(0, dra.get("agp", 0) - dra.get("ag", 0)),
                "pw": max(0, dra.get("pwp", 0) - dra.get("pw", 0)),
                "hl": max(0, dra.get("hlp", 0) - dra.get("hl", 0)),
                "fl": max(0, dra.get("flp", 0) - dra.get("fl", 0)),
                "prize": dra.get("prize"),
                "sdwin": dra.get("sdwin"), "g3win": dra.get("g3win"), "g2win": dra.get("g2win"), "g1win": dra.get("g1win"),
                "preg": 0
            }
            parents.append(new_pr)
            msg += f"<br>生涯賞金が {PR_ENTRY_PRIZE}万G を超えていたため、種・繁殖竜入りが認められました！"
            
            push_dra_log(dragon_data, 0, f"ドラゴン「{dra['name']}」が引退し、専属の繁殖竜入りしました。")

        # 現役リストから削除
        dragons.pop(dra_idx)

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"ドラゴンの引退処理に失敗しました: {e}")

        context = {"title": "引退手続き完了", "username": username, "message": msg}
        print_html("slime_success.html", context, cookies_to_set)

    # 9. 厩舎増築 (stable_large)
    elif action_type == "stable_large":
        lar_str = FORM.get("lar", "")
        if not lar_str.isdigit():
            error("無効な増築リクエストです。")
        lar = int(lar_str)

        stables = dragon_data.get("stable", [])
        my_st = next((s for s in stables if s.get("owner") == my_id), None)
        if not my_st:
            error("自分の厩舎がありません。")

        if my_user["money"] < ST_EST_COST:
            error(f"資金が不足しています。増築には {ST_EST_COST} 円が必要です。")

        large_params = ["sp", "sr", "ag", "pw", "hl", "fl"]
        if lar < 0 or lar >= len(large_params):
            error("無効な施設選択です。")
        
        target_param = large_params[lar]
        
        # 増築限界日数計算
        days_passed = int((time.time() - my_st.get("birth", 0)) / 86400 / 2) + 1
        total_level = sum(my_st.get(p, 0) for p in large_params)
        
        if total_level >= days_passed:
            error("設立から日数が足りないため、これ以上増築することはできません。")

        if my_st.get(target_param, 0) >= 3:
            error("この施設は最大レベル(3)に達しているため増築できません。")

        # 資金徴収
        my_user["money"] -= ST_EST_COST
        my_user["paytoday"] += ST_EST_COST

        my_st[target_param] = my_st.get(target_param, 0) + 1

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"厩舎の増築に失敗しました: {e}")

        context = {"title": "増築完了", "username": username, "message": "厩舎の調教施設を増築しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    # 10. 厩舎調教指示変更 (stable_change)
    elif action_type == "stable_change":
        emp_str = FORM.get("emp", "0")
        emp = int(emp_str) if emp_str.isdigit() else 0

        stables = dragon_data.get("stable", [])
        my_st = next((s for s in stables if s.get("owner") == my_id), None)
        if not my_st:
            error("自分の厩舎がありません。")

        my_st["emp"] = emp

        try:
            save_user_full(username, my_user)
            save_data_atomically(dragon_data, DRAGON_JSON_PATH, DRAGON_LOCK_DIR)
        except Exception as e:
            error(f"調教指示の変更に失敗しました: {e}")

        context = {"title": "指示完了", "username": username, "message": "厩舎の得意調教指示を変更しました。"}
        print_html("slime_success.html", context, cookies_to_set)

    else:
        error("不正なアクションです。")
