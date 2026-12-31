#include "app.hpp"

#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <sstream>

namespace fs = std::filesystem;

namespace oe {
namespace {

std::string join(const std::vector<std::string> &keys) {
    std::string out;
    for (const auto &k : keys) out += (out.empty() ? "" : ", ") + k;
    return out;
}

std::string trim(const std::string &s) {
    std::size_t a = 0, b = s.size();
    while (a < b && std::isspace(static_cast<unsigned char>(s[a]))) ++a;
    while (b > a && std::isspace(static_cast<unsigned char>(s[b - 1]))) --b;
    return s.substr(a, b - a);
}

std::vector<std::string> split(const std::string &text) {
    std::vector<std::string> out;
    std::string item;
    for (char c : text) {
        if (c == ',') {
            const std::string key = trim(item);
            if (!key.empty()) out.push_back(key);
            item.clear();
        } else {
            item += c;
        }
    }
    const std::string key = trim(item);
    if (!key.empty()) out.push_back(key);
    return out;
}

std::string lower(std::string s) {
    std::transform(s.begin(), s.end(), s.begin(), [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    return s;
}

}  // namespace

Bindings default_bindings() {
    Bindings b{};
    const auto set = [&](int i, const char *name, i18n::Key label, std::vector<std::string> keys) {
        b[i] = Binding{name, label, std::move(keys)};
    };
    set(0, "dpad_up", i18n::Key::BindingDpadUp, {"Up"});
    set(1, "dpad_down", i18n::Key::BindingDpadDown, {"Down"});
    set(2, "dpad_left", i18n::Key::BindingDpadLeft, {"Left"});
    set(3, "dpad_right", i18n::Key::BindingDpadRight, {"Right"});
    set(4, "left_up", i18n::Key::BindingLeftUp, {"W"});
    set(5, "left_down", i18n::Key::BindingLeftDown, {"S"});
    set(6, "left_left", i18n::Key::BindingLeftLeft, {"A"});
    set(7, "left_right", i18n::Key::BindingLeftRight, {"D"});
    set(8, "right_up", i18n::Key::BindingRightUp, {"I"});
    set(9, "right_down", i18n::Key::BindingRightDown, {"K"});
    set(10, "right_left", i18n::Key::BindingRightLeft, {"J"});
    set(11, "right_right", i18n::Key::BindingRightRight, {"L"});
    set(12, "cross", i18n::Key::BindingCross, {"Space", "Return", "Keypad Enter"});
    set(13, "circle", i18n::Key::BindingCircle, {"E", "Middle Mouse"});
    set(14, "square", i18n::Key::BindingSquare, {"Left Mouse"});
    set(15, "triangle", i18n::Key::BindingTriangle, {"Right Mouse"});
    set(16, "l1", i18n::Key::BindingL1, {"Left Shift", "Mouse X2"});
    set(17, "r1", i18n::Key::BindingR1, {"F"});
    set(18, "l2", i18n::Key::BindingL2, {"Q"});
    set(19, "r2", i18n::Key::BindingR2, {"R"});
    set(20, "l3", i18n::Key::BindingL3, {"X"});
    set(21, "r3", i18n::Key::BindingR3, {"C"});
    set(22, "start", i18n::Key::BindingStart, {"Esc"});
    set(23, "select", i18n::Key::BindingSelect, {"Tab", "Backspace"});
    set(24, "roll", i18n::Key::BindingRoll, {"Left Ctrl", "Mouse X1"});
    set(25, "rage", i18n::Key::BindingRage, {"V"});
    return b;
}

bool load_config(Config &c) {
    return load_config_file(c, config_path());
}

bool load_config_file(Config &c, const std::string &path) {
    c = Config{};
    c.memcard = default_memcard();
    c.assets = default_assets();
    c.serial = "SLES_537.68";
    std::ifstream in(path);
    if (!in) return false;
    std::string line;
    bool first = true;
    while (std::getline(in, line)) {
        if (first) {
            first = false;
            if (line.rfind("\xEF\xBB\xBF", 0) == 0) line.erase(0, 3);  // BOM from another editor
        }
        line = trim(line);
        if (line.empty() || line[0] == '#' || line[0] == ';') continue;
        const auto eq = line.find('=');
        if (eq == std::string::npos) continue;
        const std::string key = lower(trim(line.substr(0, eq)));
        const std::string value = trim(line.substr(eq + 1));
        if (key == "iso") c.iso = value;
        else if (key == "game") c.game = value;
        else if (key == "memcard") c.memcard = value;
        else if (key == "assets") c.assets = value;
        else if (key == "serial") c.serial = value;
        else if (key == "language") c.language = value;
        else if (key == "filter") {
            const std::string f = lower(value);
            if (f == "integer" || f == "crisp") c.filter = "integer";
            else if (f == "bilinear" || f == "soft") c.filter = "bilinear";
            else if (f == "cas" || f == "sharp" || f == "sharp_edges") c.filter = "cas";
        }
        else if (key == "scale") c.scale = std::clamp(std::atoi(value.c_str()), 1, 6);
        else if (key == "fullscreen") c.fullscreen = value == "1" || lower(value) == "true";
        else if (key == "widescreen") c.widescreen = value == "1" || lower(value) == "true";
        else if (key == "hud") {
            const std::string v = lower(value);
            c.hud = v == "wide" || v == "extended" || v == "1" || v == "true" ? "wide" : "safe";
        }
        else if (key == "upscale2d") {
            const std::string v = lower(value);
            c.upscale2d = v == "1" || v == "true" || v == "on" || v == "yes";
        }
        else if (key == "fmv_mode") {
            const std::string v = lower(value);
            if (v == "realtime" || v == "b" || v == "deblock" || v == "fsr") c.fmv_mode = "realtime";
            else if (v == "hd" || v == "a" || v == "pack") c.fmv_mode = "hd";
            else c.fmv_mode = "none";
        }
        else if (key == "hd_textures") {
            const std::string v = lower(value);
            c.hd_textures = v == "1" || v == "true" || v == "on" || v == "yes";
        }
        else if (key == "video") c.ntsc = lower(value) == "ntsc";
        else if (key == "vsync") {
            const std::string v = lower(value);
            if (v == "fifo" || v == "1" || v == "on" || v == "true") c.vsync = "fifo";
            else if (v == "immediate" || v == "0" || v == "off" || v == "false") c.vsync = "immediate";
            else c.vsync = "mailbox";
        }
        else if (key == "osd") c.osd = value == "1" || lower(value) == "true" || lower(value) == "on";
        else if (key == "master_volume") c.master_volume = std::clamp(std::atoi(value.c_str()), 0, 100);
        else if (key == "muted") c.muted = value == "1" || lower(value) == "true" || lower(value) == "on";
        else if (key == "mute_unfocused") c.mute_unfocused = value == "1" || lower(value) == "true" || lower(value) == "on";
        else if (key == "bgm_volume") c.bgm_volume = std::clamp(std::atoi(value.c_str()), 0, 100);
        else if (key == "sfx_volume") c.sfx_volume = std::clamp(std::atoi(value.c_str()), 0, 100);
        else if (key == "fmv_volume") c.fmv_volume = std::clamp(std::atoi(value.c_str()), 0, 100);
        else if (key == "reverb") c.reverb = value == "1" || lower(value) == "true" || lower(value) == "on";
        else if (key == "reverb_volume") c.reverb_volume = std::clamp(std::atoi(value.c_str()), 0, 100);
        else if (key == "audio_stretch") c.audio_stretch = value == "1" || lower(value) == "true" || lower(value) == "on";
        else if (key == "menu_beeps") c.menu_beeps = value == "1" || lower(value) == "true" || lower(value) == "on";
        else if (key == "audio_device") c.audio_device = value;
        else if (key.rfind("bind.", 0) == 0) {
            const std::string name = key.substr(5);
            for (auto &b : c.bindings)
                if (name == b.name) b.keys = split(value);
        }
    }
    return true;
}

bool save_config(const Config &c) {
    return save_config_file(c, config_path());
}

bool save_config_file(const Config &c, const std::string &path) {
    std::error_code ec;
    const fs::path parent = fs::path(path).parent_path();
    if (!parent.empty()) fs::create_directories(parent, ec);
    std::ofstream out(path, std::ios::binary);
    if (!out) return false;
    out << "# OverEtheria launcher: local settings. Contains no game content.\n";
    out << "iso = " << c.iso << "\n";
    out << "game = " << c.game << "\n";
    out << "memcard = " << c.memcard << "\n";
    out << "assets = " << c.assets << "\n";
    out << "serial = " << c.serial << "\n";
    out << "language = " << c.language << "\n";
    out << "scale = " << c.scale << "\n";
    out << "filter = " << c.filter << "\n";
    out << "fullscreen = " << (c.fullscreen ? 1 : 0) << "\n";
    out << "widescreen = " << (c.widescreen ? 1 : 0) << "\n";
    out << "hud = " << c.hud << "\n";
    out << "upscale2d = " << (c.upscale2d ? 1 : 0) << "\n";
    out << "fmv_mode = " << c.fmv_mode << "\n";
    out << "hd_textures = " << (c.hd_textures ? 1 : 0) << "\n";
    out << "video = " << (c.ntsc ? "ntsc" : "pal") << "\n";
    out << "vsync = " << c.vsync << "\n";
    out << "osd = " << (c.osd ? 1 : 0) << "\n";
    out << "master_volume = " << std::clamp(c.master_volume, 0, 100) << "\n";
    out << "muted = " << (c.muted ? 1 : 0) << "\n";
    out << "mute_unfocused = " << (c.mute_unfocused ? 1 : 0) << "\n";
    out << "bgm_volume = " << std::clamp(c.bgm_volume, 0, 100) << "\n";
    out << "sfx_volume = " << std::clamp(c.sfx_volume, 0, 100) << "\n";
    out << "fmv_volume = " << std::clamp(c.fmv_volume, 0, 100) << "\n";
    out << "reverb = " << (c.reverb ? 1 : 0) << "\n";
    out << "reverb_volume = " << std::clamp(c.reverb_volume, 0, 100) << "\n";
    out << "audio_stretch = " << (c.audio_stretch ? 1 : 0) << "\n";
    out << "menu_beeps = " << (c.menu_beeps ? 1 : 0) << "\n";
    out << "audio_device = " << c.audio_device << "\n";
    for (const auto &b : c.bindings) out << "bind." << b.name << " = " << join(b.keys) << "\n";
    return true;
}

bool read_keys_ini(Config &c) {
    std::ifstream in(fs::path(quick_dir()) / "keys.ini");
    if (!in) return false;
    std::string line;
    while (std::getline(in, line)) {
        line = trim(line);
        if (line.empty() || line[0] == '#' || line[0] == ';') continue;
        const auto eq = line.find('=');
        if (eq == std::string::npos) continue;
        const std::string key = lower(trim(line.substr(0, eq)));
        for (auto &b : c.bindings)
            if (key == b.name) b.keys = split(line.substr(eq + 1));
    }
    return true;
}

// Writes keys.ini for ps2-native-recomp. Existing lines (comments included) stay;
// the action lines are replaced and missing ones are appended.
bool write_keys_ini(const Config &c) {
    std::error_code ec;
    fs::create_directories(quick_dir(), ec);
    const fs::path path = fs::path(quick_dir()) / "keys.ini";
    std::vector<std::string> lines;
    {
        std::ifstream in(path);
        std::string line;
        while (std::getline(in, line)) lines.push_back(line);
    }
    for (const auto &b : c.bindings) {
        const std::string prefix = std::string(b.name);
        bool replaced = false;
        for (auto &line : lines) {
            const std::string t = trim(line);
            if (t.empty() || t[0] == '#' || t[0] == ';') continue;
            const auto eq = t.find('=');
            if (eq == std::string::npos) continue;
            if (lower(trim(t.substr(0, eq))) == prefix) {
                line = prefix + std::string(23 - std::min<std::size_t>(22, prefix.size()), ' ') + "= " + join(b.keys);
                replaced = true;
                break;
            }
        }
        if (!replaced) lines.push_back(prefix + std::string(23 - std::min<std::size_t>(22, prefix.size()), ' ') + "= " + join(b.keys));
    }
    std::ofstream out(path, std::ios::binary);
    if (!out) return false;
    for (const auto &line : lines) out << line << "\n";
    return true;
}

}  // namespace oe
