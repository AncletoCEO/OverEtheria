#include "ingame_imgui.hpp"

#include "imgui.h"
#include "imgui_impl_sdl2.h"
#include "imgui_impl_sdlrenderer2.h"

#include <cstdio>
#include <filesystem>

namespace ps2ui {

namespace wgpu24 {
bool init(void *device_ptr, void *queue_ptr, std::uint32_t surface_format);
void shutdown();
void render_draw_data(ImDrawData *dd, void *render_pass_ptr, std::uint32_t fb_w, std::uint32_t fb_h);
}  // namespace wgpu24

namespace {

const char *tr(const RuntimeSettings &s, const char *en, const char *es) {
    return s.language == "es" ? es : en;
}

}  // namespace

void IngameImGui::load_fonts_and_style() {
    ImGuiIO &io = ImGui::GetIO();
    io.IniFilename = nullptr;
    io.ConfigFlags |= ImGuiConfigFlags_NavEnableKeyboard | ImGuiConfigFlags_NavEnableGamepad;

    static const ImWchar kLatinRanges[] = {0x0020, 0x00FF, 0};
    const char *const kFontPaths[] = {
        "/usr/share/fonts/noto/NotoSans-Regular.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
        "/usr/share/fonts/liberation/LiberationSans-Regular.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "C:\\Windows\\Fonts\\segoeui.ttf",
        "C:\\Windows\\Fonts\\arial.ttf",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    };
    bool loaded = false;
    std::error_code ec;
    for (const char *p : kFontPaths) {
        if (std::filesystem::exists(p, ec)) {
            if (io.Fonts->AddFontFromFileTTF(p, 18.0f, nullptr, kLatinRanges)) {
                loaded = true;
                break;
            }
        }
    }
    if (!loaded) io.Fonts->AddFontDefault();

    ImGui::StyleColorsDark();
    ImGuiStyle &st = ImGui::GetStyle();
    st.WindowRounding = 8.0f;
    st.FrameRounding = 5.0f;
    st.GrabRounding = 4.0f;
    st.TabRounding = 5.0f;
    st.WindowPadding = ImVec2(18.0f, 14.0f);
    st.ItemSpacing = ImVec2(10.0f, 8.0f);
    st.Colors[ImGuiCol_WindowBg] = ImVec4(0.06f, 0.07f, 0.10f, 0.92f);
    st.Colors[ImGuiCol_TitleBgActive] = ImVec4(0.14f, 0.16f, 0.22f, 1.0f);
    st.Colors[ImGuiCol_Header] = ImVec4(0.72f, 0.56f, 0.22f, 0.45f);
    st.Colors[ImGuiCol_HeaderHovered] = ImVec4(0.84f, 0.66f, 0.28f, 0.72f);
    st.Colors[ImGuiCol_SliderGrab] = ImVec4(0.92f, 0.74f, 0.34f, 1.0f);
    st.Colors[ImGuiCol_TabActive] = ImVec4(0.76f, 0.58f, 0.24f, 0.90f);
}

bool IngameImGui::init_wgpu(SDL_Window *window, void *wgpu_device, void *wgpu_queue, std::uint32_t surface_format) {
    if (initialized_) return true;
    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    load_fonts_and_style();
    window_ = window;
    using_wgpu_ = true;
    if (!ImGui_ImplSDL2_InitForOther(window)) return false;
    if (!wgpu24::init(wgpu_device, wgpu_queue, surface_format)) {
        ImGui_ImplSDL2_Shutdown();
        ImGui::DestroyContext();
        return false;
    }
    initialized_ = true;
    return true;
}

bool IngameImGui::init_sdl_renderer(SDL_Window *window, SDL_Renderer *renderer) {
    if (initialized_) return true;
    IMGUI_CHECKVERSION();
    ImGui::CreateContext();
    load_fonts_and_style();
    window_ = window;
    using_wgpu_ = false;
    if (!ImGui_ImplSDL2_InitForSDLRenderer(window, renderer)) return false;
    if (!ImGui_ImplSDLRenderer2_Init(renderer)) {
        ImGui_ImplSDL2_Shutdown();
        ImGui::DestroyContext();
        return false;
    }
    initialized_ = true;
    return true;
}

void IngameImGui::shutdown() {
    if (!initialized_) return;
    if (using_wgpu_) wgpu24::shutdown();
    else ImGui_ImplSDLRenderer2_Shutdown();
    ImGui_ImplSDL2_Shutdown();
    ImGui::DestroyContext();
    initialized_ = false;
}

void IngameImGui::process_event(const SDL_Event &ev) {
    if (!initialized_) return;
    ImGui_ImplSDL2_ProcessEvent(&ev);
}

void IngameImGui::build_ui(bool menu_open, RuntimeSettings &s, const SettingsCallbacks &cb,
                           const std::vector<KeyRow> &key_rows, int capturing_row, const std::string &key_note,
                           const std::function<void(int)> &on_rebind_row, const std::function<void()> &on_reset_keys) {
    const ImGuiViewport *vp = ImGui::GetMainViewport();

    // Lightweight top-left OSD (when enabled, even with menu closed).
    if (s.osd) {
        ImGui::SetNextWindowPos(ImVec2(12.0f, 12.0f), ImGuiCond_Always);
        ImGui::SetNextWindowBgAlpha(0.68f);
        ImGui::Begin("##oe_osd", nullptr,
                     ImGuiWindowFlags_NoDecoration | ImGuiWindowFlags_AlwaysAutoResize |
                         ImGuiWindowFlags_NoSavedSettings | ImGuiWindowFlags_NoFocusOnAppearing |
                         ImGuiWindowFlags_NoNav | ImGuiWindowFlags_NoInputs);
        ImGui::Text("FPS %.1f | %.1f ms | %dx | %s | audio %.0f ms",
                    s.fps, s.frame_ms, s.scale_now, s.widescreen ? "16:9" : "4:3", s.audio_ms);
        ImGui::End();
    }

    if (!menu_open) {
        quit_confirm_ = false;
        return;
    }

    ImGui::SetNextWindowPos(vp->GetCenter(), ImGuiCond_Always, ImVec2(0.5f, 0.5f));
    ImGui::SetNextWindowSize(ImVec2(std::min(vp->Size.x * 0.86f, 700.0f), std::min(vp->Size.y * 0.86f, 540.0f)), ImGuiCond_Always);

    const char *title = tr(s, "OverEtheria — Settings (F1 / Esc to resume)", "OverEtheria — Opciones (F1 / Esc para volver)");
    ImGui::Begin(title, nullptr, ImGuiWindowFlags_NoCollapse | ImGuiWindowFlags_NoResize | ImGuiWindowFlags_NoMove);

    bool video_dirty = false;
    bool audio_dirty = false;
    bool config_dirty = false;

    if (ImGui::BeginTabBar("##oe_tabs")) {
        // --- VIDEO TAB ---
        if (ImGui::BeginTabItem(tr(s, "Video", "Video"))) {
            if (ImGui::Checkbox(tr(s, "Fullscreen (F11)", "Pantalla completa (F11)"), &s.fullscreen)) video_dirty = config_dirty = true;

            const char *looks_en[] = {"Crisp (Integer)", "Crisp + smooth edges", "Soft (Bilinear)", "Soft + smooth edges", "Sharp (CAS)", "Sharp + smooth edges"};
            const char *looks_es[] = {"Nítido (Entero)", "Nítido + bordes suaves", "Suave (Bilineal)", "Suave + bordes suaves", "Afilado (CAS)", "Afilado + bordes suaves"};
            const char **looks = s.language == "es" ? looks_es : looks_en;
            if (ImGui::Combo(tr(s, "Picture filter", "Filtro de imagen"), &s.look, looks, 6)) video_dirty = config_dirty = true;

            if (ImGui::Checkbox(tr(s, "Widescreen 16:9 (Hor+)", "Panorámico 16:9 (Hor+)"), &s.widescreen)) video_dirty = config_dirty = true;
            ImGui::SameLine();
            if (ImGui::Checkbox(tr(s, "Wide HUD", "HUD ancho"), &s.hud_wide)) video_dirty = config_dirty = true;

            const char *fmv_en[] = {"Original (none)", "Real-time deblock/FSR", "HD Pack (pre-rendered)"};
            const char *fmv_es[] = {"Original (ninguno)", "Tiempo real (deblock/FSR)", "Paquete HD (pre-renderizado)"};
            if (ImGui::Combo(tr(s, "FMV quality", "Calidad de FMV"), &s.fmv_mode, s.language == "es" ? fmv_es : fmv_en, 3)) video_dirty = config_dirty = true;

            if (ImGui::Checkbox(tr(s, "2D Upscale (menus/HUD/FMV)", "Escalado 2D (menús/HUD/FMV)"), &s.upscale2d)) video_dirty = config_dirty = true;
            if (ImGui::Checkbox(tr(s, "HD 2D Textures (titlecards)", "Texturas HD 2D (tarjetas)"), &s.hd_textures)) video_dirty = config_dirty = true;

            const char *vsync_en[] = {"VSync (Fifo)", "Low Latency (Mailbox)", "Off (Immediate)"};
            const char *vsync_es[] = {"VSync (Fifo)", "Baja latencia (Mailbox)", "Desactivado (Immediate)"};
            if (ImGui::Combo(tr(s, "VSync / Present mode", "VSync / Presentación"), &s.present_mode, s.language == "es" ? vsync_es : vsync_en, 3))
                video_dirty = config_dirty = true;

            if (ImGui::Checkbox(tr(s, "Show FPS / frame-time OSD", "Mostrar OSD de FPS / frame-time"), &s.osd)) config_dirty = true;

            ImGui::Separator();
            ImGui::TextDisabled("%s", tr(s, "Applied on next start (or Apply & Restart):", "Se aplican al reiniciar (o Aplicar y reiniciar):"));
            if (s.scale_locked) {
                ImGui::Text("%s: %dx (PS2_SCALE)", tr(s, "Internal resolution", "Resolución interna"), s.scale_now);
            } else {
                if (ImGui::SliderInt(tr(s, "Internal resolution", "Resolución interna"), &s.scale_next, 1, 6, "%dx")) config_dirty = true;
            }
            const char *std_labels[] = {"PAL (50 Hz)", "NTSC (60 Hz)"};
            int std_idx = s.ntsc_next ? 1 : 0;
            if (ImGui::Combo(tr(s, "Video standard", "Estándar de video"), &std_idx, std_labels, 2)) {
                s.ntsc_next = (std_idx == 1);
                config_dirty = true;
            }
            if ((s.scale_next != s.scale_now || s.ntsc_next != s.ntsc_now) && cb.on_restart) {
                if (ImGui::Button(tr(s, "Apply & Restart", "Aplicar y reiniciar"))) {
                    if (cb.on_save_config) cb.on_save_config(s);
                    cb.on_restart();
                }
            }
            ImGui::EndTabItem();
        }

        // --- AUDIO TAB ---
        if (ImGui::BeginTabItem(tr(s, "Audio", "Audio"))) {
            if (ImGui::SliderInt(tr(s, "Master volume", "Volumen general"), &s.master_volume, 0, 100, "%d%%")) audio_dirty = config_dirty = true;
            if (ImGui::Checkbox(tr(s, "Mute", "Silenciar"), &s.muted)) audio_dirty = config_dirty = true;
            ImGui::SameLine();
            if (ImGui::Checkbox(tr(s, "Mute when unfocused", "Silenciar en segundo plano"), &s.mute_unfocused)) audio_dirty = config_dirty = true;

            ImGui::Separator();
            if (ImGui::SliderInt(tr(s, "Music / BGM (SPU2 Core 1)", "Música / BGM (SPU2 Core 1)"), &s.bgm_volume, 0, 100, "%d%%")) audio_dirty = config_dirty = true;
            if (ImGui::SliderInt(tr(s, "Sound effects (SPU2 Core 0)", "Efectos / SFX (SPU2 Core 0)"), &s.sfx_volume, 0, 100, "%d%%")) audio_dirty = config_dirty = true;
            if (ImGui::SliderInt(tr(s, "Movies / FMV (SPU2 ADMA)", "Cinemáticas / FMV (SPU2 ADMA)"), &s.fmv_volume, 0, 100, "%d%%")) audio_dirty = config_dirty = true;
            if (ImGui::Checkbox(tr(s, "SPU2 Reverb", "Reverberación SPU2"), &s.reverb)) audio_dirty = config_dirty = true;
            if (s.reverb) {
                if (ImGui::SliderInt(tr(s, "Reverb level", "Nivel de reverberación"), &s.reverb_volume, 0, 100, "%d%%")) audio_dirty = config_dirty = true;
            }
            ImGui::Separator();
            if (ImGui::Checkbox(tr(s, "Audio time-stretch", "Estiramiento temporal de audio"), &s.audio_stretch)) audio_dirty = config_dirty = true;
            if (ImGui::Checkbox(tr(s, "Quick-action beeps", "Pitidos de guardado rápido"), &s.menu_beeps)) audio_dirty = config_dirty = true;

            const char *cur_dev = s.audio_device.empty() ? tr(s, "System default", "Predeterminado del sistema") : s.audio_device.c_str();
            if (ImGui::BeginCombo(tr(s, "Output device", "Dispositivo de salida"), cur_dev)) {
                const bool is_def = s.audio_device.empty();
                if (ImGui::Selectable(tr(s, "System default", "Predeterminado del sistema"), is_def)) {
                    s.audio_device.clear();
                    config_dirty = true;
                    if (cb.on_audio_device_changed) cb.on_audio_device_changed(s.audio_device);
                }
                for (const std::string &dev : s.audio_devices) {
                    const bool sel = (s.audio_device == dev);
                    if (ImGui::Selectable(dev.c_str(), sel)) {
                        s.audio_device = dev;
                        config_dirty = true;
                        if (cb.on_audio_device_changed) cb.on_audio_device_changed(s.audio_device);
                    }
                }
                ImGui::EndCombo();
            }
            ImGui::EndTabItem();
        }

        // --- CONTROLS TAB ---
        if (ImGui::BeginTabItem(tr(s, "Controls", "Controles"))) {
            if (!key_note.empty()) ImGui::TextColored(ImVec4(0.95f, 0.80f, 0.38f, 1.0f), "%s", key_note.c_str());
            if (ImGui::BeginChild("##oe_keys_list", ImVec2(0, -42.0f), true)) {
                for (int i = 0; i < static_cast<int>(key_rows.size()); ++i) {
                    ImGui::PushID(i);
                    const bool cap = (capturing_row == i);
                    ImGui::Text("%-20s", key_rows[i].label.c_str());
                    ImGui::SameLine(220.0f);
                    const char *btn = cap ? tr(s, "Press a key...", "Pulsa una tecla...") : key_rows[i].keys.c_str();
                    if (ImGui::Button(btn, ImVec2(280.0f, 0.0f)) && on_rebind_row) on_rebind_row(i);
                    ImGui::PopID();
                }
            }
            ImGui::EndChild();
            if (ImGui::Button(tr(s, "Restore default keys", "Restaurar teclas por defecto")) && on_reset_keys) on_reset_keys();
            ImGui::EndTabItem();
        }

        // --- SYSTEM TAB ---
        if (ImGui::BeginTabItem(tr(s, "System", "Sistema"))) {
            const char *langs[] = {"English", "Español"};
            int lang_idx = s.language == "es" ? 1 : 0;
            if (ImGui::Combo(tr(s, "Language", "Idioma"), &lang_idx, langs, 2)) {
                s.language = (lang_idx == 1) ? "es" : "en";
                config_dirty = true;
            }
            ImGui::Separator();
            if (ImGui::Button(tr(s, "Resume Game (F1)", "Reanudar juego (F1)"), ImVec2(220, 32)) && cb.on_resume) cb.on_resume();
            if (ImGui::Button(tr(s, "Quick Save (F5)", "Guardado rápido (F5)"), ImVec2(220, 32)) && cb.on_quick_save) cb.on_quick_save();
            ImGui::SameLine();
            if (ImGui::Button(tr(s, "Quick Load (F8)", "Carga rápida (F8)"), ImVec2(220, 32)) && cb.on_quick_load) cb.on_quick_load();
            ImGui::Separator();
            if (!quit_confirm_) {
                if (ImGui::Button(tr(s, "Quit Game", "Salir del juego"), ImVec2(220, 32))) quit_confirm_ = true;
            } else {
                ImGui::TextColored(ImVec4(1.0f, 0.45f, 0.40f, 1.0f), "%s", tr(s, "Confirm quit?", "¿Seguro que quieres salir?"));
                if (ImGui::Button(tr(s, "Yes, Quit", "Sí, salir"), ImVec2(140, 30)) && cb.on_quit) cb.on_quit();
                ImGui::SameLine();
                if (ImGui::Button(tr(s, "Cancel", "Cancelar"), ImVec2(140, 30))) quit_confirm_ = false;
            }
            ImGui::EndTabItem();
        }
        ImGui::EndTabBar();
    }

    ImGui::End();

    if (video_dirty && cb.on_video_changed) cb.on_video_changed(s);
    if (audio_dirty && cb.on_audio_changed) cb.on_audio_changed(s);
    if (config_dirty && cb.on_save_config) cb.on_save_config(s);
}

void IngameImGui::render_wgpu(void *wgpu_render_pass, std::uint32_t fb_w, std::uint32_t fb_h,
                              bool menu_open, RuntimeSettings &settings, const SettingsCallbacks &cb,
                              const std::vector<KeyRow> &key_rows, int capturing_row, const std::string &key_note,
                              const std::function<void(int)> &on_rebind_row, const std::function<void()> &on_reset_keys) {
    if (!initialized_ || !using_wgpu_ || (!menu_open && !settings.osd)) return;
    ImGui_ImplSDL2_NewFrame();
    ImGui::NewFrame();
    build_ui(menu_open, settings, cb, key_rows, capturing_row, key_note, on_rebind_row, on_reset_keys);
    ImGui::Render();
    wgpu24::render_draw_data(ImGui::GetDrawData(), wgpu_render_pass, fb_w, fb_h);
}

void IngameImGui::render_sdl(SDL_Renderer *renderer, bool menu_open, RuntimeSettings &settings, const SettingsCallbacks &cb,
                             const std::vector<KeyRow> &key_rows, int capturing_row, const std::string &key_note,
                             const std::function<void(int)> &on_rebind_row, const std::function<void()> &on_reset_keys) {
    if (!initialized_ || using_wgpu_ || (!menu_open && !settings.osd)) return;
    ImGui_ImplSDLRenderer2_NewFrame();
    ImGui_ImplSDL2_NewFrame();
    ImGui::NewFrame();
    build_ui(menu_open, settings, cb, key_rows, capturing_row, key_note, on_rebind_row, on_reset_keys);
    ImGui::Render();
    ImGui_ImplSDLRenderer2_RenderDrawData(ImGui::GetDrawData(), renderer);
}

}  // namespace ps2ui
