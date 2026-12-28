"""Add early display sampling to the approved halt initramfs."""
import argparse
import lzma
from pathlib import Path
from setup_image import acmimg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("ramdisk", "helper", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    blob = args.ramdisk.read_bytes()
    if acmimg.sha256(blob) != "d70bc34a1eef8d45c06db581c5d7328f584c5457ab030d04575679bb77e2d08d":
        parser.error("unexpected kit halt image")
    image = acmimg.parse_uimage(blob, "kit halt")
    items = acmimg.parse_cpio(lzma.decompress(image["payload"]))
    init, = [item for item in items if item["name"].removeprefix("./") == "init"]
    anchor = b'    BOOTSTATUS_PID=$!\n'
    assert init["data"].count(anchor) == 1
    init["data"] = init["data"].replace(anchor, anchor + b'''    # Snapshot the same display state bootstatus is about to use.
    {
        /kit-display-receipt
        for attr in sys lcd lcdbl; do
            cat "/sys/class/disp/disp/attr/$attr" 2>/dev/null || :
        done
    } | while IFS= read -r line; do
        printf '<4>kit-display early: %s\n' "$line" >/dev/kmsg
    done
''')
    helper = args.helper.read_bytes()
    assert helper[:6] == b"\x7fELF\x01\x01" and helper[18:20] == b"\x28\0"
    items.append(dict(init, name="kit-display-receipt", data=helper, ino=max(x["ino"] for x in items)+1))
    archive = acmimg.pack_cpio(items)
    assert acmimg.parse_cpio(archive) == items
    output = acmimg.build_uimage(image, lzma.compress(archive, check=lzma.CHECK_CRC32, preset=6))
    with args.out.open("xb") as f:
        f.write(output)
    print(acmimg.sha256(output))


if __name__ == "__main__":
    main()
