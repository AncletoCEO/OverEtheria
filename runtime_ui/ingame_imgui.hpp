#pragma once

// Prototype A (PS2_MENU_UI=imgui): Dear ImGui in-game PC settings menu living outside tools/ps2-native-recomp/.
// Supports WebGPU (wgpu-native v24 WGPUStringView ABI) and SDL_Renderer fallback, with full gamepad/keyboard/mouse
// navigation, bilingual EN/ES labels (Latin-1 TTF), and optional FPS/frame-time OSD.

#include "settings_bridge.hpp"

#include <SDL.h>
#include <cstdint>
#include <string>
#include <vector>

namespace ps2ui {

struct KeyRow {
    std::string label;
    std::string keys;
};

class IngameImGui {
public:
    bool init_wgpu(SDL_Window *window, void *wgpu_device, void *wgpu_queue, std::uint32_t surface_format);
    bool init_sdl_renderer(SDL_Window *window, SDL_Renderer *renderer);
    void shutdown();

    bool is_initialized() const { return initialized_; }
    void process_event(const SDL_Event &ev);

    // Builds the ImGui frame (menu when open, plus optional OSD corner widget).
    // Safe to call when menu is closed: does zero draw work if !menu_open && !settings.osd.
    void render_wgpu(void *wgpu_render_pass, std::uint32_t fb_w, std::uint32_t fb_h,
                     bool menu_open, RuntimeSettings &settings, const SettingsCallbacks &cb,
                     const std::vector<KeyRow> &key_rows, int capturing_row, const std::string &key_note,
                     const std::function<void(int)> &on_rebind_row, const std::function<void()> &on_reset_keys);

    void render_sdl(SDL_Renderer *renderer, bool menu_open, RuntimeSettings &settings, const SettingsCallbacks &cb,
                    const std::vector<KeyRow> &key_rows, int capturing_row, const std::string &key_note,
                    const std::function<void(int)> &on_rebind_row, const std::function<void()> &on_reset_keys);

private:
    void build_ui(bool menu_open, RuntimeSettings &settings, const SettingsCallbacks &cb,
                  const std::vector<KeyRow> &key_rows, int capturing_row, const std::string &key_note,
                  const std::function<void(int)> &on_rebind_row, const std::function<void()> &on_reset_keys);
    void load_fonts_and_style();

    bool initialized_ = false;
    bool using_wgpu_ = false;
    bool quit_confirm_ = false;
    SDL_Window *window_ = nullptr;
};

}  // namespace ps2ui
