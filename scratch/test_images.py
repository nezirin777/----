import os

def test_png(filepath):
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return
        
    size = os.path.getsize(filepath)
    print(f"File: {filepath}, Size: {size} bytes")
    
    with open(filepath, "rb") as f:
        header = f.read(8)
        # PNG signature: 89 50 4E 47 0D 0A 1A 0A
        if header == b'\x89PNG\r\n\x1a\n':
            print("  Signature: Valid PNG")
        else:
            print(f"  Signature: INVALID! Header: {header.hex()}")

def main():
    images = [
        "image/map/shop1a.png",
        "image/map/shop1b.png",
        "image/map/shop1c.png",
        "image/map/shop2a.png",
        "image/map/shop2b.png",
        "image/map/shop2c.png",
        "image/map/c-s11.png"
    ]
    for img in images:
        test_png(img)

if __name__ == "__main__":
    main()
