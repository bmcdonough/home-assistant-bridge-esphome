#!/usr/bin/env python3
"""Describe each OTA slot of an ESP32 flash dump. Offline, never writes the dump.

Usage: analyze_flash.py DUMP [--repo PATH]
The bridge git SHA is not embedded in the firmware, so it is inferred by finding
each develop commit's compressed discovery tables inside the slot.
"""
import argparse, hashlib, re, struct, subprocess

DATA = "components/geappliances_bridge/ha_discovery_data.cpp"
STATES = {0: "NEW", 1: "PENDING_VERIFY", 2: "VALID", 3: "INVALID", 4: "ABORTED", 0xFFFFFFFF: "UNDEFINED"}

ap = argparse.ArgumentParser()
ap.add_argument("dump")
ap.add_argument("--repo", default=".")
args = ap.parse_args()
flash = open(args.dump, "rb").read()

def git(*a):
    return subprocess.run(["git", "-C", args.repo, *a], check=True, capture_output=True, text=True).stdout

def text(b):
    return b.split(b"\0")[0].decode(errors="replace")

parts = []
for off in range(0x8000, 0x8C00, 32):
    magic, _type, sub, start, size, label, _ = struct.unpack("<HBBII16sI", flash[off:off + 32])
    if magic != 0x50AA:
        break
    parts.append((text(label), _type, sub, start, size))
slots = sorted((p for p in parts if p[1] == 0 and 0x10 <= p[2] < 0x20), key=lambda p: p[2])

for p in parts:
    if p[1] == 1 and p[2] == 0:
        print("otadata:")
        for i in (0, 1):
            e = flash[p[3] + i * 0x1000:][:32]
            seq, state = struct.unpack_from("<I", e)[0], struct.unpack_from("<I", e, 24)[0]
            if seq == 0xFFFFFFFF:
                print(f"  entry {i}: erased")
            else:
                print(f"  entry {i}: seq={seq} slot={slots[(seq - 1) % len(slots)][0]} state={STATES.get(state, hex(state))}")

# Every develop version of the discovery tables, oldest first.
tables = []
for line in git("log", "--reverse", "--format=%h %cs", "origin/develop", "--", DATA).splitlines():
    sha, date = line.split()
    src = git("show", f"{sha}:{DATA}")
    arrays = {n: bytes(int(x, 16) for x in re.findall(r"0x([0-9a-f]{2})", body))
              for n, body in re.findall(r"const uint8_t (\w+)\[\] = \{(.*?)\};", src, re.S)}
    tables.append((sha, date, arrays))

def image_check(img):
    if img[:1] != b"\xe9":
        return "no image header"
    off = 24
    for _ in range(img[1]):
        off += 8 + struct.unpack_from("<I", img, off + 4)[0]
        if off > len(img):
            return "truncated"
    end = (off // 16 + 1) * 16
    if not img[23]:
        return f"{end} bytes, no appended hash"
    digest = hashlib.sha256(img[:end]).digest()
    ok = "OK" if digest == img[end:end + 32] else "MISMATCH (partial or corrupt write)"
    return f"{end + 32} bytes, sha256 {digest.hex()} {ok}"

for label, _, _, start, size in slots:
    img = flash[start:start + size]
    print(f"\n{label} @ {start:#x} ({size} bytes)")
    print("  image:", image_check(img))
    if img[32:36] == struct.pack("<I", 0xABCD5432):
        d = img[32:32 + 256]
        print(f"  app desc: project={text(d[48:80])} version={text(d[16:48])} "
              f"compiled={text(d[96:112])} {text(d[80:96])} idf={text(d[112:144])}")
        print("  ELF sha256:", d[144:176].hex())
    for pat, name in ((rb"20\d\d-\d\d-\d\d \d\d:\d\d:\d\d [+-]\d{4}", "build time"),
                      (rb"(?<![\d.])20\d\d\.\d{1,2}\.\d+(?:-dev\w*)?(?![\d.])", "version strings")):
        print(f"  {name}:", sorted({m.decode() for m in re.findall(pat, img)}) or "none")
    scored = [(sum(a in img for a in arr.values()), len(arr), sha, date) for sha, date, arr in tables]
    best = max((s[0] for s in scored), default=0)
    if not best:
        print("  bridge discovery tables: no develop commit matches")
        continue
    print("  bridge discovery tables match (commit that introduced them):")
    for n, total, sha, date in scored:
        if n == best:
            print(f"    {sha} {date}: {n}/{total} tables")
