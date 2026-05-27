import json
import struct
import uuid

# Your input JSON payload
json_data = "[0, 0, 0, 95, 112, 115, 115, 104, 0, 0, 0, 0, -19, -17, -117, -87, 121, -42, 74, -50, -93, -56, 39, -36, -43, 29, 33, -19, 0, 0, 0, 63, 18, 16, -86, 116, 103, 80, 47, 50, 48, 80, -113, -66, -20, 87, -32, 38, -33, -44, 34, 32, 101, 121, 74, 104, 99, 51, 78, 108, 100, 69, 108, 107, 73, 106, 111, 105, 100, 71, 86, 122, 100, 70, 56, 120, 77, 106, 77, 48, 73, 110, 48, 61, 56, -80, -75, -20, 84, 72, -13, -58, -119, -101, 6]"

# 1. Parse JSON and convert signed bytes (-128 to 127) to unsigned bytes (0 to 255)
signed_ints = json.loads(json_data)
unsigned_bytes = bytes([b & 0xFF for b in signed_ints])

print("--- PSSH BOX DECODE BREAKDOWN ---")

# 2. Extract Box Size (4 bytes) and Box Type (4 bytes)
box_size = struct.unpack(">I", unsigned_bytes[0:4])[0]
box_type = unsigned_bytes[4:8].decode('ascii', errors='ignore')

print(f"Box Size  : {box_size} bytes")
print(f"Box Type  : '{box_type}'")

# 3. Extract Version (1 byte) and Flags (3 bytes)
version = unsigned_bytes[8]
flags = int.from_bytes(unsigned_bytes[9:12], byteorder='big')
print(f"Version   : {version}")
print(f"Flags     : {flags}")

# 4. Extract System ID (16 bytes)
system_id_bytes = unsigned_bytes[12:28]
system_id = uuid.UUID(bytes=system_id_bytes)
print(f"System ID : {system_id}")

# 5. Handle Version-specific Key ID parsing
offset = 28
if version == 1:
    # Extract KID Count (4 bytes)
    kid_count = struct.unpack(">I", unsigned_bytes[offset:offset+4])[0]
    offset += 4
    print(f"KID Count : {kid_count}")
    
    # Extract each Key ID (16 bytes each)
    for i in range(kid_count):
        kid_bytes = unsigned_bytes[offset:offset+16]
        kid = uuid.UUID(bytes=kid_bytes)
        print(f"  -> Key ID [{i}]: {kid}")
        offset += 16
elif version == 0:
    print("KID Count : 0 (Version 0 PSSH boxes do not list Key IDs explicitly)")

# 6. Extract Data Size (4 bytes) and any leftover payload data
data_size = struct.unpack(">I", unsigned_bytes[offset:offset+4])[0]
offset += 4
print(f"Data Size : {data_size} bytes")

if data_size > 0:
    extra_data = unsigned_bytes[offset:offset+data_size]
    print(f"Data (Hex): {extra_data.hex()}")