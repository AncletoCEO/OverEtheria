#include "app.hpp"

#include <cctype>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <system_error>

#ifdef _WIN32
#include <windows.h>
#include <commdlg.h>
#include <shellapi.h>
#else
#include <spawn.h>
#include <signal.h>
#include <sys/wait.h>
#include <unistd.h>
#include <fcntl.h>
extern char **environ;
#endif

namespace fs = std::filesystem;

namespace oe {
namespace {

#ifdef _WIN32
std::wstring wide(const std::string &utf8);
std::string narrow(const std::wstring &w);
#endif

std::string exe_dir() {
    const std::string path = exe_path();
    return path.empty() ? "." : fs::path(path).parent_path().string();
}

bool writable(const fs::path &dir) {
    std::error_code ec;
    fs::create_directories(dir, ec);
    const fs::path probe = dir / ".write-test";
    std::ofstream out(probe);
    if (!out) return false;
    out.close();
    fs::remove(probe, ec);
    return true;
}

std::string find_repo() {
    fs::path dir = exe_dir();
    for (int i = 0; i < 5; ++i) {
        if (fs::exists(dir / "scripts" / "prepare-game.ps1")) return dir.string();
        if (!dir.has_parent_path() || dir.parent_path() == dir) break;
        dir = dir.parent_path();
    }
    return exe_dir();
}

std::uint32_t le32(const std::uint8_t *p) {
    return static_cast<std::uint32_t>(p[0]) | (static_cast<std::uint32_t>(p[1]) << 8) |
           (static_cast<std::uint32_t>(p[2]) << 16) | (static_cast<std::uint32_t>(p[3]) << 24);
}

#ifdef _WIN32
std::wstring wide(const std::string &utf8) {
    if (utf8.empty()) return {};
    const int n = MultiByteToWideChar(CP_UTF8, 0, utf8.c_str(), -1, nullptr, 0);
    std::wstring out(static_cast<std::size_t>(n ? n - 1 : 0), L'\0');
    if (n > 1) MultiByteToWideChar(CP_UTF8, 0, utf8.c_str(), -1, out.data(), n);
    return out;
}

std::string narrow(const std::wstring &w) {
    if (w.empty()) return {};
    const int n = WideCharToMultiByte(CP_UTF8, 0, w.c_str(), -1, nullptr, 0, nullptr, nullptr);
    std::string out(static_cast<std::size_t>(n ? n - 1 : 0), '\0');
    if (n > 1) WideCharToMultiByte(CP_UTF8, 0, w.c_str(), -1, out.data(), n, nullptr, nullptr);
    return out;
}

std::wstring quote(const std::string &path) { return L"\"" + wide(path) + L"\""; }

std::ifstream open_file(const std::string &path) { return std::ifstream(fs::path(wide(path)), std::ios::binary); }

PROCESS_INFORMATION g_game{};
PROCESS_INFORMATION g_prepare{};
PROCESS_INFORMATION g_hd_pack{};
PROCESS_INFORMATION g_hd_tex_pack{};
#else
std::ifstream open_file(const std::string &path) { return std::ifstream(path, std::ios::binary); }
#endif

#ifndef _WIN32
pid_t g_game_pid = -1;
pid_t g_prepare_pid = -1;
bool g_prepare_done = false;
int g_prepare_status = 0;
pid_t g_hd_pack_pid = -1;
bool g_hd_pack_done = false;
int g_hd_pack_status = 0;
pid_t g_hd_tex_pack_pid = -1;
bool g_hd_tex_pack_done = false;
int g_hd_tex_pack_status = 0;
#endif

bool tool_in_path(const char *name) {
    const char *path_env = std::getenv("PATH");
    if (!path_env || !*path_env) return false;
#ifdef _WIN32
    constexpr char sep = ';';
    const std::string exe = std::string(name) + ".exe";
#else
    constexpr char sep = ':';
    const std::string exe = name;
#endif
    const std::string all = path_env;
    std::size_t start = 0;
    while (start <= all.size()) {
        const std::size_t end = all.find(sep, start);
        const std::string dir = all.substr(start, end == std::string::npos ? std::string::npos : end - start);
        if (!dir.empty()) {
            std::error_code ec;
            if (fs::is_regular_file(fs::path(dir) / exe, ec) && !ec) return true;
        }
        if (end == std::string::npos) break;
        start = end + 1;
    }
    return false;
}

}  // namespace

std::string exe_path() {
#ifdef _WIN32
    wchar_t buffer[32768];
    const DWORD n = GetModuleFileNameW(nullptr, buffer, 32768);
    if (!n) return {};
    return narrow(fs::path(std::wstring(buffer, n)).wstring());
#else
    std::error_code ec;
    const fs::path p = fs::read_symlink("/proc/self/exe", ec);
    return ec ? std::string() : p.string();
#endif
}

std::string data_dir() {
    static const std::string dir = [] {
        const fs::path portable = fs::path(exe_dir()) / "data";
        if (writable(portable)) return portable.string();
        if (const char *appdata = std::getenv("APPDATA")) {
            const fs::path p = fs::path(appdata) / "OverEtheria";
            if (writable(p)) return p.string();
        }
        const fs::path home = fs::path(std::getenv("HOME") ? std::getenv("HOME") : ".");
        const fs::path p = home / ".local" / "share" / "OverEtheria";
        writable(p);
        return p.string();
    }();
    return dir;
}

std::string config_path() { return (fs::path(data_dir()) / "launcher.ini").string(); }
std::string default_memcard() { return (fs::path(data_dir()) / "memcard.ps2").string(); }
std::string default_assets() { return (fs::path(data_dir()) / "game" / "disc").string(); }
bool assets_ready(const Config &c) {
    std::error_code ec;
    return !c.assets.empty() && fs::exists(fs::path(c.assets) / ".extracted", ec);
}
std::string quick_dir() { return (fs::path(data_dir()) / "quick").string(); }
std::string game_id(const Config &c) { return c.serial == "SLPM_660.33" ? "oz" : "sword"; }
std::string elf_name(const Config &c) { return c.serial == "SLPM_660.33" ? "SLPM_660.33" : "SLES_537.68"; }
std::string game_exe(const Config &c) {
#ifdef _WIN32
    return (fs::path(c.game) / "build" / ("native-" + game_id(c)) / "ps2run.exe").string();
#else
    return (fs::path(c.game) / "build" / ("native-" + game_id(c)) / "ps2run").string();
#endif
}
std::string game_elf(const Config &c) {
    return (fs::path(c.game) / "games" / game_id(c) / "disc" / elf_name(c)).string();
}

std::string game_log(const Config &c) {
    // The runtime writes its own log under games/<id>/logs: the newest one is this run's.
    std::error_code ec;
    const fs::path dir = fs::path(c.game) / "games" / game_id(c) / "logs";
    fs::path newest;
    fs::file_time_type newest_time{};
    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code file_error;
        if (!it->is_regular_file(file_error) || file_error) continue;
        const auto time = fs::last_write_time(*it, file_error);
        if (file_error) continue;
        if (newest.empty() || time > newest_time) {
            newest = *it;
            newest_time = time;
        }
    }
    return newest.empty() ? "" : newest.string();
}

