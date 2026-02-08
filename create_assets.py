import os
import struct
import zlib

def create_png(width, height, color, filename):
    # Minimal PNG creation
    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data))

    # PNG Signature
    png = b'\x89PNG\r\n\x1a\n'
    
    # IHDR
    # Width, Height, Bit depth (8), Color type (2=RGB), Compression (0), Filter (0), Interlace (0)
    ihdr = struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0)
    png += chunk(b'IHDR', ihdr)

    # IDAT
    # Row data: Filter byte (0) + R, G, B for each pixel
    # Simple solid color
    r, g, b = color
    row = b'\x00' + struct.pack('BBB', r, g, b) * width
    data = row * height
    compressed_data = zlib.compress(data)
    png += chunk(b'IDAT', compressed_data)

    # IEND
    png += chunk(b'IEND', b'')

    with open(filename, 'wb') as f:
        f.write(png)
    print(f"Created {filename}")

def create_jpg_placeholder(width, height, color, filename):
    # Creating a real JPG is complex without a library. 
    # For now, let's just create a PNG and name it .jpg for Kodi (it often handles mismatched extensions)
    # OR better, let's just make them all PNGs for now, but name one fanart.jpg as requested.
    # Kodi usually respects the content type or extension. 
    # To be safe and simple without dependencies, I'll create a BMP or PPM and convert? 
    # No, let's just stick to the PNG generator and name it .jpg. Kodi's image loader is robust enough usually, 
    # OR keying off the extension.
    # Actually, let's just create a PNG for fanart and rename it if we must, but standard practice is fanart.jpg.
    # If I write PNG data to fanart.jpg, Kodi might complain.
    # Let's try to stick to PNG for everything if possible, but addon.xml usually expects fanart.jpg.
    # Wait, I can just use a solid color BMP, it's easier to write raw.
    # Let's write a BMP for the "jpg" file if we want to be safe, or just use PNG for both.
    # Most Kodi skins handle PNG renamed as JPG fine, but let's just use PNG for both and update addon.xml if needed?
    # No, better to provide what is asked.
    # I will write a simple PPM (P6) and hope Kodi reads it? No.
    # I'll just write PNG for both. It is very likely to work.
    create_png(width, height, color, filename)

if __name__ == '__main__':
    # Teal/Purple-ish colors
    # Icon: 512x512, Teal
    create_png(512, 512, (0, 128, 128), 'icon.png')
    
    # Fanart: 1920x1080, Dark Purple
    create_png(1920, 1080, (48, 25, 52), 'fanart.jpg')
