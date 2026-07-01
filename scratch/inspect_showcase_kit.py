import pickle

def main():
    with open("data/item_master.pickle", "rb") as f:
        master = pickle.load(f)
    
    items = master.get("items", [])
    kit = None
    for item in items:
        name = item.get("name", "")
        if "陳列棚増築キット" in name or "棚" in name or "増築" in name:
            kit = item
            break
            
    if kit:
        print(f"Item found: {kit.get('name')}")
        print(f"Code: {kit.get('code')}")
        print(f"Flag: {kit.get('flag')}")
        print("Use effects:")
        for idx, effect in enumerate(kit.get("use_effects", [])):
            print(f"  Recipe {idx}: {effect.get('name')}")
            print(f"    Function: {effect.get('function')}")
            print(f"    Param1: {effect.get('param1')}")
            print(f"    Param2: {effect.get('param2')}")
            print(f"    Use: {effect.get('use')}")
            print(f"    Get: {effect.get('get')}")
    else:
        print("Showcase expansion kit not found in master")

if __name__ == "__main__":
    main()
