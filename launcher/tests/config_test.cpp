#include "app.hpp"

#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>
#ifdef _WIN32
#include <windows.h>
#endif

namespace fs = std::filesystem;

namespace {

int failures = 0;

void check(bool ok, const char *what) {
    std::printf("  %s  %s\n", ok ? "PASS" : "FAIL", what);
    if (!ok) ++failures;
}

}  // namespace

int main() {
    const auto stamp = std::chrono::steady_clock::now().time_since_epoch().count();
    const fs::path dir = fs::temp_directory_path() / ("oe-config-test-" + std::to_string(stamp));
    std::error_code ec;
    fs::create_directories(dir, ec);
    if (ec) {
        std::printf("cannot create temp dir: %s\n", ec.message().c_str());
        return 1;
    }
    const std::string path = (dir / "launcher.ini").string();

    std::printf("missing file\n");
    oe::Config defaults;
    defaults.iso = "/stale.iso";
    check(!oe::load_config_file(defaults, path), "missing launcher.ini reports not found");
    check(defaults.iso.empty(), "missing launcher.ini resets the config");
    check(defaults.serial == "SLES_537.68", "default serial is PAL");
    check(defaults.scale == 1, "default scale is 1");
    check(defaults.filter == "cas", "default filter is cas");
    check(defaults.hud == "safe", "default HUD mode is safe 4:3");
    check(!defaults.upscale2d, "default upscale2d is off");
    check(defaults.fmv_mode == "none", "default fmv_mode is none");
    check(!defaults.hd_textures, "default hd_textures is off");
    check(defaults.bindings[0].name == std::string("dpad_up"), "default bindings start with dpad_up");
    check(defaults.bindings[16].keys == std::vector<std::string>({"Left Shift", "Mouse X2"}),
          "default binding keeps keys with spaces");

    std::printf("roundtrip\n");
    oe::Config out;
    out.iso = "/games/Sword of Etheria (PAL).iso";
    out.game = "/tools/ps2-native-recomp checkout";
    out.memcard = "/cards/my memory card.ps2";
    out.assets = "/assets/game disc";
    out.serial = "SLPM_660.33";
    out.language = "es";
    out.scale = 6;
    out.filter = "bilinear";
    out.fullscreen = true;
    out.widescreen = true;
    out.hud = "wide";
    out.upscale2d = true;
    out.fmv_mode = "realtime";
    out.hd_textures = true;
    out.ntsc = true;
    out.vsync = "fifo";
    out.osd = true;
    out.master_volume = 75;
    out.muted = true;
    out.mute_unfocused = true;
    out.bgm_volume = 60;
    out.sfx_volume = 85;
    out.fmv_volume = 90;
    out.reverb = false;
    out.reverb_volume = 40;
    out.audio_stretch = false;
    out.menu_beeps = false;
    out.audio_device = "PipeWire Output";
    out.bindings[0].keys = {"Up", "Keypad 8"};
    out.bindings[12].keys = {"Space", "Return", "Keypad Enter"};
    out.bindings[16].keys = {"Left Shift", "Mouse X2"};
    check(oe::save_config_file(out, path), "save_config_file writes the ini");
    check(fs::exists(path), "launcher.ini exists after save");

    oe::Config in;
    check(oe::load_config_file(in, path), "load_config_file reads the ini");
    check(in.iso == out.iso && in.game == out.game && in.memcard == out.memcard && in.assets == out.assets,
          "paths roundtrip with spaces");
    check(in.serial == out.serial && in.language == out.language, "serial and language roundtrip");
    check(in.scale == 6 && in.filter == "bilinear" && in.fullscreen && in.widescreen && in.ntsc,
          "scale/filter/fullscreen/widescreen/ntsc roundtrip");
    check(in.hud == "wide", "hud mode roundtrips");
    check(in.upscale2d, "upscale2d roundtrips");
    check(in.fmv_mode == "realtime", "fmv_mode roundtrips");
    check(in.hd_textures, "hd_textures roundtrips");
    check(in.vsync == "fifo" && in.osd, "vsync and osd roundtrip");
    check(in.master_volume == 75 && in.muted && in.mute_unfocused, "master_volume/muted/mute_unfocused roundtrip");
    check(in.bgm_volume == 60 && in.sfx_volume == 85 && in.fmv_volume == 90, "bgm/sfx/fmv volumes roundtrip");
    check(!in.reverb && in.reverb_volume == 40 && !in.audio_stretch && !in.menu_beeps, "reverb/stretch/beeps roundtrip");
    check(in.audio_device == "PipeWire Output", "audio_device roundtrips with spaces");
    check(in.bindings[0].keys == out.bindings[0].keys, "binding with a space roundtrips");
    check(in.bindings[12].keys == out.bindings[12].keys, "multi-word binding roundtrips");
    check(in.bindings[16].keys == out.bindings[16].keys, "Left Shift roundtrips");
    bool names = true;
    for (int i = 0; i < oe::kActionCount; ++i) names = names && in.bindings[i].name == out.bindings[i].name;
    check(names, "all binding names roundtrip");

    std::printf("default bindings roundtrip\n");
    oe::Config saved_default;
    check(oe::save_config_file(saved_default, path), "save defaults");
    oe::Config loaded_default;
    check(oe::load_config_file(loaded_default, path), "load defaults");
    bool same = true;
    for (int i = 0; i < oe::kActionCount; ++i) same = same && loaded_default.bindings[i].keys == saved_default.bindings[i].keys;
    check(same, "every default binding key (including spaces) roundtrips");

    std::printf("manual ini\n");
    {
        std::ofstream f(path, std::ios::binary);
        f << "\xEF\xBB\xBF# comment\n; another\n"
             "ISO = /tmp/a.iso\nSCALE = 9\nfilter = soft\nFullscreen = TRUE\nwidescreen = 0\nhud = extended\nupscale2d = ON\nfmv_mode = a\nhd_textures = ON\nvideo = NTSC\n"
             "bind.dpad_up = W, Up Arrow\nbind.cross = Space,  Return , Keypad Enter\n"
             "unknown = ignored\nno equals here\n";
    }
    oe::Config parsed;
    check(oe::load_config_file(parsed, path), "manual ini with BOM/comments parses");
    check(parsed.iso == "/tmp/a.iso", "keys are case-insensitive");
    check(parsed.scale == 6, "scale is clamped to 6");
    check(parsed.filter == "bilinear", "filter alias soft maps to bilinear");
    check(parsed.fullscreen && !parsed.widescreen && parsed.ntsc, "booleans and video parse");
    check(parsed.hud == "wide", "hud alias extended maps to wide");
    check(parsed.upscale2d, "upscale2d alias on maps to true");
    check(parsed.fmv_mode == "hd", "fmv_mode alias a maps to hd");
    check(parsed.hd_textures, "hd_textures alias on maps to true");
    check(parsed.bindings[0].keys == std::vector<std::string>({"W", "Up Arrow"}), "bind keys split on commas and keep spaces");
    check(parsed.bindings[12].keys == std::vector<std::string>({"Space", "Return", "Keypad Enter"}),
          "bind keys trim around commas");
    check(parsed.serial == "SLES_537.68", "absent serial keeps default");

    std::printf("failures\n");
    const fs::path blocker = dir / "blocker";
    {
        std::ofstream f(blocker);
        f << "x";
    }
    check(!oe::save_config_file(out, (blocker / "launcher.ini").string()), "save into non-directory fails cleanly");
    check(!oe::load_config_file(parsed, (dir / "missing" / "launcher.ini").string()), "missing path returns false");

    std::printf("environment\n");
    const auto env_value = [](const char *name) {
#ifdef _WIN32
        // apply_environment uses SetEnvironmentVariableW, which updates the process block that child
        // processes inherit (the runtime); the CRT's getenv cache is not updated on Windows.
        char buf[64] = {};
        const DWORD n = GetEnvironmentVariableA(name, buf, sizeof buf);
        return n ? std::string(buf, n) : std::string();
#else
        const char *v = std::getenv(name);
        return v ? std::string(v) : std::string();
#endif
    };
    oe::Config envcfg;
    envcfg.scale = 3;
    envcfg.filter = "cas";
    envcfg.upscale2d = true;
    envcfg.fmv_mode = "hd";
    envcfg.hd_textures = true;
    oe::apply_environment(envcfg);
    check(env_value("PS2_UPSCALE2D") == "1", "apply_environment exports PS2_UPSCALE2D=1 when enabled");
    check(env_value("PS2_FMV_MODE") == "hd", "apply_environment exports PS2_FMV_MODE=hd");
    check(!env_value("PS2_HD_MOVIES_DIR").empty(), "apply_environment exports PS2_HD_MOVIES_DIR in hd mode");
    check(env_value("PS2_HD_TEXTURES") == "1", "apply_environment exports PS2_HD_TEXTURES=1 when enabled");
    check(!env_value("PS2_HD_TEXTURES_DIR").empty(), "apply_environment exports PS2_HD_TEXTURES_DIR when enabled");
    check(env_value("PS2_SCALE") == "3" && env_value("PS2_LOOK") == "5", "scale and filter still exported");
    envcfg.upscale2d = false;
    envcfg.fmv_mode = "none";
    envcfg.hd_textures = false;
    oe::apply_environment(envcfg);
    check(env_value("PS2_UPSCALE2D") == "0", "apply_environment exports PS2_UPSCALE2D=0 when disabled");
    check(env_value("PS2_FMV_MODE") == "none", "apply_environment exports PS2_FMV_MODE=none");
    check(env_value("PS2_HD_MOVIES_DIR").empty(), "apply_environment clears PS2_HD_MOVIES_DIR outside hd mode");
    check(env_value("PS2_HD_TEXTURES") == "0", "apply_environment exports PS2_HD_TEXTURES=0 when disabled");
    check(env_value("PS2_HD_TEXTURES_DIR").empty(), "apply_environment clears PS2_HD_TEXTURES_DIR when disabled");

    std::printf("hd titlecards generator\n");
    check(!oe::hd_tex_pack_running(), "hd_tex_pack_running is false before starting");
    oe::Config empty_assets;
    empty_assets.assets.clear();
    check(!oe::start_hd_tex_pack(empty_assets, (dir / "hd-textures.log").string()),
          "start_hd_tex_pack refuses to run with empty assets dir");

    std::printf("runtime update detection\n");
    {
        const fs::path rt_dir = dir / "rt";
        const fs::path build_dir = rt_dir / "build" / "native-sword";
        const fs::path disc_dir = rt_dir / "games" / "sword" / "disc";
        const fs::path patch_file = dir / "sword.patch";
        fs::create_directories(build_dir, ec);
        fs::create_directories(disc_dir, ec);
        {
            std::ofstream f(patch_file, std::ios::binary);
            f << "diff --git a/a b/a\n";
        }
        const std::string expected_hash = oe::sha256_file(patch_file.string());
        check(expected_hash.size() == 64, "sha256_file returns 64 hex chars");

        oe::Config rt_cfg;
        rt_cfg.game = rt_dir.string();
        rt_cfg.serial = "SLES_537.68";
        check(!oe::runtime_update_needed(rt_cfg, patch_file.string()),
              "runtime_update_needed is false before game is built");

        // Create fake built executable + ELF
        {
            std::ofstream f(oe::game_exe(rt_cfg), std::ios::binary);
            f << "elf";
        }
        {
            std::ofstream f(oe::game_elf(rt_cfg), std::ios::binary);
            f << "elf";
        }
        check(oe::game_built(rt_cfg), "fake game_built reports true");
        check(oe::runtime_update_needed(rt_cfg, patch_file.string()),
              "missing .patch-hash flags runtime update needed");

        const fs::path hash_file = build_dir / ".patch-hash";
        {
            std::ofstream f(hash_file, std::ios::binary);
            f << expected_hash << "\n";
        }
        check(!oe::runtime_update_needed(rt_cfg, patch_file.string()),
              "matching .patch-hash reports runtime up to date");

        {
            std::ofstream f(hash_file, std::ios::binary);
            f << "0000000000000000000000000000000000000000000000000000000000000000\n";
        }
        check(oe::runtime_update_needed(rt_cfg, patch_file.string()),
              "mismatched .patch-hash flags runtime update needed");
    }

    fs::remove_all(dir, ec);
    if (failures) {
        std::printf("config_test: %d failed\n", failures);
        return 1;
    }
    std::printf("config_test ok\n");
    return 0;
}
