"""Reconstruct the approved boot squashfs using the owner?s BusyBox."""
from hashlib import sha256
import lzma
from pathlib import Path
import struct
from zlib import crc32

from owner_splash import verify_backup

BLOCKS = ((96, 79772), (79868, 94296), (174164, 93064), (267228, 35244))
TEMPLATE_SHA = "2ad811c983143aeaad13d46e2224a0410be3634aa308b26a52f024112226efb3"
BOOT_SHA = "8376c7674da6294573d484831efbcf3837729dafee368d67c620f4a831b01e32"
TOOLBOX = "189fe7e40251a79bc029db93edd78ffed0c70cd319ab5dee2603ae7fdb267a2a"
BLOCK_SIZE = 131072


def vli(value):
    encoded = bytearray()
    while value >= 128:
        encoded.append(value & 127 | 128)
        value >>= 7
    encoded.append(value)
    return bytes(encoded)


def checksum(data):
    return struct.pack("<I", crc32(data))


def xz_block(data):
    filters = [{"id": lzma.FILTER_LZMA2, "dict_size": BLOCK_SIZE}]
    payload = lzma.compress(data, format=lzma.FORMAT_RAW, filters=filters)
    flags = b"\0\1"
    head = bytearray(b"\0\xc0") + vli(len(payload)) + vli(len(data)) + b"\x21\x01\x0a"
    head.extend(bytes(-len(head) % 4))
    head[0] = len(head) // 4
    block = bytes(head) + checksum(head) + payload + bytes(-len(payload) % 4) + checksum(data)
    index = b"\0\1" + vli(len(head) + 4 + len(payload) + 4) + vli(len(data))
    index += bytes(-len(index) % 4)
    index += checksum(index)
    footer = struct.pack("<I", len(index) // 4 - 1) + flags
    return b"\xfd7zXZ\0" + flags + checksum(flags) + block + index + checksum(footer) + footer + b"YZ"


def materialize(template, toolbox):
    if sha256(template).hexdigest() != TEMPLATE_SHA:
        raise ValueError("The owner boot template failed verification.")
    if sha256(toolbox).hexdigest() != TOOLBOX:
        raise ValueError("The owner backup BusyBox does not match the proposed release.")
    output = bytearray(template)
    for index, (offset, size) in enumerate(BLOCKS):
        if any(output[offset:offset + size]):
            raise ValueError("Boot template contains an unexpected stock payload.")
        compressed = xz_block(toolbox[index * BLOCK_SIZE:(index + 1) * BLOCK_SIZE])
        if len(compressed) != size:
            raise ValueError("Stock BusyBox compression differs from the reference.")
        output[offset:offset + size] = compressed
    if sha256(output).hexdigest() != BOOT_SHA:
        raise ValueError("Locally built boot root does not match the proposed pin.")
    return bytes(output)


def prepare_boot(backup, template, output):
    from dissect.extfs import ExtFS

    verify_backup(backup)
    with (backup / "nandd.img").open("rb") as nandd:
        toolbox = ExtFS(nandd).get("bin/busybox.nosuid").open().read()
    data = materialize(template.read_bytes(), toolbox)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("xb") as stream:
        stream.write(data)
