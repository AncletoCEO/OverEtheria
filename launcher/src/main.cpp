#include "app.hpp"
#include "update.hpp"

#include "imgui.h"
#include "imgui_impl_sdl2.h"
#include "imgui_impl_sdlrenderer2.h"

#ifdef OE_CONSOLE
#define SDL_MAIN_HANDLED
#endif
#include <SDL.h>

#ifdef _WIN32
#include <windows.h>
#endif

#include <algorithm>
#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <initializer_list>
#include <string>
#include <vector>

namespace fs = std::filesystem;

namespace {

constexpr const char *kTitle = "OverEtheria";
#ifndef OE_VERSION
#define OE_VERSION "1.0.5"
#endif

void wrapped_disabled(const char *text) {
    ImGui::PushStyleColor(ImGuiCol_Text, ImGui::GetStyleColorVec4(ImGuiCol_TextDisabled));
    ImGui::TextWrapped("%s", text);
    ImGui::PopStyleColor();
}

void wrapped_colored(const ImVec4 &color, const char *text) {
    ImGui::PushStyleColor(ImGuiCol_Text, color);
    ImGui::TextWrapped("%s", text);
    ImGui::PopStyleColor();
}
constexpr const char *kVersion = OE_VERSION;

std::string clean(const std::string &text) {
    // The log can hold a UTF-16 line from an older run: keep printable UTF-8, drop the rest.
    std::string out;
    out.reserve(text.size());
    for (std::size_t i = 0; i < text.size();) {
        const unsigned char c = static_cast<unsigned char>(text[i]);
        if (c == 0) {
            ++i;
            continue;
        }
        if (c < 0x20 && c != '\n' && c != '\t' && c != '\r') {
            ++i;
            continue;
        }
        if (c < 0x80) {
            out += static_cast<char>(c);
            ++i;
            continue;
        }
        int extra = (c >> 5) == 0x6 ? 1 : (c >> 4) == 0xE ? 2 : (c >> 3) == 0x1E ? 3 : -1;
        bool valid = extra > 0 && i + static_cast<std::size_t>(extra) < text.size();
        for (int k = 1; valid && k <= extra; ++k)
            if ((static_cast<unsigned char>(text[i + static_cast<std::size_t>(k)]) & 0xC0) != 0x80) valid = false;
        if (valid) {
            out.append(text, i, static_cast<std::size_t>(extra) + 1);
            i += static_cast<std::size_t>(extra) + 1;
        } else {
            out += '.';
            ++i;
        }
    }
    return out;
}

std::string tail(const std::string &path, std::size_t lines) {
    std::ifstream in(path);
    if (!in) return {};
    std::vector<std::string> all;
    std::string line;
    while (std::getline(in, line)) all.push_back(clean(line));
    std::string out;
    const std::size_t first = all.size() > lines ? all.size() - lines : 0;
    for (std::size_t i = first; i < all.size(); ++i) out += all[i] + "\n";
    return out;
}

std::string last_log_line(const std::string &path) {
    std::ifstream in(path);
    if (!in) return {};
    std::string line, last;
    while (std::getline(in, line)) {
        line = clean(line);
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t')) line.pop_back();
        const std::size_t first = line.find_first_not_of(" \t");
        if (first == std::string::npos) continue;
        last = line.substr(first);
    }
    if (last.size() > 240) last = last.substr(0, 237) + "...";
    return last;
}

std::string last_error_line(const std::string &path) {
    std::ifstream in(path);
    if (!in) return {};
    std::string line, last, error;
    while (std::getline(in, line)) {
        line = clean(line);
        while (!line.empty() && (line.back() == '\r' || line.back() == ' ' || line.back() == '\t')) line.pop_back();
        const std::size_t first = line.find_first_not_of(" \t");
        if (first == std::string::npos) continue;
        line.erase(0, first);
        last = line;
        std::string lower = line;
        std::transform(lower.begin(), lower.end(), lower.begin(),
                       [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
        static const char *const needles[] = {"error", "failed", "could not", "couldn't", "missing", "halted", "fatal", "refused", "not found", "exception"};
        if (std::any_of(std::begin(needles), std::end(needles), [&](const char *needle) { return lower.find(needle) != std::string::npos; })) error = line;
    }
    std::string chosen = error.empty() ? last : error;
    if (chosen.size() > 240) chosen = chosen.substr(0, 237) + "...";
    return chosen;
}

#if !defined(_WIN32)
struct PickerEntry {
    std::string name;
    bool is_dir;
};

void picker_list(const std::string &dir, std::vector<PickerEntry> &entries, std::string &error) {
    entries.clear();
    error.clear();
    std::error_code ec;
    const fs::path base(dir);
    if (!fs::is_directory(base, ec)) {
        error = dir;
        return;
    }
    fs::directory_iterator it(base, fs::directory_options::skip_permission_denied, ec), end;
    if (ec) {
        error = ec.message();
        return;
    }
    for (; it != end; it.increment(ec)) {
        if (ec) break;
        std::error_code entry_error;
        const bool is_dir = it->is_directory(entry_error);
        const std::string name = it->path().filename().string();
        if (!is_dir) {
            std::string ext = it->path().extension().string();
            std::transform(ext.begin(), ext.end(), ext.begin(),
                           [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
            if (ext != ".iso") continue;
        }
        entries.push_back(PickerEntry{name, is_dir});
    }
    std::sort(entries.begin(), entries.end(), [](const PickerEntry &a, const PickerEntry &b) {
        if (a.is_dir != b.is_dir) return a.is_dir > b.is_dir;
        return a.name < b.name;
    });
}
#endif

std::pair<std::size_t, std::uint64_t> dir_stats(const std::string &dir) {
    std::size_t files = 0;
    std::uint64_t bytes = 0;
    std::error_code ec;
    if (dir.empty()) return {0, 0};
    for (fs::recursive_directory_iterator it(fs::u8path(dir), fs::directory_options::skip_permission_denied, ec), end; it != end;
         it.increment(ec)) {
        if (ec) break;
        std::error_code file_error;
        if (it->is_regular_file(file_error) && !file_error) {
            const auto size = fs::file_size(*it, file_error);
            if (!file_error) {
                ++files;
                bytes += size;
            }
        }
    }
    return {files, bytes};
}

struct Progress {
    int percent = 0;
    std::string text;
    bool found = false;
};

Progress read_progress(const std::string &path) {
    Progress progress;
    std::ifstream in(path);
    if (!in) return progress;
    std::string line;
    while (std::getline(in, line)) {
        std::string clean_line = clean(line);
        if (clean_line.rfind("\xEF\xBB\xBF", 0) == 0) clean_line.erase(0, 3);  // BOM of the log file
        if (clean_line.rfind("[progress] ", 0) != 0) continue;
        const std::size_t space = clean_line.find(' ', 11);
        const std::string number = clean_line.substr(11, space == std::string::npos ? std::string::npos : space - 11);
        const int percent = std::atoi(number.c_str());
        if (percent < 0 || percent > 100) continue;
        progress.percent = percent;
        progress.text = space == std::string::npos ? std::string{} : clean_line.substr(space + 1);
        progress.found = true;
    }
    return progress;
}

std::string suggested_game_dir() {
    // <repo>/tools/ps2-native-recomp when the launcher lives inside the repo; otherwise a
    // writable folder in the data directory (the release package ships no runtime).
    fs::path dir = fs::current_path();
    for (int i = 0; i < 5; ++i) {
        const fs::path candidate = dir / "tools" / "ps2-native-recomp";
        if (fs::exists(candidate)) return candidate.string();
        if (!dir.has_parent_path() || dir.parent_path() == dir) break;
        dir = dir.parent_path();
    }
    return (fs::path(oe::data_dir()) / "runtime" / "ps2-native-recomp").string();
}

namespace i18n = oe::i18n;

// Effective language: --lang > OE_LANG > launcher.ini > system locale > English.
i18n::Lang resolve_language(const std::string &flag, const std::string &stored) {
    if (!flag.empty()) return i18n::parse_language(flag);
    if (const char *env = std::getenv("OE_LANG"); env != nullptr && env[0] != '\0') return i18n::parse_language(env);
    if (!stored.empty()) return i18n::parse_language(stored);
    return i18n::detect_system_language();
}

std::string format_message(i18n::Key key, int code) {
    const std::string value = std::to_string(code);
    char buffer[512];
    std::snprintf(buffer, sizeof buffer, i18n::tr(key), value.c_str());
    return buffer;
}

std::string format_message(i18n::Key key, const std::string &first, const std::string &second = {}) {
    char buffer[512];
    std::snprintf(buffer, sizeof buffer, i18n::tr(key), first.c_str(), second.c_str());
    return buffer;
}

}  // namespace

int main(int argc, char **argv) {
#if defined(_WIN32) && !defined(OE_CONSOLE)
    // A GUI program has no console: give the command line modes the parent's one, unless
    // stdout is already redirected (a file or pipe: CI, scripts, Start-Process -Redirect*).
    if (argc > 1) {
        const HANDLE out = GetStdHandle(STD_OUTPUT_HANDLE);
        const DWORD out_type = (out == nullptr || out == INVALID_HANDLE_VALUE) ? FILE_TYPE_UNKNOWN : GetFileType(out);
        if (out_type == FILE_TYPE_UNKNOWN && AttachConsole(ATTACH_PARENT_PROCESS)) {
            std::freopen("CONOUT$", "w", stdout);
            std::freopen("CONOUT$", "w", stderr);
        }
    }
#endif
    bool demo_progress = false;
    bool want_help = false;
    std::string lang_flag;
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--progress-demo") {
            demo_progress = true;  // captures only: draws the bar with the current log
            continue;
        }
        if (arg == "--help" || arg == "-h") {
            want_help = true;
            continue;
        }
        if (arg == "--lang" && i + 1 < argc) {
            lang_flag = argv[++i];
            continue;
        }
        if (arg.rfind("--lang=", 0) == 0) {
            lang_flag = arg.substr(7);
            continue;
        }
        if (arg == "--version") {
            std::printf("%s launcher %s\n", kTitle, kVersion);
            return 0;
        }
        if (arg == "--data-dir") {
            std::printf("%s\n", oe::data_dir().c_str());
            return 0;
        }
    }

    oe::Config config;
    const bool had_config = oe::load_config(config);
    if (config.game.empty()) config.game = suggested_game_dir();
    if (config.memcard.empty()) config.memcard = oe::default_memcard();
    if (config.assets.empty()) config.assets = oe::default_assets();
    if (config.serial.empty()) config.serial = "SLES_537.68";
    if (had_config) oe::read_keys_ini(config);

    const i18n::Lang resolved = resolve_language(lang_flag, config.language);
    i18n::set_language(resolved);
    config.language = i18n::language_code(resolved);

    if (want_help) {
        std::printf("%s", i18n::tr(i18n::Key::HelpText));
        return 0;
    }

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--check-iso" && i + 1 < argc) {
            const oe::IsoCheck check = oe::check_iso(argv[i + 1]);
            std::printf("%s %s\n", check.ok ? "ok" : "error", check.message.c_str());
            return check.ok ? 0 : 1;
        }
        if (arg == "--last-progress" && i + 1 < argc) {
            const Progress progress = read_progress(argv[i + 1]);
            std::printf("%d %s\n", progress.percent, progress.text.c_str());
            return progress.found ? 0 : 1;
        }
        if (arg == "--print-paths") {
            oe::Config paths = config;
            std::printf("game=%s\nexe=%s\nelf=%s\nassets=%s\nmemcard=%s\n", paths.game.c_str(),
                        oe::game_exe(paths).c_str(), oe::game_elf(paths).c_str(), paths.assets.c_str(),
                        paths.memcard.c_str());
            return 0;
        }
        if (arg == "--play") {
            oe::Config play_config = config;
            std::string error;
            if (!oe::spawn_game(play_config, error)) {
                std::printf("%s\n", error.c_str());
                return 1;
            }
            std::printf("%s\n", i18n::tr(i18n::Key::CliGameStarted));
            return 0;
        }
        if (arg == "--prepare" && i + 1 < argc) {
            oe::Config prepare_config = config;
            prepare_config.iso = argv[i + 1];
            if (i + 3 < argc && std::string(argv[i + 2]) == "--game") {
                prepare_config.game = argv[i + 3];
                i += 2;
            }
            const oe::IsoCheck check = oe::check_iso(prepare_config.iso);
            std::printf("%s\n", check.message.c_str());
            if (!check.ok) return 2;
            const std::string log = (fs::path(oe::data_dir()) / "prepare.log").string();
            if (!oe::prepare_game(prepare_config, log)) {
                std::printf("%s\n", i18n::tr(i18n::Key::CliPrepareLaunchFailed));
                return 3;
            }
            const int code = oe::prepare_wait();
            std::printf("%s", tail(log, 40).c_str());
            return code;
        }
    }

