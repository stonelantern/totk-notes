#!/bin/sh
# Builds build/mc/mc_decode.exe from MeshCodec (cloned into build/third_party) and main.cpp, with the LLVM Clang
# that totk-pc-recomp ships (or any clang on PATH). Usage: tools/mc_decode/build.sh [path to totk-pc-recomp]
set -e
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
SRC="$ROOT/build/third_party/MeshCodec"
OUT="$ROOT/build/mc"
# The commit build.py's MESHCODEC names (the source that ships beside mc_decode must be the one it was built from).
COMMIT=b3600954872dbc2893a1bcc9e851c1e364f303ab
[ -d "$SRC" ] || git clone https://github.com/dt-12345/MeshCodec.git "$SRC"
git -C "$SRC" checkout -q "$COMMIT"
git -C "$SRC" submodule update --init --recursive
[ -n "$1" ] && PATH="$1/llvm/bin:$PATH"
mkdir -p "$OUT"
cd "$SRC"
for f in lib/zstd/lib/common/*.c lib/zstd/lib/decompress/*.c lib/zstd/lib/compress/*.c; do
    clang -O2 -DZSTD_DISABLE_ASM -Ilib/zstd/lib -Ilib/zstd/lib/common -c "$f" -o "$OUT/z_$(basename "$f" .c).o"
done
# libc++ needs these spelled out (GCC's library pulls them in by itself).
for f in src/*.cpp "$ROOT/tools/mc_decode/main.cpp"; do
    clang++ -std=c++20 -O2 -include cstddef -include algorithm -include cstring -include cmath \
        -Isrc/include -Isrc -Ilib/zstd/lib -c "$f" -o "$OUT/m_$(basename "$f" .cpp).o"
done
clang++ -O2 -static -o "$OUT/mc_decode.exe" "$OUT"/z_*.o "$OUT"/m_*.o
echo "$OUT/mc_decode.exe"
