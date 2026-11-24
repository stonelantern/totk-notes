# mc_decode

A small separate program that TotK Notes runs to unpack the game's `.bfres.mc` model files (Nintendo's MeshCodec
compression) into plain BFRES, so the map can draw the dragons' own models. It is
[dt-12345/MeshCodec](https://github.com/dt-12345/MeshCodec) (commit b3600954872dbc2893a1bcc9e851c1e364f303ab) with the
one-file front end in `main.cpp`, and like MeshCodec it is under the GNU General Public License version 2
(`LICENSE`). TotK Notes itself only runs it (`mc_decode IN.bfres.mc OUT.bfres`) and reads what it writes.

Source: MeshCodec at the commit above, its zstd submodule, and `main.cpp` here. To build it with the Clang that
ships with totk-pc-recomp, run `build.sh` from Git Bash; it writes `build/mc/mc_decode.exe`.