    if (SDL_Init(SDL_INIT_VIDEO | SDL_INIT_TIMER) != 0) {
        std::fprintf(stderr, "SDL_Init: %s\n", SDL_GetError());
        return 1;
    }
#ifdef OE_CONSOLE
    std::fprintf(stderr, "[launcher] SDL_Init ok\n");
#endif
    SDL_Window *window = SDL_CreateWindow(kTitle, SDL_WINDOWPOS_CENTERED, SDL_WINDOWPOS_CENTERED, 1120, 780,
                                          SDL_WINDOW_RESIZABLE | SDL_WINDOW_ALLOW_HIGHDPI);
#ifdef OE_CONSOLE
    if (!window) {
        std::fprintf(stderr, "SDL_CreateWindow: %s\n", SDL_GetError());
        return 1;
    }
#endif
    SDL_Renderer *renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_ACCELERATED | SDL_RENDERER_PRESENTVSYNC);
    if (!renderer) renderer = SDL_CreateRenderer(window, -1, SDL_RENDERER_SOFTWARE);

    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    ImGuiIO &io = ImGui::GetIO();
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard;
    io.IniFilename = nullptr;
    ImGui::StyleColorsDark();
    ImGui::GetStyle().ScaleAllSizes(1.25f);
    io.FontGlobalScale = 1.25f;
    ImGui_ImplSDL2_InitForSDLRenderer(window, renderer);
    ImGui_ImplSDLRenderer2_Init(renderer);

    bool iso_ok = false;
    oe::IsoCheck iso;
    if (!config.iso.empty()) {
        iso = oe::check_iso(config.iso);
        iso_ok = iso.ok;
    }

    int capturing = -1;
    bool dirty = false;
    bool confirm_card_reset = false;
    std::string prepare_log = (fs::path(oe::data_dir()) / "prepare.log").string();
    std::string prepare_message;
    bool preparing = demo_progress;
    std::string hd_pack_log = (fs::path(oe::data_dir()) / "hd-pack.log").string();
    std::string hd_pack_message;
    bool hd_generating = false;
    bool hd_has_ffmpeg = oe::hd_ffmpeg_available();
    int hd_cached_count = oe::count_hd_movies();
    Uint32 hd_last_poll = 0;
    int hd_textures_count = oe::count_hd_textures();
    Uint32 hd_textures_poll = 0;
    std::string hd_tex_log = (fs::path(oe::data_dir()) / "hd-textures.log").string();
    std::string hd_tex_message;
    bool hd_tex_generating = false;
    bool hd_tex_has_span = oe::hd_span_available();
