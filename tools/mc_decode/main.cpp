// mc_decode: unpacks one Tears of the Kingdom .bfres.mc (MeshCodec) file into its .bfres.
//
//   mc_decode IN.bfres.mc OUT.bfres
//
// A front end to dt-12345's MeshCodec (https://github.com/dt-12345/MeshCodec), GPL-2.0, and like it under the
// GNU General Public License version 2. TotK Notes runs it as a separate program (tools/mc_decode/README.md).
#include "mc_MeshCodec.h"

#include <cstdio>
#include <cstdlib>
#include <vector>

static bool read_file(const char* path, std::vector<mc::u8>& out) {
    FILE* f = std::fopen(path, "rb");
    if (!f) return false;
    std::fseek(f, 0, SEEK_END);
    long n = std::ftell(f);
    std::fseek(f, 0, SEEK_SET);
    out.resize(n > 0 ? size_t(n) : 0);
    bool ok = std::fread(out.data(), 1, out.size(), f) == out.size();
    std::fclose(f);
    return ok;
}

int main(int argc, char** argv) {
    if (argc != 3) {
        std::fprintf(stderr, "usage: mc_decode IN.bfres.mc OUT.bfres\n");
        return 2;
    }
    std::vector<mc::u8> data;
    if (!read_file(argv[1], data) || data.size() < sizeof(mc::ResMeshCodecPackageHeader)) {
        std::fprintf(stderr, "cannot read %s\n", argv[1]);
        return 1;
    }
    auto header = reinterpret_cast<const mc::ResMeshCodecPackageHeader*>(data.data());
    if (header->magic != mc::ResMeshCodecPackageHeader::cMagic) {
        std::fprintf(stderr, "not a MeshCodec file\n");
        return 1;
    }
    size_t size = header->GetDecompressedSize();
    std::vector<mc::u8> out(size);
    const size_t work_size = 0x10000000;
    void* work = std::malloc(work_size);
    bool ok = work && mc::DecompressMC(out.data(), size, data.data(), data.size(), work, work_size);
    std::free(work);
    if (!ok) {
        std::fprintf(stderr, "failed to decode %s\n", argv[1]);
        return 1;
    }
    FILE* f = std::fopen(argv[2], "wb");
    if (!f || std::fwrite(out.data(), 1, out.size(), f) != out.size()) {
        std::fprintf(stderr, "cannot write %s\n", argv[2]);
        return 1;
    }
    std::fclose(f);
    return 0;
}
