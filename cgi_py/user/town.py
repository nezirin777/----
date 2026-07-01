import os
import sys
import time
from sub_def.file_ops import load_data_atomically
from sub_def.utils import print_html, error, redirect

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

def town_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    城下町マップ画面 (GET)
    """
    from sub_def.file_ops import load_system_data, load_user_full
    try:
        system_data = load_system_data()
    except Exception as e:
        error(f"システムデータロードに失敗しました: {e}")

    state = system_data.get("state", {})
    develop = state.get("develop", 5000)

    # 発展度に応じた画像・CSSクラスの選定
    if develop > 6500:
        road_class_suffix = "3"
        tree_img = "./image/map/tree2.png"
    elif develop > 5500:
        road_class_suffix = "2"
        tree_img = "./image/map/tree2.png"
    else:
        road_class_suffix = "1"
        tree_img = "./image/map/tree1.png"

    house_img = "./image/map/house1a.png" if develop > 4500 else "./image/map/house1b.png"

    # 道路セルの背景画像URL
    road_a_url = f"./image/map/maproad{road_class_suffix}a.png"
    road_b_url = f"./image/map/maproad{road_class_suffix}b.png"
    road_c_url = f"./image/map/maproad{road_class_suffix}c.png"

    # 各スロット (0〜9) の画像/名前/リンク設定
    # Perlの inc-town.cgi 設定を再現
    places = {
        0: {
            "name": "競技場",
            "img": f'./image/map/mapsignslime.png',
            "house": house_img,
            "link": "action.py?mode=slime"
        },
        1: {
            "name": "",
            "img": tree_img,
            "house": "",
            "link": ""
        },
        2: {
            "name": "依頼所",
            "img": './image/map/mapsignrequest.png',
            "house": "./image/map/mapshop.png",
            "link": "action.py?mode=req"
        },
        3: {
            "name": "市場",
            "img": './image/map/mapsignmarket.png',
            "house": "./image/map/mapshop.png",
            "link": "action.py?mode=market"
        },
        4: {
            "name": "",
            "img": tree_img,
            "house": "",
            "link": ""
        },
        5: {
            "name": "ギルド",
            "img": './image/map/mapsignguild.png',
            "house": house_img,
            "link": "action.py?mode=guild"
        },
        6: {
            "name": "",
            "img": tree_img,
            "house": "",
            "link": ""
        },
        7: {
            "name": "兵士駐屯所",
            "img": './image/map/mapsignarmy.png',
            "house": house_img,
            "link": "action.py?mode=army"
        },
        8: {
            "name": "図書館",
            "img": '',
            "house": "./image/map/house1c.png",
            "link": "action.py?mode=library"
        },
        9: {
            "name": "掲示板",
            "img": './image/map/mapboard.png',
            "house": "",
            "link": "action.py?mode=bbs"
        }
    }

    # 道路上に配置するドットキャラと吹き出しセリフ
    # ランダムではなく時間やインデックスで簡易決定
    chara_prefix = "./image/map/"
    chara_data = [
        {"img": f"{chara_prefix}c-s1.png", "msg": "今日の闘技場はどうかな？"},
        {"img": f"{chara_prefix}c-s2.png", "msg": "良い仕事ないかしら？"},
        {"img": f"{chara_prefix}c-s3.png", "msg": "市場に仕入れに行こうっと！"},
        {"img": f"{chara_prefix}c-s4.png", "msg": "ギルドに入りたいな…"},
        {"img": f"{chara_prefix}c-s5.png", "msg": "本を読みに図書館へ"},
        {"img": f"{chara_prefix}c-s6.png", "msg": "掲示板に書き込みするぞ"},
        {"img": f"{chara_prefix}c-s7.png", "msg": "領主様のお城は立派だなぁ"},
        {"img": f"{chara_prefix}c-s8.png", "msg": "商店街でお買い物！"},
    ]

    username = session.get("username", "")
    shopname = ""
    money = 0
    if username:
        try:
            u = load_user_full(username)
            if u:
                shopname = u.get("shopname", "")
                money = u.get("money", 0)
        except Exception:
            pass

    context = {
        "title": "風景 (街並み)",
        "username": username,
        "shopname": shopname,
        "money": money,
        "places": places,
        "chara": chara_data,
        "road_a": road_a_url,
        "road_b": road_b_url,
        "road_c": road_c_url,
        "tree_img": tree_img,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("town.html", context, cookies_to_set)


def hometown_view(FORM: dict, session: dict, cookies_to_set: list[str]) -> None:
    """
    住宅地マップ画面 (GET)
    """
    from sub_def.file_ops import load_system_data, load_users_index, load_user_full
    try:
        system_data = load_system_data()
        users_index = load_users_index()
    except Exception as e:
        error(f"データロードに失敗しました: {e}")

    state = system_data.get("state", {})
    develop = state.get("develop", 5000)

    if develop > 6500:
        road_class_suffix = "3"
        tree_img = "./image/map/tree2.png"
    elif develop > 5500:
        road_class_suffix = "2"
        tree_img = "./image/map/tree2.png"
    else:
        road_class_suffix = "1"
        tree_img = "./image/map/tree1.png"

    road_a_url = f"./image/map/maproad{road_class_suffix}a.png"
    road_b_url = f"./image/map/maproad{road_class_suffix}b.png"
    road_c_url = f"./image/map/maproad{road_class_suffix}c.png"

    # 各店舗の家ドット絵マップを組み立てる
    
    # 0〜11スロットにユーザー店舗や教会、樹木を配置
    places = []
    # 教会 (church) は 0番目に配置
    places.append({
        "name": "教会",
        "owner": "ブライダル",
        "img": "./image/map/house1d.png",
        "link": "action.py?mode=bride"
    })

    # 他プレイヤーの家
    for i, u in enumerate(users_index):
        if i >= 11:
            break
        places.append({
            "name": u.get("shopname", "無名店舗"),
            "owner": u.get("name", ""),
            "img": "./image/map/house1a.png" if develop > 4500 else "./image/map/house1b.png",
            # 他店舗にアクセスするリンク
            "link": f"action.py?mode=market"  # 実装済み市場に仮設定
        })

    # 不足分を樹木で埋める
    while len(places) < 12:
        places.append({
            "name": "",
            "owner": "",
            "img": tree_img,
            "link": ""
        })

    # キャラセリフ
    chara_prefix = "./image/map/"
    chara_data = [
        {"img": f"{chara_prefix}c-ba1.png", "msg": "お隣さんはどんな店かしら？"},
        {"img": f"{chara_prefix}c-bb1.png", "msg": "住宅地は静かだね"},
        {"img": f"{chara_prefix}c-bc1.png", "msg": "教会でお祈りしていこう"},
        {"img": f"{chara_prefix}c-bd1.png", "msg": "私の家はどこかな？"},
    ]

    username = session.get("username", "")
    shopname = ""
    money = 0
    if username:
        try:
            u = load_user_full(username, users_index)
            if u:
                shopname = u.get("shopname", "")
                money = u.get("money", 0)
        except Exception:
            pass

    context = {
        "title": "住宅地",
        "username": username,
        "shopname": shopname,
        "money": money,
        "places": places,
        "chara": chara_data,
        "road_a": road_a_url,
        "road_b": road_b_url,
        "road_c": road_c_url,
        "tree_img": tree_img,
        "csrf_token": session.get("csrf_token", "")
    }

    print_html("hometown.html", context, cookies_to_set)