#if !defined(_WIN32)
    bool picker_open = false;
    std::string picker_dir;
    std::string picker_error;
    std::vector<PickerEntry> picker_entries;
#endif

    bool running = false;
    std::string play_error;
    Uint32 play_started = 0;
    bool play_closed_early = false;
    bool quit = false;
    while (!quit) {
        SDL_Event event;
        while (SDL_PollEvent(&event)) {
            ImGui_ImplSDL2_ProcessEvent(&event);
            if (event.type == SDL_QUIT) quit = true;
            if (event.type == SDL_WINDOWEVENT && event.window.event == SDL_WINDOWEVENT_CLOSE &&
                event.window.windowID == SDL_GetWindowID(window))
                quit = true;
            if (capturing >= 0) {
                std::string name;
                if (event.type == SDL_KEYDOWN) name = SDL_GetScancodeName(event.key.keysym.scancode);
                else if (event.type == SDL_MOUSEBUTTONDOWN) {
                    switch (event.button.button) {
                    case SDL_BUTTON_LEFT: name = "Left Mouse"; break;
                    case SDL_BUTTON_RIGHT: name = "Right Mouse"; break;
                    case SDL_BUTTON_MIDDLE: name = "Middle Mouse"; break;
                    case SDL_BUTTON_X1: name = "Mouse X1"; break;
                    case SDL_BUTTON_X2: name = "Mouse X2"; break;
                    default: break;
                    }
                } else if (event.type == SDL_MOUSEWHEEL) {
                    name = event.wheel.y > 0 ? "Wheel Up" : "Wheel Down";
                }
                if (!name.empty()) {
                    config.bindings[capturing].keys = {name};
                    capturing = -1;
                    dirty = true;
                }
            }
        }
        if (running && !oe::game_running()) {
            running = false;
            oe::wait_game();
            play_closed_early = (SDL_GetTicks() - play_started) < 20000;
        }
        if (!demo_progress && preparing && !oe::prepare_running()) {
            preparing = false;
            const int code = oe::prepare_wait();
            if (code == 0 && oe::game_built(config)) {
                prepare_message = i18n::tr(i18n::Key::PrepareDone);
            } else if (code == 0) {
                prepare_message = i18n::tr(i18n::Key::PrepareDoneNoExe);
            } else {
                prepare_message = format_message(i18n::Key::PrepareFailedFmt, code);
                const std::string detail = last_error_line(prepare_log);
                if (!detail.empty()) prepare_message += "\n" + detail;
            }
        }

        ImGui_ImplSDLRenderer2_NewFrame();
        ImGui_ImplSDL2_NewFrame();
        ImGui::NewFrame();

        const ImGuiViewport *vp = ImGui::GetMainViewport();
        ImGui::SetNextWindowPos(vp->WorkPos);
        ImGui::SetNextWindowSize(vp->WorkSize);
        ImGui::Begin("##root", nullptr,
                     ImGuiWindowFlags_NoTitleBar | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoMove |
                         ImGuiWindowFlags_NoBringToFrontOnFocus | ImGuiWindowFlags_NoScrollbar);

        ImGui::TextColored(ImVec4(0.72f, 0.86f, 1.0f, 1.0f), "%s", kTitle);
        ImGui::SameLine();
        ImGui::TextDisabled("launcher %s · Sword of Etheria (SLES_537.68)", kVersion);
        ImGui::SameLine();
        const bool ready = (iso_ok || oe::assets_ready(config)) && oe::game_built(config);
        ImGui::TextColored(ready ? ImVec4(0.4f, 0.9f, 0.5f, 1.0f) : ImVec4(0.95f, 0.75f, 0.3f, 1.0f),
                           "%s", i18n::tr(ready ? i18n::Key::StatusReady : i18n::Key::StatusNotReady));
        // Language selector: switches the live UI and persists the choice right away.
        ImGui::SameLine(ImGui::GetWindowWidth() - 260.0f);
        ImGui::TextUnformatted(i18n::tr(i18n::Key::LanguageLabel));
        for (i18n::Lang lang : {i18n::Lang::En, i18n::Lang::Es}) {
            ImGui::SameLine();
            const bool active = i18n::language() == lang;
            if (active) ImGui::PushStyleColor(ImGuiCol_Button, ImVec4(0.25f, 0.48f, 0.75f, 1.0f));
            const char *label = lang == i18n::Lang::Es ? "Español" : "English";
            if (ImGui::SmallButton(label) && !active) {
                i18n::set_language(lang);
                config.language = i18n::language_code(lang);
                oe::save_config(config);
            }
            if (active) ImGui::PopStyleColor();
        }
        ImGui::Separator();

        if (ImGui::BeginTabBar("##tabs")) {
            if (ImGui::BeginTabItem(i18n::tr(i18n::Key::TabGame))) {
                ImGui::Spacing();
                ImGui::TextWrapped("%s", i18n::tr(i18n::Key::GameIntro));
                ImGui::Spacing();
                char iso_buffer[1024];
                std::snprintf(iso_buffer, sizeof iso_buffer, "%s", config.iso.c_str());
                ImGui::SetNextItemWidth(-1);
                if (ImGui::InputText("##iso", iso_buffer, sizeof iso_buffer)) config.iso = iso_buffer;
                if (ImGui::Button(i18n::tr(i18n::Key::ChooseIso))) {
#ifdef _WIN32
                    const std::string picked = oe::pick_file();
                    if (!picked.empty()) config.iso = picked;
#else
                    picker_open = true;
                    std::error_code start_error;
                    fs::path start = config.iso.empty() ? fs::current_path(start_error) : fs::path(config.iso).parent_path();
                    if (!fs::is_directory(start, start_error)) start = fs::current_path(start_error);
                    picker_dir = start.string();
                    picker_list(picker_dir, picker_entries, picker_error);
#endif
                }
                ImGui::SameLine();
                if (ImGui::Button(i18n::tr(i18n::Key::Check))) {
                    iso = oe::check_iso(config.iso);
                    iso_ok = iso.ok;
                    if (iso.ok) config.serial = iso.serial;
                }
                ImGui::SameLine();
                wrapped_disabled(config.iso.empty() ? i18n::tr(i18n::Key::NoFileChosen) : config.iso.c_str());
                wrapped_colored(iso_ok ? ImVec4(0.4f, 0.9f, 0.5f, 1.0f) : ImVec4(0.9f, 0.55f, 0.45f, 1.0f),
                                iso.message.empty() ? i18n::tr(i18n::Key::ChooseIsoHint) : iso.message.c_str());

                ImGui::Spacing();
                ImGui::Separator();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::GameFolderLabel));
                char game_buffer[1024];
                std::snprintf(game_buffer, sizeof game_buffer, "%s", config.game.c_str());
                ImGui::SetNextItemWidth(-1);
                if (ImGui::InputText("##game", game_buffer, sizeof game_buffer)) config.game = game_buffer;
                const bool built = oe::game_built(config);
                const bool rt_update = built && oe::runtime_update_needed(config);
                ImGui::TextColored(built ? ImVec4(0.4f, 0.9f, 0.5f, 1.0f) : ImVec4(0.95f, 0.55f, 0.45f, 1.0f),
                                   "%s", i18n::tr(built ? i18n::Key::GameReady : i18n::Key::GameNotReady));
                if (rt_update) {
                    wrapped_colored(ImVec4(0.95f, 0.78f, 0.3f, 1.0f), i18n::tr(i18n::Key::RuntimeUpdateAvailable));
                }
                ImGui::BeginDisabled(!iso_ok || preparing);
                if (ImGui::Button(i18n::tr(rt_update ? i18n::Key::UpdateRuntime : i18n::Key::PrepareGame))) {
                    std::error_code ec;
                    fs::create_directories(oe::data_dir(), ec);
                    std::ofstream(prepare_log, std::ios::trunc).close();  // each preparation starts clean
                    preparing = oe::prepare_game(config, prepare_log);
                    prepare_message = preparing ? i18n::tr(i18n::Key::PrepareStarting) : i18n::tr(i18n::Key::PrepareStartFailed);
                }
                ImGui::EndDisabled();
                if (preparing) {
                    const Progress progress = read_progress(prepare_log);
                    const std::string label = std::to_string(progress.percent) + "%  " +
                                              (progress.text.empty() ? i18n::tr(i18n::Key::PrepareProgressFallback) : progress.text);
                    ImGui::ProgressBar(static_cast<float>(progress.percent) / 100.0f, ImVec2(-1, 0), label.c_str());
                } else if (!prepare_message.empty()) {
                    ImGui::TextWrapped("%s", prepare_message.c_str());
                }
                ImGui::SameLine();
                if (ImGui::Button(i18n::tr(i18n::Key::OpenLog))) oe::open_path(prepare_log);
                if (ImGui::CollapsingHeader(i18n::tr(i18n::Key::PrepareLogHeader))) {
                    const std::string log = tail(prepare_log, 200);
                    ImGui::BeginChild("##log", ImVec2(0, 240), true);
                    ImGui::TextUnformatted(log.empty() ? i18n::tr(i18n::Key::NoLogs) : log.c_str());
                    ImGui::EndChild();
                }

                ImGui::Spacing();
                ImGui::Separator();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::GameContentLabel));
                char assets_buffer[1024];
                std::snprintf(assets_buffer, sizeof assets_buffer, "%s", config.assets.c_str());
                ImGui::SetNextItemWidth(-1);
                if (ImGui::InputText("##assets", assets_buffer, sizeof assets_buffer)) config.assets = assets_buffer;
                const bool extracted = oe::assets_ready(config);
                if (extracted) {
                    const auto [files, bytes] = dir_stats(config.assets);
                    ImGui::TextColored(ImVec4(0.4f, 0.9f, 0.5f, 1.0f), i18n::tr(i18n::Key::ContentExtractedFmt), files,
                                       static_cast<double>(bytes) / 1e9);
                } else {
                    ImGui::TextColored(ImVec4(0.95f, 0.75f, 0.3f, 1.0f), "%s", i18n::tr(i18n::Key::ContentNotExtracted));
                }
                if (ImGui::Button(i18n::tr(i18n::Key::OpenContentFolder))) oe::open_path(config.assets);
                ImGui::EndTabItem();
            }

            if (ImGui::BeginTabItem(i18n::tr(i18n::Key::TabVideo))) {
                const float bottom_reserve = 84.0f;
                ImGui::BeginChild("##video_scroll", ImVec2(0.0f, std::max(120.0f, ImGui::GetContentRegionAvail().y - bottom_reserve)), false);
                ImGui::Spacing();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::InternalResolution));
                for (int s = 1; s <= 6; ++s) {
                    if (ImGui::RadioButton(std::to_string(s).append("x").c_str(), config.scale == s)) {
                        config.scale = s;
                        dirty = true;
                    }
                    if (s < 6) ImGui::SameLine();
                }
                wrapped_disabled(i18n::tr(i18n::Key::ResolutionHint));
                ImGui::Spacing();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::PresentationFilter));
                const char *filter_values[] = {"integer", "bilinear", "cas"};
                const i18n::Key filter_labels[] = {i18n::Key::FilterInteger, i18n::Key::FilterBilinear,
                                                   i18n::Key::FilterCas};
                for (int f = 0; f < 3; ++f) {
                    if (ImGui::RadioButton(i18n::tr(filter_labels[f]), config.filter == filter_values[f])) {
                        config.filter = filter_values[f];
                        dirty = true;
                    }
                    if (f < 2) ImGui::SameLine();
                }
                wrapped_disabled(i18n::tr(i18n::Key::FilterHint));
                ImGui::Spacing();
                if (ImGui::Checkbox(i18n::tr(i18n::Key::UpscaleFmvHud), &config.upscale2d)) dirty = true;
                wrapped_disabled(i18n::tr(i18n::Key::UpscaleFmvHudHint));
                ImGui::Spacing();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::FmvQualityMode));
                const char *fmv_values[] = {"none", "realtime", "hd"};
                const i18n::Key fmv_labels[] = {i18n::Key::FmvModeNone, i18n::Key::FmvModeRealtime, i18n::Key::FmvModeHd};
                for (int m = 0; m < 3; ++m) {
                    if (ImGui::RadioButton(i18n::tr(fmv_labels[m]), config.fmv_mode == fmv_values[m])) {
                        config.fmv_mode = fmv_values[m];
                        dirty = true;
                    }
                    if (m < 2) ImGui::SameLine();
                }
                wrapped_disabled(i18n::tr(i18n::Key::FmvModeHint));
                ImGui::Spacing();
                if (ImGui::Checkbox(i18n::tr(i18n::Key::HdTextures), &config.hd_textures)) dirty = true;
                wrapped_disabled(i18n::tr(i18n::Key::HdTexturesHint));
                {
                    ImGui::PushID("hd_textures");
                    const Uint32 now = SDL_GetTicks();
                    if (hd_tex_generating && !oe::hd_tex_pack_running()) {
                        hd_tex_generating = false;
                        const int code = oe::hd_tex_pack_wait();
                        hd_textures_count = oe::count_hd_textures();
                        if (code == 0) {
                            hd_tex_message = i18n::tr(i18n::Key::HdTexturesDone);
                            if (hd_textures_count > 0 && !config.hd_textures) {
                                config.hd_textures = true;
                                dirty = true;
                            }
                        } else {
                            hd_tex_message = format_message(i18n::Key::HdTexturesFailedFmt, code);
                            const std::string detail = last_error_line(hd_tex_log);
                            if (!detail.empty()) hd_tex_message += "\n" + detail;
                        }
                    } else if (now - hd_textures_poll > 1500) {
                        hd_textures_poll = now;
                        hd_has_ffmpeg = oe::hd_ffmpeg_available();
                        hd_tex_has_span = oe::hd_span_available();
                        hd_textures_count = oe::count_hd_textures();
                    }
                    const std::string hd_textures_dir = oe::default_hd_textures_dir();
                    const bool assets_ok = oe::assets_ready(config);
                    if (hd_textures_count > 0) {
                        ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0.45f, 0.9f, 0.55f, 1.0f));
                        ImGui::TextWrapped(i18n::tr(i18n::Key::HdTexturesStatusFmt), hd_textures_count, hd_textures_dir.c_str());
                        ImGui::PopStyleColor();
                    } else {
                        wrapped_colored(ImVec4(0.95f, 0.75f, 0.3f, 1.0f), i18n::tr(i18n::Key::HdTexturesMissing));
                    }
                    {
                        char tools_buf[256];
                        std::snprintf(tools_buf, sizeof tools_buf, i18n::tr(i18n::Key::HdTexturesToolsFmt),
                                      hd_tex_has_span ? "OK" : "no", hd_has_ffmpeg ? "OK" : "MISSING");
                        wrapped_disabled(tools_buf);
                    }
                    if (!assets_ok) {
                        wrapped_colored(ImVec4(0.95f, 0.75f, 0.3f, 1.0f), i18n::tr(i18n::Key::HdTexturesNeedAssets));
                    } else if (!hd_has_ffmpeg) {
                        wrapped_colored(ImVec4(0.95f, 0.55f, 0.45f, 1.0f), i18n::tr(i18n::Key::HdTexturesNeedTools));
                    }
                    if (hd_tex_generating) {
                        if (ImGui::Button(i18n::tr(i18n::Key::HdTexturesCancel))) {
                            oe::stop_hd_tex_pack();
                            hd_tex_generating = false;
                            hd_textures_count = oe::count_hd_textures();
                        }
                        ImGui::SameLine();
                        wrapped_disabled(i18n::tr(i18n::Key::HdTexturesGenerating));
                        const std::string line = last_log_line(hd_tex_log);
                        if (!line.empty()) wrapped_disabled(line.c_str());
                    } else {
                        ImGui::BeginDisabled(!assets_ok || !hd_has_ffmpeg);
                        if (ImGui::Button(i18n::tr(i18n::Key::HdTexturesGenerate))) {
                            hd_tex_message.clear();
                            if (oe::start_hd_tex_pack(config, hd_tex_log)) hd_tex_generating = true;
                        }
                        ImGui::EndDisabled();
                    }
                    if (!hd_tex_generating && !hd_tex_message.empty()) {
                        wrapped_disabled(hd_tex_message.c_str());
                    }
                    if (ImGui::Button(i18n::tr(i18n::Key::HdTexturesOpenFolder))) {
                        std::error_code ec;
                        std::filesystem::create_directories(hd_textures_dir, ec);
                        hd_textures_count = oe::count_hd_textures();
                        oe::open_path(hd_textures_dir);
                    }
                    ImGui::SameLine();
                    if (ImGui::Button(i18n::tr(i18n::Key::HdTexturesOpenLog))) {
                        std::error_code ec;
                        if (std::filesystem::exists(hd_tex_log, ec)) oe::open_path(hd_tex_log);
                    }
                    ImGui::PopID();
                }
                ImGui::Spacing();
                if (config.fmv_mode == "hd") {
                    const Uint32 now = SDL_GetTicks();
                    if (hd_generating && !oe::hd_pack_running()) {
                        hd_generating = false;
                        const int code = oe::hd_pack_wait();
                        hd_cached_count = oe::count_hd_movies();
                        if (code == 0) {
                            hd_pack_message = i18n::tr(i18n::Key::FmvHdDone);
                        } else {
                            hd_pack_message = format_message(i18n::Key::FmvHdFailedFmt, code);
                            const std::string detail = last_error_line(hd_pack_log);
                            if (!detail.empty()) hd_pack_message += "\n" + detail;
                        }
                    } else if (now - hd_last_poll > 1500) {
                        hd_last_poll = now;
                        hd_has_ffmpeg = oe::hd_ffmpeg_available();
                        hd_cached_count = oe::count_hd_movies();
                    }
                    const std::string hd_dir = oe::default_hd_movies_dir();
                    const bool assets_ok = oe::assets_ready(config);
                    ImGui::Spacing();
                    if (hd_cached_count > 0) {
                        ImGui::PushStyleColor(ImGuiCol_Text, ImVec4(0.45f, 0.9f, 0.55f, 1.0f));
                        ImGui::TextWrapped(i18n::tr(i18n::Key::FmvHdPackStatusFmt), hd_cached_count, hd_dir.c_str());
                        ImGui::PopStyleColor();
                    } else {
                        wrapped_colored(ImVec4(0.95f, 0.75f, 0.3f, 1.0f), i18n::tr(i18n::Key::FmvHdPackMissing));
                    }
                    {
                        char tools_buf[256];
                        std::snprintf(tools_buf, sizeof tools_buf, i18n::tr(i18n::Key::FmvHdToolsFmt),
                                      hd_has_ffmpeg ? "OK" : "MISSING");
                        wrapped_disabled(tools_buf);
                    }
                    if (!assets_ok) {
                        wrapped_colored(ImVec4(0.95f, 0.75f, 0.3f, 1.0f), i18n::tr(i18n::Key::FmvHdNeedAssets));
                    } else if (!hd_has_ffmpeg) {
                        wrapped_colored(ImVec4(0.95f, 0.55f, 0.45f, 1.0f), i18n::tr(i18n::Key::FmvHdNeedFfmpeg));
                    }
                    if (hd_generating) {
                        if (ImGui::Button(i18n::tr(i18n::Key::FmvHdCancel))) {
                            oe::stop_hd_pack();
                            hd_generating = false;
                            hd_cached_count = oe::count_hd_movies();
                        }
                        ImGui::SameLine();
                        wrapped_disabled(i18n::tr(i18n::Key::FmvHdGenerating));
                        const std::string line = last_log_line(hd_pack_log);
                        if (!line.empty()) wrapped_disabled(line.c_str());
                    } else {
                        ImGui::BeginDisabled(!assets_ok || !hd_has_ffmpeg);
                        if (ImGui::Button(i18n::tr(i18n::Key::FmvHdGenerate))) {
                            hd_pack_message.clear();
                            if (oe::start_hd_pack(config, hd_pack_log)) hd_generating = true;
                        }
                        ImGui::EndDisabled();
                    }
                    if (!hd_generating && !hd_pack_message.empty()) {
                        wrapped_disabled(hd_pack_message.c_str());
                    }
                    if (ImGui::Button(i18n::tr(i18n::Key::FmvHdOpenFolder))) {
                        std::error_code ec;
                        std::filesystem::create_directories(hd_dir, ec);
                        oe::open_path(hd_dir);
                    }
                    ImGui::SameLine();
                    if (ImGui::Button(i18n::tr(i18n::Key::FmvHdOpenLog))) {
                        std::error_code ec;
                        if (std::filesystem::exists(hd_pack_log, ec)) oe::open_path(hd_pack_log);
                    }
                }
                ImGui::Spacing();
                if (ImGui::Checkbox(i18n::tr(i18n::Key::Fullscreen), &config.fullscreen)) dirty = true;
                if (ImGui::Checkbox(i18n::tr(i18n::Key::Widescreen), &config.widescreen)) dirty = true;
                wrapped_disabled(i18n::tr(i18n::Key::WidescreenHint));
                ImGui::Spacing();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::HudMode));
                if (ImGui::RadioButton(i18n::tr(i18n::Key::Hud43), config.hud == "safe")) {
                    config.hud = "safe";
                    dirty = true;
                }
                ImGui::SameLine();
                if (ImGui::RadioButton(i18n::tr(i18n::Key::HudWide), config.hud == "wide")) {
                    config.hud = "wide";
                    dirty = true;
                }
                wrapped_disabled(i18n::tr(i18n::Key::HudHint));
                ImGui::Spacing();
                ImGui::TextUnformatted(i18n::tr(i18n::Key::VideoFormat));
                if (ImGui::RadioButton("PAL (50 Hz)", !config.ntsc)) {
                    config.ntsc = false;
                    dirty = true;
                }
                ImGui::SameLine();
                if (ImGui::RadioButton("NTSC (60 Hz)", config.ntsc)) {
                    config.ntsc = true;
                    dirty = true;
                }
                wrapped_disabled(i18n::tr(i18n::Key::VideoFormatHint));
                ImGui::EndChild();
                ImGui::EndTabItem();
            }

            if (ImGui::BeginTabItem(i18n::tr(i18n::Key::TabControls))) {
                ImGui::Spacing();
                ImGui::TextWrapped("%s", i18n::tr(i18n::Key::ControlsIntro));
                ImGui::Spacing();
                if (ImGui::BeginTable("##bindings", 3, ImGuiTableFlags_RowBg | ImGuiTableFlags_BordersInnerH | ImGuiTableFlags_SizingStretchProp)) {
                    ImGui::TableSetupColumn(i18n::tr(i18n::Key::ActionColumn), ImGuiTableColumnFlags_WidthStretch, 0.45f);
                    ImGui::TableSetupColumn(i18n::tr(i18n::Key::KeysColumn), ImGuiTableColumnFlags_WidthStretch, 0.55f);
                    ImGui::TableSetupColumn("", ImGuiTableColumnFlags_WidthFixed, 90);
                    ImGui::TableHeadersRow();
                    for (int i = 0; i < oe::kActionCount; ++i) {
                        ImGui::TableNextRow();
                        ImGui::TableSetColumnIndex(0);
                        ImGui::TextUnformatted(i18n::tr(config.bindings[i].label));
                        ImGui::TableSetColumnIndex(1);
                        std::string keys;
                        for (const auto &k : config.bindings[i].keys) keys += (keys.empty() ? "" : ", ") + k;
                        ImGui::TextUnformatted(keys.empty() ? i18n::tr(i18n::Key::NoBindings) : keys.c_str());
                        ImGui::TableSetColumnIndex(2);
                        if (capturing == i) {
                            ImGui::TextColored(ImVec4(1.0f, 0.8f, 0.3f, 1.0f), "%s", i18n::tr(i18n::Key::PressAKey));
                        } else if (ImGui::Button((std::string(i18n::tr(i18n::Key::Change)) + "##" + std::to_string(i)).c_str())) {
                            capturing = i;
                        }
                    }
                    ImGui::EndTable();
                }
                ImGui::Spacing();
                if (ImGui::Button(i18n::tr(i18n::Key::RestoreDefaults))) {
                    config.bindings = oe::default_bindings();
                    dirty = true;
                }
                ImGui::SameLine();
                if (ImGui::Button(i18n::tr(i18n::Key::SaveControls))) {
                    prepare_message = i18n::tr(oe::write_keys_ini(config) ? i18n::Key::ControlsSaved : i18n::Key::ControlsSaveFailed);
                }
                ImGui::SameLine();
                if (ImGui::Button(i18n::tr(i18n::Key::OpenControlsFile))) oe::open_path((fs::path(oe::quick_dir()) / "keys.ini").string());
                ImGui::EndTabItem();
            }

            if (ImGui::BeginTabItem(i18n::tr(i18n::Key::TabSave))) {
                ImGui::Spacing();
                ImGui::TextWrapped("%s", i18n::tr(i18n::Key::SaveIntro));
                ImGui::Spacing();
                char card_buffer[1024];
                std::snprintf(card_buffer, sizeof card_buffer, "%s", config.memcard.c_str());
                ImGui::SetNextItemWidth(-1);
                if (ImGui::InputText("##card", card_buffer, sizeof card_buffer)) config.memcard = card_buffer;
                std::error_code ec;
                const bool exists = fs::exists(config.memcard, ec);
                ImGui::TextColored(exists ? ImVec4(0.4f, 0.9f, 0.5f, 1.0f) : ImVec4(0.95f, 0.75f, 0.3f, 1.0f),
                                   "%s", i18n::tr(exists ? i18n::Key::CardExists : i18n::Key::CardMissing));
                if (ImGui::Button(i18n::tr(i18n::Key::OpenSaveFolder))) oe::open_path(fs::path(config.memcard).parent_path().string());
                ImGui::SameLine();
                ImGui::BeginDisabled(!exists);
                if (ImGui::Button(i18n::tr(i18n::Key::ResetCard))) confirm_card_reset = true;
                ImGui::EndDisabled();
                if (confirm_card_reset) {
                    wrapped_colored(ImVec4(0.95f, 0.55f, 0.45f, 1.0f), i18n::tr(i18n::Key::ResetWarning));
                    if (ImGui::Button(i18n::tr(i18n::Key::YesDelete))) {
                        fs::remove(config.memcard, ec);
                        confirm_card_reset = false;
                    }
                    ImGui::SameLine();
                    if (ImGui::Button(i18n::tr(i18n::Key::Cancel))) confirm_card_reset = false;
                }
                ImGui::Spacing();
                wrapped_disabled(i18n::tr(i18n::Key::QuickSavesHint));
                ImGui::EndTabItem();
            }

            ImGui::EndTabBar();
        }

        const oe::UpdateStatus update = oe::update_status();
        const bool update_running = oe::update_busy();
        ImGui::Separator();
        ImGui::BeginDisabled(running || !ready || update_running);
        if (ImGui::Button(i18n::tr(i18n::Key::Play), ImVec2(160, 40))) {
            play_error.clear();
            play_closed_early = false;
            play_started = SDL_GetTicks();
            if (oe::save_config(config)) dirty = false;
            oe::write_keys_ini(config);
            if (oe::spawn_game(config, play_error)) running = true;
        }
        ImGui::EndDisabled();
        ImGui::SameLine();
        ImGui::BeginDisabled(!running);
        if (ImGui::Button(i18n::tr(i18n::Key::Stop), ImVec2(120, 40))) {
            oe::stop_game();
            running = false;
        }
        ImGui::EndDisabled();
        ImGui::SameLine();
        if (ImGui::Button(i18n::tr(i18n::Key::GameLogButton))) {
            const std::string log = oe::game_log(config);
            oe::open_path(log.empty() ? (fs::path(oe::data_dir()) / "game.log").string() : log);
        }
        ImGui::SameLine();
        const bool can_install = update.phase == oe::UpdatePhase::Available;
        ImGui::BeginDisabled(running || preparing || update_running);
        if (ImGui::Button(i18n::tr(can_install ? i18n::Key::UpdateInstall : i18n::Key::UpdateCheck))) {
            if (can_install) oe::update_install();
            else oe::update_check(kVersion);
        }
        ImGui::EndDisabled();
        std::string update_message;
        ImVec4 update_color(0.72f, 0.76f, 0.82f, 1.0f);
        switch (update.phase) {
        case oe::UpdatePhase::Idle: break;
        case oe::UpdatePhase::Checking: update_message = i18n::tr(i18n::Key::UpdateChecking); break;
        case oe::UpdatePhase::Available:
            update_message = format_message(i18n::Key::UpdateAvailableFmt, update.latest, kVersion);
            update_color = ImVec4(0.4f, 0.9f, 0.5f, 1.0f);
            break;
        case oe::UpdatePhase::UpToDate:
            update_message = format_message(i18n::Key::UpdateUpToDateFmt, kVersion);
            update_color = ImVec4(0.4f, 0.9f, 0.5f, 1.0f);
            break;
        case oe::UpdatePhase::Downloading: update_message = i18n::tr(i18n::Key::UpdateDownloading); break;
        case oe::UpdatePhase::Applying: update_message = i18n::tr(i18n::Key::UpdateApplying); break;
        case oe::UpdatePhase::Restarting: update_message = i18n::tr(i18n::Key::UpdateRestarting); break;
        case oe::UpdatePhase::Error:
            update_message = format_message(i18n::Key::UpdateErrorFmt, update.error);
            update_color = ImVec4(0.95f, 0.55f, 0.45f, 1.0f);
            break;
        case oe::UpdatePhase::Unsupported:
            update_message = i18n::tr(i18n::Key::UpdateUnsupported);
            update_color = ImVec4(0.95f, 0.75f, 0.3f, 1.0f);
            break;
        }
        if (!update_message.empty()) ImGui::TextColored(update_color, "%s", update_message.c_str());
        if (!play_error.empty()) {
            ImGui::SameLine();
            ImGui::TextColored(ImVec4(0.95f, 0.55f, 0.45f, 1.0f), "%s", play_error.c_str());
        }
        if (play_closed_early) {
            ImGui::TextColored(ImVec4(0.95f, 0.55f, 0.45f, 1.0f), "%s", i18n::tr(i18n::Key::GameClosedEarly));
        }
        if (running) {
            ImGui::SameLine();
            wrapped_disabled(i18n::tr(i18n::Key::GameOpenHint));
        }
        ImGui::End();

