#pragma once

#include "i18n.hpp"

#include <array>
#include <cstdint>
#include <string>
#include <vector>

namespace oe {

// One game controller button and the keys that press it (keys.ini of ps2-native-recomp).
struct Binding {
    const char *name;                 // the word keys.ini uses
    i18n::Key label;                  // what the launcher shows
    std::vector<std::string> keys;    // SDL key names, "Left Mouse", ...
};

constexpr int kActionCount = 26;
using Bindings = std::array<Binding, kActionCount>;

Bindings default_bindings();

struct Config {
    std::string iso;        // the user's disc image (only needed to prepare)
    std::string game;       // the ps2-native-recomp checkout (built game lives inside)
    std::string memcard;    // memory card file (created on first save)
    std::string assets;     // the ISO extracted to a folder; the game reads this, not the ISO
    std::string serial;     // SLES_537.68 (Europe) or SLPM_660.33 (Japan)
    std::string language;   // "en" or "es"; empty means resolve from the system
    int scale = 1;          // inner resolution: 1 to 6
    std::string filter = "cas";  // presentation filter: integer, bilinear or cas
    bool fullscreen = false;
    bool widescreen = false;
    std::string hud = "safe";  // 2D layer with widescreen: safe (centred 4:3) or wide (full width)
    bool upscale2d = false;    // opt-in runtime upscale of FMV and HUD 2D sampling (PS2_UPSCALE2D=1)
    std::string fmv_mode = "none";  // none, realtime (deblock + EASU/RCAS), hd (opt-in pack with fallback)
    bool hd_textures = false;       // opt-in 2D HD texture replacement (title-card artwork PNGs)
    bool ntsc = false;      // false: PAL (50 Hz), true: NTSC (60 Hz)
    std::string vsync = "mailbox";  // fifo, mailbox, immediate
    bool osd = false;
    int master_volume = 100;
    bool muted = false;
    bool mute_unfocused = false;
    int bgm_volume = 100;
    int sfx_volume = 100;
    int fmv_volume = 100;
    bool reverb = true;
    int reverb_volume = 100;
    bool audio_stretch = true;
    bool menu_beeps = true;
    std::string audio_device;
    Bindings bindings = default_bindings();
};

struct IsoCheck {
    bool ok = false;
    std::string serial;     // "SLES_537.68" when the image is the expected game
    std::string message;    // what to show the user
};

std::string data_dir();                 // where settings, the card and saves live
std::string exe_path();                 // full path of the running launcher executable
std::string config_path();              // <data>/launcher.ini
std::string default_memcard();          // <data>/memcard.ps2
std::string default_assets();           // <data>/game/disc (the ISO extracted)
std::string default_hd_movies_dir();    // <data>/hd-movies (opt-in pre-upscaled FMV pack)
std::string default_hd_textures_dir();  // <data>/hd-textures (opt-in 2D HD texture PNGs)
int count_hd_movies();                  // number of .mp4/.mkv/.webm files under <data>/hd-movies/MOVIE
int count_hd_textures();                // number of .png files under <data>/hd-textures
bool assets_ready(const Config &c);     // the extraction finished
std::string quick_dir();                // <data>/quick (keys.ini, quick saves)
std::string game_exe(const Config &c);  // build/native-sword/ps2run(.exe)
std::string game_elf(const Config &c);  // games/sword/disc/SLES_537.68
std::string game_log(const Config &c);  // newest runtime log (games/<id>/logs)

bool load_config(Config &c);
bool save_config(const Config &c);
bool load_config_file(Config &c, const std::string &path);
bool save_config_file(const Config &c, const std::string &path);
void apply_environment(const Config &c);
IsoCheck check_iso(const std::string &path);
std::string pick_file();
void open_path(const std::string &path);
bool write_keys_ini(const Config &c);
bool read_keys_ini(Config &c);

bool prepare_game(const Config &c, const std::string &log_path);  // starts the build script
bool prepare_running();
int prepare_wait();
bool hd_ffmpeg_available();                                       // checks PATH for ffmpeg
bool hd_span_available();                                         // checks SPAN_NCNN_VULKAN / PATH for span-ncnn-vulkan
bool start_hd_pack(const Config &c, const std::string &log_path); // runs scripts/upscale-fmv.py --resume
bool hd_pack_running();
int hd_pack_wait();
void stop_hd_pack();
bool start_hd_tex_pack(const Config &c, const std::string &log_path);  // runs scripts/upscale-textures.py --disc --resume
bool hd_tex_pack_running();
int hd_tex_pack_wait();
void stop_hd_tex_pack();
bool game_built(const Config &c);
std::string sha256_file(const std::string &path);
bool runtime_update_needed(const Config &c, const std::string &patch_path_override = {});
bool spawn_game(const Config &c, std::string &error);
void wait_game();            // poll the game process
bool game_running();
void stop_game();

}  // namespace oe
