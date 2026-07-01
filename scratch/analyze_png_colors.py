import os
import struct
import zlib

def analyze_png(filepath):
    if not os.path.exists(filepath):
        print(f"File not found: {filepath}")
        return
        
    with open(filepath, 'rb') as f:
        data = f.read()
        
    # PNGのシグネチャ確認
    if data[:8] != b'\x89PNG\r\n\x1a\n':
        print(f"Invalid PNG signature for {filepath}")
        return
        
    # チャンクの解析
    idx = 8
    width = 0
    height = 0
    bit_depth = 0
    color_type = 0
    has_alpha = False
    
    while idx < len(data):
        length_bytes = data[idx:idx+4]
        if len(length_bytes) < 4:
            break
        length = struct.unpack('>I', length_bytes)[0]
        chunk_type = data[idx+4:idx+8]
        chunk_data = data[idx+8:idx+8+length]
        
        if chunk_type == b'IHDR':
            width, height, bit_depth, color_type, compression = struct.unpack('>IIBBB', chunk_data[:11])
            # カラータイプ: 
            # 0: グレースケール, 2: RGB, 3: パレット, 4: グレースケール+アルファ, 6: RGBA
            has_alpha = color_type in (4, 6)
            print(f"File: {filepath}")
            print(f"  Dimensions: {width}x{height}")
            print(f"  Bit Depth: {bit_depth}, Color Type: {color_type} (Alpha: {has_alpha})")
        elif chunk_type == b'PLTE':
            print(f"  Palette: {length // 3} colors found")
            colors = [chunk_data[i:i+3] for i in range(0, min(length, 30), 3)]
            print(f"  First colors (RGB): { [c.hex() for c in colors] }")
        elif chunk_type == b'tRNS':
            print("  tRNS (Transparency) chunk found: Has transparent colors!")
            
        idx += 12 + length

def main():
    images = [
        "image/map/shop1a.png",
        "image/map/shop1b.png",
        "image/map/shop1c.png",
        "image/map/shop2a.png",
        "image/map/shop2b.png",
        "image/map/shop2c.png"
    ]
    for img in images:
        analyze_png(img)
        print("-" * 40)

if __name__ == "__main__":
    main()
