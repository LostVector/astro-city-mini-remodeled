#include "host/romset.h"
#include "machine/model2a.h"

#include <array>
#include <cstdio>
#include <utility>

int main() {
    // Setup supplies a verified ROM under an ASCII name in a private directory.
#ifdef MODEL2_ORIGINAL
    auto rom = romset::load_daytona("rom.zip");
#else
    auto rom = romset::load("rom.zip");
#endif
    if (!rom.ok) {
        std::fprintf(stderr, "%s\n", rom.error.c_str());
        return 1;
    }
    model2a board(std::move(rom));
    board.release_unused_roms();
    board.set_byte_link(true);
    board.set_sound(false);
    board.reset();
    board.defer_3d(true);
    for (int frame = 0; frame < 120; ++frame) board.run_frame();

    std::array<unsigned char, 4096 * 4> uploaded{};
    for (unsigned address = 0; address < 4096; ++address) {
        const auto word = board.tgp().program_word(address);
        for (unsigned byte = 0; byte < 4; ++byte)
            uploaded[address * 4 + byte] = static_cast<unsigned char>(word >> (byte * 8));
    }
    auto *output = std::fopen("uploaded.bin", "wb");
    if (!output) return 1;
    const bool complete = std::fwrite(uploaded.data(), 1, uploaded.size(), output) == uploaded.size();
    const int closed = std::fclose(output);
    return complete && closed == 0 ? 0 : 1;
}
