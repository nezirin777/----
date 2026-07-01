import os
import sys
from jinja2 import Environment, FileSystemLoader

def main():
    # テンプレート環境の設定
    loader = FileSystemLoader(searchpath="../templates")
    env = Environment(loader=loader)
    
    # 1. index.html のモックデータ
    index_data = {
        "title": "店トップ",
        "title_comment": "商人物語へようこそ！",
        "csrf_token": "mock_csrf_token_12345",
        "remaining_slots": 5,
        "top_ranking": [
            {"shopname": "よろず屋", "name": "アリス", "money": 1250000, "calculated_point": 950},
            {"shopname": "武器の店", "name": "ボブ", "money": 980000, "calculated_point": 720},
            {"shopname": "防具屋", "name": "チャーリー", "money": 640000, "calculated_point": 510},
            {"shopname": "魔法堂", "name": "デイブ", "money": 430000, "calculated_point": 350},
            {"shopname": "宿屋", "name": "エヴァ", "money": 320000, "calculated_point": 240},
        ]
    }
    
    # 2. main.html のモックデータ
    main_data = {
        "username": "テスト商人",
        "shopname": "よろず屋",
        "csrf_token": "mock_csrf_token_12345",
        "wis": "こんにちは！取引をお願いできますか？",
        "rank": 3,
        "dignity_name": "一人前商人",
        "dignity_image": "../image/dig3.png",
        "helper": {"message": "本日もお疲れ様です！", "img": "../image/map/c-s0.png"},
        "chara_list": [
            {"message": "何か良いものはあるかな？", "img": "../image/map/c-s1.png"},
            {"message": "お邪魔します！", "img": "../image/map/c-s2.png"}
        ],
        "money": 1250000,
        "time_str": "12分30秒",
        "is_cooltime": False,
        "popularity_percent": 75,
        "garbage_label": "清潔",
        "garbage_percent": 10,
        "comment": "いらっしゃいませ！本日も元気に営業中！"
    }

    # 3. town.html のモックデータ
    town_data = {
        "username": "テスト商人",
        "shopname": "よろず屋",
        "road_a": "../image/map/maproad1a.png",
        "road_b": "../image/map/maproad1b.png",
        "road_c": "../image/map/maproad1c.png",
        "chara": [{"msg": f"セリフ{i}", "img": f"../image/map/c-s{i + 1}.png"} for i in range(8)],
        "places": [
            {"name": "競技場", "img": "../image/map/mapsignslime.png", "house": "../image/map/house1a.png", "link": "#"},
            {"name": "", "img": "../image/map/tree1.png", "house": "", "link": ""},
            {"name": "依頼所", "img": "../image/map/mapsignrequest.png", "house": "../image/map/mapshop.png", "link": "#"},
            {"name": "市場", "img": "../image/map/mapsignmarket.png", "house": "../image/map/mapshop.png", "link": "#"},
            {"name": "", "img": "../image/map/tree1.png", "house": "", "link": ""},
            {"name": "ギルド", "img": "../image/map/mapsignguild.png", "house": "../image/map/house1a.png", "link": "#"},
            {"name": "", "img": "../image/map/tree1.png", "house": "", "link": ""},
            {"name": "兵士駐屯所", "img": "../image/map/mapsignarmy.png", "house": "../image/map/house1a.png", "link": "#"},
            {"name": "図書館", "img": "", "house": "../image/map/house1c.png", "link": "#"},
            {"name": "掲示板", "img": "../image/map/mapboard.png", "house": "", "link": "#"},
        ]
    }

    # レンダリングしてファイル書き出し
    for template_name, data, out_name in [
        ("index.html", index_data, "rendered_index.html"),
        ("main.html", main_data, "rendered_main.html"),
        ("town.html", town_data, "rendered_town.html")
    ]:
        try:
            template = env.get_template(template_name)
            html = template.render(**data)
            
            # CSSのパスをローカル表示用に補正する (./css_js/ -> ../css_js/)
            html = html.replace('href="./css_js/', 'href="../css_js/')
            html = html.replace('src="./image/', 'src="../image/')
            html = html.replace("url('./image/", "url('../image/")
            
            with open(out_name, "w", encoding="utf-8") as f:
                f.write(html)
            print(f"Successfully rendered: {out_name}")
        except Exception as e:
            print(f"Error rendering {template_name}: {e}")

if __name__ == "__main__":
    main()