std::string default_hd_movies_dir() { return (fs::path(data_dir()) / "hd-movies").string(); }
std::string default_hd_textures_dir() { return (fs::path(data_dir()) / "hd-textures").string(); }

int count_hd_textures() {
    std::error_code ec;
    const fs::path dir = default_hd_textures_dir();
    if (!fs::is_directory(dir, ec) || ec) return 0;
    int count = 0;
    for (fs::directory_iterator it(dir, ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code file_ec;
        if (!it->is_regular_file(file_ec) || file_ec) continue;
        std::string ext = it->path().extension().string();
        for (char &ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        if (ext != ".png") continue;
        const std::string stem = it->path().stem().string();
        if (stem.size() < 16) continue;
        bool hex = true;
        for (int i = 0; i < 16; ++i) {
            const char ch = stem[static_cast<std::size_t>(i)];
            const bool ok = (ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f') || (ch >= 'A' && ch <= 'F');
            if (!ok) {
                hex = false;
                break;
            }
        }
        if (hex) ++count;
    }
    return count;
}

int count_hd_movies() {
    std::error_code ec;
    const fs::path movie_dir = fs::path(default_hd_movies_dir()) / "MOVIE";
    if (!fs::is_directory(movie_dir, ec) || ec) return 0;
    int count = 0;
    for (fs::recursive_directory_iterator it(movie_dir, ec), end; !ec && it != end; it.increment(ec)) {
        std::error_code file_ec;
        if (!it->is_regular_file(file_ec) || file_ec) continue;
        std::string ext = it->path().extension().string();
        for (char &ch : ext) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
        if (ext == ".mp4" || ext == ".mkv" || ext == ".webm") ++count;
    }
    return count;
}

void apply_environment(const Config &c) {
    const char *look = c.filter == "integer" ? "0" : (c.filter == "bilinear" ? "2" : "5");
    const char *upscale2d = c.upscale2d ? "1" : "0";
    const char *fmv_mode = (c.fmv_mode == "realtime" || c.fmv_mode == "hd") ? c.fmv_mode.c_str() : "none";
    const std::string hd_dir = c.fmv_mode == "hd" ? default_hd_movies_dir() : std::string();
    const char *hd_textures = c.hd_textures ? "1" : "0";
    const std::string hd_textures_dir = c.hd_textures ? default_hd_textures_dir() : std::string();
#ifdef _WIN32
    SetEnvironmentVariableW(L"PS2_SCALE", wide(std::to_string(c.scale)).c_str());
    SetEnvironmentVariableW(L"PS2_LOOK", wide(look).c_str());
    SetEnvironmentVariableW(L"PS2_UPSCALE2D", wide(upscale2d).c_str());
    SetEnvironmentVariableW(L"PS2_FMV_MODE", wide(fmv_mode).c_str());
    if (!hd_dir.empty()) SetEnvironmentVariableW(L"PS2_HD_MOVIES_DIR", wide(hd_dir).c_str());
    else SetEnvironmentVariableW(L"PS2_HD_MOVIES_DIR", nullptr);
    SetEnvironmentVariableW(L"PS2_HD_TEXTURES", wide(hd_textures).c_str());
    if (!hd_textures_dir.empty()) SetEnvironmentVariableW(L"PS2_HD_TEXTURES_DIR", wide(hd_textures_dir).c_str());
    else SetEnvironmentVariableW(L"PS2_HD_TEXTURES_DIR", nullptr);
#else
    setenv("PS2_SCALE", std::to_string(c.scale).c_str(), 1);
    setenv("PS2_LOOK", look, 1);
    setenv("PS2_UPSCALE2D", upscale2d, 1);
    setenv("PS2_FMV_MODE", fmv_mode, 1);
    if (!hd_dir.empty()) setenv("PS2_HD_MOVIES_DIR", hd_dir.c_str(), 1);
    else unsetenv("PS2_HD_MOVIES_DIR");
    setenv("PS2_HD_TEXTURES", hd_textures, 1);
    if (!hd_textures_dir.empty()) setenv("PS2_HD_TEXTURES_DIR", hd_textures_dir.c_str(), 1);
    else unsetenv("PS2_HD_TEXTURES_DIR");
#endif
}

IsoCheck check_iso(const std::string &path) {
    IsoCheck check;
    std::error_code ec;
    if (!fs::exists(path, ec)) {
        check.message = i18n::tr(i18n::Key::IsoNotFound);
        return check;
    }
    const auto size = fs::file_size(path, ec);
    if (ec || size < 1u << 20) {
        check.message = i18n::tr(i18n::Key::IsoTooSmall);
        return check;
    }
    std::ifstream in = open_file(path);
    if (!in) {
        check.message = i18n::tr(i18n::Key::IsoCannotOpen);
        return check;
    }
    std::uint8_t pvd[2048] = {};
    in.seekg(16 * 2048);
    in.read(reinterpret_cast<char *>(pvd), sizeof pvd);
    if (!in || std::memcmp(pvd + 1, "CD001", 5) != 0) {
        check.message = i18n::tr(i18n::Key::IsoNotIso9660);
        return check;
    }
    const std::uint8_t *root = pvd + 156;
    const std::uint32_t extent = le32(root + 2);
    const std::uint32_t length = le32(root + 10);
    std::vector<std::uint8_t> dir(std::min<std::uint32_t>(length, 1u << 20));
    in.clear();
    in.seekg(static_cast<std::streamoff>(extent) * 2048);
    in.read(reinterpret_cast<char *>(dir.data()), static_cast<std::streamsize>(dir.size()));
    if (!in) {
        check.message = i18n::tr(i18n::Key::IsoCannotReadRoot);
        return check;
    }
    for (std::size_t at = 0; at < dir.size();) {
        const std::uint8_t len = dir[at];
        if (!len || at + len > dir.size()) break;
        const std::uint8_t name_len = dir[at + 32];
        const std::string name(reinterpret_cast<const char *>(dir.data() + at + 33), name_len);
        if (name.rfind("SYSTEM.CNF", 0) == 0) {
            const std::uint32_t file_extent = le32(dir.data() + at + 2);
            const std::uint32_t file_size = le32(dir.data() + at + 10);
            std::string cnf(std::min<std::uint32_t>(file_size, 4096), '\0');
            in.clear();
            in.seekg(static_cast<std::streamoff>(file_extent) * 2048);
            in.read(cnf.data(), static_cast<std::streamsize>(cnf.size()));
            if (!in) {
                check.message = i18n::tr(i18n::Key::IsoCannotReadCnf);
                return check;
            }
            if (cnf.find("SLES_537.68") != std::string::npos || cnf.find("SLPM_660.33") != std::string::npos) {
                check.ok = true;
                check.serial = cnf.find("SLPM_660.33") != std::string::npos ? "SLPM_660.33" : "SLES_537.68";
                check.message = i18n::tr(check.serial == "SLPM_660.33" ? i18n::Key::IsoRecognizedJp
                                                                       : i18n::Key::IsoRecognizedPal);
            } else {
                check.message = i18n::tr(i18n::Key::IsoOtherGame);
            }
            return check;
        }
        at += len;
    }
    check.message = i18n::tr(i18n::Key::IsoNoCnf);
    return check;
}

bool game_built(const Config &c) {
    std::error_code ec;
    return fs::exists(game_exe(c), ec) && fs::exists(game_elf(c), ec);
}

bool prepare_game(const Config &c, const std::string &log_path) {
    const fs::path repo = find_repo();
#ifdef _WIN32
    const fs::path script = repo / "scripts" / "prepare-game.ps1";
    if (!fs::exists(script)) return false;
    // The script writes its own log (the launcher only reads it): a GUI parent has no console to pass on.
    const std::string inner = "-NoProfile -ExecutionPolicy Bypass -File \"" + script.string() + "\" -Iso \"" + c.iso +
                              "\" -Game \"" + c.game + "\" -GameId \"" + game_id(c) + "\" -Data \"" + data_dir() +
                              "\" -Log \"" + log_path + "\"";
    const std::wstring cmd = L"powershell " + wide(inner);
    STARTUPINFOW si{};
    si.cb = sizeof si;
    PROCESS_INFORMATION pi{};
    if (!CreateProcessW(nullptr, const_cast<wchar_t *>(cmd.c_str()), nullptr, nullptr, FALSE, CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi))
        return false;
    CloseHandle(pi.hThread);
    if (g_prepare.hProcess) CloseHandle(g_prepare.hProcess);
    g_prepare = pi;
    return true;
#else
    const fs::path script = repo / "scripts" / "prepare-game.sh";
    if (!fs::exists(script)) return false;
    // Same arguments as the Windows path: the AppImage mount is read-only, so the data
    // folder (content, log, cloned runtime) must be the writable one of the user.
    std::vector<std::string> args = {"bash", script.string(), "--iso", c.iso, "--game", c.game,
                                     "--game-id", game_id(c), "--data", data_dir(), "--log", log_path};
    std::vector<char *> argv;
    for (auto &a : args) argv.push_back(a.data());
    argv.push_back(nullptr);
    const pid_t pid = fork();
    if (pid == 0) {
        execvp(argv[0], argv.data());
        _exit(127);
    }
    if (pid < 0) return false;
    g_prepare_pid = pid;
    g_prepare_done = false;
    return true;
#endif
}

bool prepare_running() {
#ifdef _WIN32
    return g_prepare.hProcess && WaitForSingleObject(g_prepare.hProcess, 0) == WAIT_TIMEOUT;
#else
    if (g_prepare_done || g_prepare_pid < 0) return false;
    int status = 0;
    const pid_t got = waitpid(g_prepare_pid, &status, WNOHANG);
    if (got == 0) return true;
    if (got == g_prepare_pid) {
        g_prepare_status = status;
        g_prepare_done = true;
        g_prepare_pid = -1;
    }
    return false;
#endif
}

int prepare_wait() {
#ifdef _WIN32
    if (!g_prepare.hProcess) return -1;
    WaitForSingleObject(g_prepare.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(g_prepare.hProcess, &code);
    CloseHandle(g_prepare.hProcess);
    g_prepare.hProcess = nullptr;
    return static_cast<int>(code);
#else
    if (!g_prepare_done && g_prepare_pid > 0) {
        int status = 0;
        if (waitpid(g_prepare_pid, &status, 0) == g_prepare_pid) {
            g_prepare_status = status;
            g_prepare_done = true;
        }
        g_prepare_pid = -1;
    }
    if (!g_prepare_done) return -1;
    if (WIFEXITED(g_prepare_status)) return WEXITSTATUS(g_prepare_status);
    if (WIFSIGNALED(g_prepare_status)) return 128 + WTERMSIG(g_prepare_status);
    return 1;
#endif
}

bool hd_ffmpeg_available() { return tool_in_path("ffmpeg"); }

bool hd_span_available() {
    if (const char *env = std::getenv("SPAN_NCNN_VULKAN"); env && *env) {
        std::error_code ec;
        if (fs::is_regular_file(fs::path(env), ec)) return true;
    }
    return tool_in_path("span-ncnn-vulkan");
}

bool start_hd_pack(const Config &c, const std::string &log_path) {
    const fs::path script = fs::path(find_repo()) / "scripts" / "upscale-fmv.py";
    if (!fs::exists(script) || c.assets.empty()) return false;
    const std::string out_dir = default_hd_movies_dir();
    std::error_code ec;
    fs::create_directories(out_dir, ec);
    const fs::path log_parent = fs::path(log_path).parent_path();
    if (!log_parent.empty()) fs::create_directories(log_parent, ec);
#ifdef _WIN32
    SECURITY_ATTRIBUTES inherit{sizeof inherit, nullptr, TRUE};
    HANDLE log = CreateFileW(wide(log_path).c_str(), GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &inherit,
                             CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    const std::string inner = "python \"" + script.string() + "\" --disc \"" + c.assets +
                              "\" --scale 2 --hw auto --filter anime --crf 16 --resume --out \"" + out_dir + "\"";
    std::wstring cmd = wide(inner);
    STARTUPINFOW si{};
    si.cb = sizeof si;
    if (log != INVALID_HANDLE_VALUE) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdOutput = log;
        si.hStdError = log;
        si.hStdInput = nullptr;
    }
    PROCESS_INFORMATION pi{};
    const BOOL ok = CreateProcessW(nullptr, cmd.data(), nullptr, nullptr, log != INVALID_HANDLE_VALUE,
                                   CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi);
    if (log != INVALID_HANDLE_VALUE) CloseHandle(log);
    if (!ok) return false;
    CloseHandle(pi.hThread);
    if (g_hd_pack.hProcess) CloseHandle(g_hd_pack.hProcess);
    g_hd_pack = pi;
    return true;
#else
    std::vector<std::string> args = {"python3", script.string(), "--disc", c.assets,
                                     "--scale", "2", "--hw", "auto", "--filter", "anime",
                                     "--crf", "16", "--resume", "--out", out_dir};
    std::vector<char *> argv;
    for (auto &a : args) argv.push_back(a.data());
    argv.push_back(nullptr);
    const pid_t pid = fork();
    if (pid == 0) {
        const int fd = open(log_path.c_str(), O_CREAT | O_WRONLY | O_TRUNC, 0644);
        if (fd >= 0) {
            dup2(fd, STDOUT_FILENO);
            dup2(fd, STDERR_FILENO);
            if (fd > STDERR_FILENO) close(fd);
        }
        execvp(argv[0], argv.data());
        _exit(127);
    }
    if (pid < 0) return false;
    g_hd_pack_pid = pid;
    g_hd_pack_done = false;
    return true;
#endif
}

bool hd_pack_running() {
#ifdef _WIN32
    return g_hd_pack.hProcess && WaitForSingleObject(g_hd_pack.hProcess, 0) == WAIT_TIMEOUT;
#else
    if (g_hd_pack_done || g_hd_pack_pid < 0) return false;
    int status = 0;
    const pid_t got = waitpid(g_hd_pack_pid, &status, WNOHANG);
    if (got == 0) return true;
    if (got == g_hd_pack_pid) {
        g_hd_pack_status = status;
        g_hd_pack_done = true;
        g_hd_pack_pid = -1;
    }
    return false;
#endif
}

int hd_pack_wait() {
#ifdef _WIN32
    if (!g_hd_pack.hProcess) return -1;
    WaitForSingleObject(g_hd_pack.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(g_hd_pack.hProcess, &code);
    CloseHandle(g_hd_pack.hProcess);
    g_hd_pack.hProcess = nullptr;
    return static_cast<int>(code);
#else
    if (!g_hd_pack_done && g_hd_pack_pid > 0) {
        int status = 0;
        if (waitpid(g_hd_pack_pid, &status, 0) == g_hd_pack_pid) {
            g_hd_pack_status = status;
            g_hd_pack_done = true;
        }
        g_hd_pack_pid = -1;
    }
    if (!g_hd_pack_done) return -1;
    if (WIFEXITED(g_hd_pack_status)) return WEXITSTATUS(g_hd_pack_status);
    if (WIFSIGNALED(g_hd_pack_status)) return 128 + WTERMSIG(g_hd_pack_status);
    return 1;
#endif
}

void stop_hd_pack() {
#ifdef _WIN32
    if (g_hd_pack.hProcess) {
        TerminateProcess(g_hd_pack.hProcess, 1);
        WaitForSingleObject(g_hd_pack.hProcess, 500);
        CloseHandle(g_hd_pack.hProcess);
        g_hd_pack.hProcess = nullptr;
    }
#else
    if (g_hd_pack_pid > 0) {
        kill(g_hd_pack_pid, SIGTERM);
        int status = 0;
        waitpid(g_hd_pack_pid, &status, 0);
        g_hd_pack_status = status;
        g_hd_pack_pid = -1;
        g_hd_pack_done = true;
    }
#endif
}

bool start_hd_tex_pack(const Config &c, const std::string &log_path) {
    const fs::path script = fs::path(find_repo()) / "scripts" / "upscale-textures.py";
    if (!fs::exists(script) || c.assets.empty()) return false;
    const std::string out_dir = default_hd_textures_dir();
    std::error_code ec;
    fs::create_directories(out_dir, ec);
    const fs::path log_parent = fs::path(log_path).parent_path();
    if (!log_parent.empty()) fs::create_directories(log_parent, ec);
#ifdef _WIN32
    SECURITY_ATTRIBUTES inherit{sizeof inherit, nullptr, TRUE};
    HANDLE log = CreateFileW(wide(log_path).c_str(), GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, &inherit,
                             CREATE_ALWAYS, FILE_ATTRIBUTE_NORMAL, nullptr);
    const std::string inner = "python \"" + script.string() + "\" --disc \"" + c.assets +
                              "\" --resume --out \"" + out_dir + "\"";
    std::wstring cmd = wide(inner);
    STARTUPINFOW si{};
    si.cb = sizeof si;
    if (log != INVALID_HANDLE_VALUE) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdOutput = log;
        si.hStdError = log;
        si.hStdInput = nullptr;
    }
    PROCESS_INFORMATION pi{};
    const BOOL ok = CreateProcessW(nullptr, cmd.data(), nullptr, nullptr, log != INVALID_HANDLE_VALUE,
                                   CREATE_NO_WINDOW, nullptr, nullptr, &si, &pi);
    if (log != INVALID_HANDLE_VALUE) CloseHandle(log);
    if (!ok) return false;
    CloseHandle(pi.hThread);
    if (g_hd_tex_pack.hProcess) CloseHandle(g_hd_tex_pack.hProcess);
    g_hd_tex_pack = pi;
    return true;
#else
    std::vector<std::string> args = {"python3", script.string(), "--disc", c.assets,
                                     "--resume", "--out", out_dir};
    std::vector<char *> argv;
    for (auto &a : args) argv.push_back(a.data());
    argv.push_back(nullptr);
    const pid_t pid = fork();
    if (pid == 0) {
        const int fd = open(log_path.c_str(), O_CREAT | O_WRONLY | O_TRUNC, 0644);
        if (fd >= 0) {
            dup2(fd, STDOUT_FILENO);
            dup2(fd, STDERR_FILENO);
            if (fd > STDERR_FILENO) close(fd);
        }
        execvp(argv[0], argv.data());
        _exit(127);
    }
    if (pid < 0) return false;
    g_hd_tex_pack_pid = pid;
    g_hd_tex_pack_done = false;
    return true;
#endif
}

bool hd_tex_pack_running() {
#ifdef _WIN32
    return g_hd_tex_pack.hProcess && WaitForSingleObject(g_hd_tex_pack.hProcess, 0) == WAIT_TIMEOUT;
#else
    if (g_hd_tex_pack_done || g_hd_tex_pack_pid < 0) return false;
    int status = 0;
    const pid_t got = waitpid(g_hd_tex_pack_pid, &status, WNOHANG);
    if (got == 0) return true;
    if (got == g_hd_tex_pack_pid) {
        g_hd_tex_pack_status = status;
        g_hd_tex_pack_done = true;
        g_hd_tex_pack_pid = -1;
    }
    return false;
#endif
}

int hd_tex_pack_wait() {
#ifdef _WIN32
    if (!g_hd_tex_pack.hProcess) return -1;
    WaitForSingleObject(g_hd_tex_pack.hProcess, INFINITE);
    DWORD code = 1;
    GetExitCodeProcess(g_hd_tex_pack.hProcess, &code);
    CloseHandle(g_hd_tex_pack.hProcess);
    g_hd_tex_pack.hProcess = nullptr;
    return static_cast<int>(code);
#else
    if (!g_hd_tex_pack_done && g_hd_tex_pack_pid > 0) {
        int status = 0;
        if (waitpid(g_hd_tex_pack_pid, &status, 0) == g_hd_tex_pack_pid) {
            g_hd_tex_pack_status = status;
            g_hd_tex_pack_done = true;
        }
        g_hd_tex_pack_pid = -1;
    }
    if (!g_hd_tex_pack_done) return -1;
    if (WIFEXITED(g_hd_tex_pack_status)) return WEXITSTATUS(g_hd_tex_pack_status);
    if (WIFSIGNALED(g_hd_tex_pack_status)) return 128 + WTERMSIG(g_hd_tex_pack_status);
    return 1;
#endif
}

void stop_hd_tex_pack() {
#ifdef _WIN32
    if (g_hd_tex_pack.hProcess) {
        TerminateProcess(g_hd_tex_pack.hProcess, 1);
        WaitForSingleObject(g_hd_tex_pack.hProcess, 500);
        CloseHandle(g_hd_tex_pack.hProcess);
        g_hd_tex_pack.hProcess = nullptr;
    }
#else
    if (g_hd_tex_pack_pid > 0) {
        kill(g_hd_tex_pack_pid, SIGTERM);
        int status = 0;
        waitpid(g_hd_tex_pack_pid, &status, 0);
        g_hd_tex_pack_status = status;
        g_hd_tex_pack_pid = -1;
        g_hd_tex_pack_done = true;
    }
#endif
}

namespace {

std::uint32_t rotr32(std::uint32_t x, unsigned n) { return (x >> n) | (x << (32u - n)); }

struct Sha256 {
    std::uint32_t h[8] = {
        0x6a09e667u, 0xbb67ae85u, 0x3c6ef372u, 0xa54ff53au,
        0x510e527fu, 0x9b05688cu, 0x1f83d9abu, 0x5be0cd19u,
    };
    std::uint8_t buf[64] = {};
    std::size_t buf_len = 0;
    std::uint64_t total_bits = 0;

    void transform(const std::uint8_t block[64]) {
        static constexpr std::uint32_t k[64] = {
            0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
            0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
            0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu, 0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
            0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
            0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
            0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
            0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
            0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u, 0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u,
        };
        std::uint32_t w[64];
        for (int i = 0; i < 16; ++i) {
            w[i] = (static_cast<std::uint32_t>(block[i * 4]) << 24) |
                   (static_cast<std::uint32_t>(block[i * 4 + 1]) << 16) |
                   (static_cast<std::uint32_t>(block[i * 4 + 2]) << 8) |
                   static_cast<std::uint32_t>(block[i * 4 + 3]);
        }
        for (int i = 16; i < 64; ++i) {
            const std::uint32_t s0 = rotr32(w[i - 15], 7) ^ rotr32(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const std::uint32_t s1 = rotr32(w[i - 2], 17) ^ rotr32(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        std::uint32_t a = h[0], b = h[1], c = h[2], d = h[3], e = h[4], f = h[5], g = h[6], hh = h[7];
        for (int i = 0; i < 64; ++i) {
            const std::uint32_t s1 = rotr32(e, 6) ^ rotr32(e, 11) ^ rotr32(e, 25);
            const std::uint32_t ch = (e & f) ^ ((~e) & g);
            const std::uint32_t t1 = hh + s1 + ch + k[i] + w[i];
            const std::uint32_t s0 = rotr32(a, 2) ^ rotr32(a, 13) ^ rotr32(a, 22);
            const std::uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
            const std::uint32_t t2 = s0 + maj;
            hh = g; g = f; f = e; e = d + t1;
            d = c; c = b; b = a; a = t1 + t2;
        }
        h[0] += a; h[1] += b; h[2] += c; h[3] += d;
        h[4] += e; h[5] += f; h[6] += g; h[7] += hh;
    }

    void update(const std::uint8_t *data, std::size_t len) {
        total_bits += static_cast<std::uint64_t>(len) * 8u;
        while (len > 0) {
            const std::size_t take = std::min(len, 64u - buf_len);
            std::memcpy(buf + buf_len, data, take);
            buf_len += take;
            data += take;
            len -= take;
            if (buf_len == 64) {
                transform(buf);
                buf_len = 0;
            }
        }
    }

    std::string final_hex() {
        buf[buf_len++] = 0x80u;
        if (buf_len > 56) {
            while (buf_len < 64) buf[buf_len++] = 0;
            transform(buf);
            buf_len = 0;
        }
        while (buf_len < 56) buf[buf_len++] = 0;
        for (int i = 0; i < 8; ++i) buf[56 + i] = static_cast<std::uint8_t>((total_bits >> ((7 - i) * 8)) & 0xFFu);
        transform(buf);
        static constexpr char hex[] = "0123456789abcdef";
        std::string out(64, '0');
        for (int i = 0; i < 8; ++i) {
            for (int j = 0; j < 8; ++j) {
                out[static_cast<std::size_t>(i * 8 + j)] = hex[(h[i] >> ((7 - j) * 4)) & 0xFu];
            }
        }
        return out;
    }
};

}  // namespace

std::string sha256_file(const std::string &path) {
    std::ifstream in = open_file(path);
    if (!in) return {};
    Sha256 ctx;
    std::uint8_t chunk[16384];
    while (in) {
        in.read(reinterpret_cast<char *>(chunk), sizeof chunk);
        const std::streamsize got = in.gcount();
        if (got > 0) ctx.update(chunk, static_cast<std::size_t>(got));
    }
    return ctx.final_hex();
}

bool runtime_update_needed(const Config &c, const std::string &patch_path_override) {
    if (!game_built(c)) return false;
    const fs::path patch_path = patch_path_override.empty()
                                    ? (fs::path(find_repo()) / "patches" / "ps2-native-recomp-sword.patch")
                                    : fs::path(patch_path_override);
    std::error_code ec;
    if (!fs::is_regular_file(patch_path, ec) || ec) return false;
    const std::string current = sha256_file(patch_path.string());
    if (current.empty()) return false;
    const fs::path hash_path = fs::path(c.game) / "build" / ("native-" + game_id(c)) / ".patch-hash";
    std::ifstream in = open_file(hash_path.string());
    if (!in) return true;
    std::string stored;
    std::getline(in, stored);
    while (!stored.empty() && std::isspace(static_cast<unsigned char>(stored.back()))) stored.pop_back();
    std::size_t start = 0;
    while (start < stored.size() && std::isspace(static_cast<unsigned char>(stored[start]))) ++start;
    stored.erase(0, start);
    for (char &ch : stored) ch = static_cast<char>(std::tolower(static_cast<unsigned char>(ch)));
    return stored != current;
}

bool spawn_game(const Config &c, std::string &error) {
    if (!game_built(c)) {
        error = i18n::tr(i18n::Key::GameNotBuilt);
        return false;
    }
    apply_environment(c);
    const std::string disc = assets_ready(c) ? c.assets : c.iso;
    std::vector<std::string> args = {
        game_exe(c), game_elf(c),
        "--disc", disc,
        "--memcard", c.memcard,
        "--quick-dir", quick_dir(),
        "--config", config_path(),
        c.fullscreen ? "--fullscreen" : "--window",
        c.ntsc ? "--ntsc" : "--pal",
    };
    if (c.widescreen) args.push_back("--widescreen");
    if (c.hud == "wide") args.push_back("--hud-wide");
#ifdef _WIN32
    std::wstring cmd;
    for (const auto &a : args) cmd += (cmd.empty() ? L"" : L" ") + quote(a);
    // The game's own output goes to <data>/game.log: when it closes on its own, the reason is there.
    SECURITY_ATTRIBUTES inherit{sizeof inherit, nullptr, TRUE};
    const std::wstring log_path = wide((fs::path(data_dir()) / "game.log").string());
    HANDLE log = CreateFileW(log_path.c_str(), FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE, &inherit, OPEN_ALWAYS,
                             FILE_ATTRIBUTE_NORMAL, nullptr);
    STARTUPINFOW si{};
    si.cb = sizeof si;
    if (log != INVALID_HANDLE_VALUE) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdOutput = log;
        si.hStdError = log;
        si.hStdInput = nullptr;
    }
    PROCESS_INFORMATION pi{};
    const BOOL started = CreateProcessW(nullptr, cmd.data(), nullptr, nullptr, log != INVALID_HANDLE_VALUE, 0, nullptr,
                                        nullptr, &si, &pi);
    if (log != INVALID_HANDLE_VALUE) CloseHandle(log);
    if (!started) {
        error = i18n::tr(i18n::Key::GameStartFailed);
        return false;
    }
    CloseHandle(pi.hThread);
    if (g_game.hProcess) CloseHandle(g_game.hProcess);
    g_game = pi;
    return true;
#else
    std::vector<char *> argv;
    for (auto &a : args) argv.push_back(a.data());
    argv.push_back(nullptr);
    const pid_t pid = fork();
    if (pid == 0) {
        std::error_code ec;
        fs::create_directories(data_dir(), ec);
        const std::string log_path = (fs::path(data_dir()) / "game.log").string();
        const int log_fd = open(log_path.c_str(), O_CREAT | O_WRONLY | O_APPEND, 0644);
        if (log_fd >= 0) {
            dup2(log_fd, STDOUT_FILENO);
            dup2(log_fd, STDERR_FILENO);
            if (log_fd > STDERR_FILENO) close(log_fd);
        }
        execv(argv[0], argv.data());
        _exit(127);
    }
    if (pid < 0) {
        error = i18n::tr(i18n::Key::GameStartFailed);
        return false;
    }
    g_game_pid = pid;
    return true;
#endif
}

bool game_running() {
#ifdef _WIN32
    return g_game.hProcess && WaitForSingleObject(g_game.hProcess, 0) == WAIT_TIMEOUT;
#else
    return g_game_pid > 0 && waitpid(g_game_pid, nullptr, WNOHANG) == 0;
#endif
}

void wait_game() {
#ifdef _WIN32
    if (g_game.hProcess) {
        WaitForSingleObject(g_game.hProcess, 0);
        CloseHandle(g_game.hProcess);
        g_game.hProcess = nullptr;
    }
#else
    if (g_game_pid > 0) {
        int status = 0;
        waitpid(g_game_pid, &status, WNOHANG);
        g_game_pid = -1;
    }
#endif
}

void stop_game() {
#ifdef _WIN32
    if (g_game.hProcess) {
        TerminateProcess(g_game.hProcess, 0);
        CloseHandle(g_game.hProcess);
        g_game.hProcess = nullptr;
    }
#else
    if (g_game_pid > 0) {
        kill(g_game_pid, SIGTERM);
        g_game_pid = -1;
    }
#endif
}

std::string pick_file() {
#ifdef _WIN32
    wchar_t name[MAX_PATH] = {};
    // "Label\0pattern\0..." and a final empty entry, as OPENFILENAMEW expects.
    std::wstring filter = wide(i18n::tr(i18n::Key::PickIsoFilter));
    filter += L" (*.iso)";
    filter.push_back(L'\0');
    filter += L"*.iso";
    filter.push_back(L'\0');
    filter += wide(i18n::tr(i18n::Key::PickAllFiles));
    filter.push_back(L'\0');
    filter += L"*.*";
    filter.push_back(L'\0');
    filter.push_back(L'\0');
    const std::wstring title = wide(i18n::tr(i18n::Key::PickIsoTitle));
    OPENFILENAMEW ofn{};
    ofn.lStructSize = sizeof ofn;
    ofn.lpstrFilter = filter.c_str();
    ofn.lpstrFile = name;
    ofn.nMaxFile = MAX_PATH;
    ofn.lpstrTitle = title.c_str();
    ofn.Flags = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
    if (!GetOpenFileNameW(&ofn)) return {};
    return narrow(name);
#else
    return {};
#endif
}

void open_path(const std::string &path) {
#ifdef _WIN32
    ShellExecuteW(nullptr, L"open", wide(path).c_str(), nullptr, nullptr, SW_SHOWNORMAL);
#else
    const std::string cmd = "xdg-open '" + path + "' >/dev/null 2>&1 &";
    std::system(cmd.c_str());
#endif
}

}  // namespace oe