#if !defined(_WIN32)
        const char *picker_title = i18n::tr(i18n::Key::PickIsoTitle);
        if (picker_open) {
            ImGui::OpenPopup(picker_title);
            picker_open = false;
        }
        if (ImGui::BeginPopupModal(picker_title, nullptr, ImGuiWindowFlags_AlwaysAutoResize)) {
            ImGui::TextUnformatted(picker_dir.c_str());
            ImGui::Separator();
            ImGui::BeginChild("##picker", ImVec2(520, 340), true);
            if (ImGui::Selectable("..")) {
                const fs::path parent = fs::path(picker_dir).parent_path();
                if (!parent.empty()) {
                    picker_dir = parent.string();
                    picker_list(picker_dir, picker_entries, picker_error);
                }
            }
            for (const PickerEntry &entry : picker_entries) {
                const std::string label = entry.is_dir ? entry.name + "/" : entry.name;
                if (!ImGui::Selectable(label.c_str())) continue;
                if (entry.is_dir) {
                    picker_dir = (fs::path(picker_dir) / entry.name).string();
                    picker_list(picker_dir, picker_entries, picker_error);
                } else {
                    config.iso = (fs::path(picker_dir) / entry.name).string();
                    ImGui::CloseCurrentPopup();
                }
            }
            ImGui::EndChild();
            if (!picker_error.empty()) ImGui::TextDisabled("%s", picker_error.c_str());
            if (ImGui::Button(i18n::tr(i18n::Key::Cancel))) ImGui::CloseCurrentPopup();
            ImGui::EndPopup();
        }
#endif

        if (dirty) {
            if (oe::save_config(config)) dirty = false;
        }

        ImGui::Render();
        SDL_SetRenderDrawColor(renderer, 18, 20, 26, 255);
        SDL_RenderClear(renderer);
        ImGui_ImplSDLRenderer2_RenderDrawData(ImGui::GetDrawData(), renderer);
        SDL_RenderPresent(renderer);
        if (oe::update_take_restart()) quit = true;
    }

    if (hd_generating) oe::stop_hd_pack();
    if (hd_tex_generating) oe::stop_hd_tex_pack();
    if (running) oe::stop_game();
    ImGui_ImplSDLRenderer2_Shutdown();
    ImGui_ImplSDL2_Shutdown();
    ImGui::DestroyContext();
    SDL_DestroyRenderer(renderer);
    SDL_DestroyWindow(window);
    SDL_Quit();
    return 0;
}
