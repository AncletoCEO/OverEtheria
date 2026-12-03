#include "app.hpp"

#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>

namespace {

// The test goes through save_config/load_config, which use config_path(). That path may
// be the user's real launcher.ini (when the build folder is not the writable one), so the
// file is saved here and put back at the end: running the test changes nothing.
struct ConfigBackup {
    std::string path = oe::config_path();
    bool existed = false;
    std::string content;

    ConfigBackup() {
        std::error_code ec;
        existed = std::filesystem::exists(path, ec) && !ec;
        if (!existed) return;
        std::ifstream in(path, std::ios::binary);
        std::ostringstream text;
        text << in.rdbuf();
        content = text.str();
    }

    ~ConfigBackup() {
        std::error_code ec;
        if (!existed) {
            std::filesystem::remove(path, ec);
            return;
        }
        std::ofstream out(path, std::ios::binary | std::ios::trunc);
        out << content;
    }
};

}  // namespace

// The video settings live in launcher.ini and must come back after a restart: this round
// trip is what the launcher does on every start (load) and every change (save).
int main() {
    const ConfigBackup backup;
    int failures = 0;

    oe::Config saved;
    saved.scale = 3;
    saved.look = 2;
    saved.widescreen = true;
    saved.fullscreen = true;
    saved.ntsc = true;
    if (!oe::save_config(saved)) {
        std::fprintf(stderr, "save_config failed\n");
        return 1;
    }

    oe::Config loaded;
    if (!oe::load_config(loaded)) {
        std::fprintf(stderr, "load_config failed\n");
        return 1;
    }
    if (loaded.scale != saved.scale || loaded.look != saved.look || loaded.widescreen != saved.widescreen ||
        loaded.fullscreen != saved.fullscreen || loaded.ntsc != saved.ntsc) {
        std::fprintf(stderr, "video settings did not survive the round trip\n");
        ++failures;
    }

    // A file edited by hand can hold any number: the loader keeps it in range.
    oe::Config out_of_range;
    out_of_range.scale = 99;
    out_of_range.look = 99;
    if (!oe::save_config(out_of_range)) {
        std::fprintf(stderr, "save_config of out-of-range values failed\n");
        return 1;
    }
    oe::Config clamped;
    if (!oe::load_config(clamped)) {
        std::fprintf(stderr, "load_config of out-of-range values failed\n");
        return 1;
    }
    if (clamped.scale != 3) {
        std::fprintf(stderr, "scale 99 should load as 3, got %d\n", clamped.scale);
        ++failures;
    }
    if (clamped.look != 5) {
        std::fprintf(stderr, "look 99 should load as 5, got %d\n", clamped.look);
        ++failures;
    }

    if (failures == 0) std::printf("config round trip ok\n");
    return failures == 0 ? 0 : 1;
}
