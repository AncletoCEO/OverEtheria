#include "update.hpp"

#include "app.hpp"

#include <algorithm>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <mutex>
#include <string>
#include <system_error>
#include <thread>
#include <vector>

#ifdef _WIN32
#include <windows.h>
#else
#include <fcntl.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#endif

namespace fs = std::filesystem;

namespace oe {
namespace {

constexpr const char *kApiUrl = "https://api.github.com/repos/AncletoCEO/OverEtheria/releases/latest";
constexpr const char *kReleaseDownloadPrefix = "https://github.com/AncletoCEO/OverEtheria/releases/download/";

struct Shared {
    UpdateStatus status;
    std::string asset_url;
};
std::mutex g_mutex;
Shared g_shared;
std::atomic<bool> g_busy{false};
std::atomic<bool> g_restart{false};

long long process_id() {
#ifdef _WIN32
    return static_cast<long long>(GetCurrentProcessId());
#else
    return static_cast<long long>(getpid());
#endif
}

std::string asset_suffix() {
#if defined(_WIN32)
    return "-windows-x86_64.zip";
#elif defined(__linux__)
    return "-linux-x86_64.AppImage";
#else
    return {};
#endif
}

bool can_apply() {
#if defined(_WIN32)
    return !exe_path().empty();
#elif defined(__linux__)
    const char *appimage = std::getenv("APPIMAGE");
    if (!appimage || !appimage[0]) return false;
    std::error_code ec;
    return fs::is_regular_file(appimage, ec);
#else
    return false;
#endif
}

bool ends_with(const std::string &text, const std::string &suffix) {
    return text.size() >= suffix.size() && text.compare(text.size() - suffix.size(), suffix.size(), suffix) == 0;
}

void set_error(const std::string &detail) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_shared.status.phase = UpdatePhase::Error;
    g_shared.status.error = detail;
    g_shared.status.latest.clear();
    g_shared.asset_url.clear();
}

void set_phase(UpdatePhase phase) {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_shared.status.phase = phase;
}

std::vector<int> version_numbers(std::string version) {
    if (!version.empty() && (version.front() == 'v' || version.front() == 'V')) version.erase(0, 1);
    std::vector<int> out;
    int value = 0;
    bool have = false;
    for (char c : version) {
        if (std::isdigit(static_cast<unsigned char>(c))) {
            value = value * 10 + (c - '0');
            have = true;
        } else if (c == '.' && have) {
            out.push_back(value);
            value = 0;
            have = false;
        } else {
            break;
        }
    }
    if (have) out.push_back(value);
    return out;
}

#ifdef _WIN32
std::wstring wide(const std::string &utf8) {
    if (utf8.empty()) return {};
    const int n = MultiByteToWideChar(CP_UTF8, 0, utf8.c_str(), -1, nullptr, 0);
    std::wstring out(static_cast<std::size_t>(n ? n - 1 : 0), L'\0');
    if (n > 1) MultiByteToWideChar(CP_UTF8, 0, utf8.c_str(), -1, out.data(), n);
    return out;
}

std::wstring quote_arg(const std::wstring &arg) {
    const bool needs_quotes = arg.empty() || arg.find_first_of(L" \t\n\v\"") != std::wstring::npos;
    if (!needs_quotes) return arg;
    std::wstring out = L"\"";
    for (std::size_t i = 0; i < arg.size(); ++i) {
        std::size_t backslashes = 0;
        while (i < arg.size() && arg[i] == L'\\') {
            ++backslashes;
            ++i;
        }
        if (i == arg.size()) {
            out.append(backslashes * 2, L'\\');
        } else if (arg[i] == L'"') {
            out.append(backslashes * 2 + 1, L'\\');
            out.push_back(L'"');
        } else {
            out.append(backslashes, L'\\');
            out.push_back(arg[i]);
        }
    }
    out.push_back(L'"');
    return out;
}
#endif

// Runs a command with no console and no inherited stdio. Returns false when the program
// could not be started (e.g. missing tool); code receives its exit status otherwise.
bool run_process(const std::vector<std::string> &args, int &code, bool detach = false) {
    code = 1;
    if (args.empty()) return false;
#ifdef _WIN32
    std::wstring command;
    for (const auto &arg : args) {
        if (!command.empty()) command.push_back(L' ');
        command += quote_arg(wide(arg));
    }
    std::vector<wchar_t> mutable_command(command.begin(), command.end());
    mutable_command.push_back(L'\0');
    STARTUPINFOW si{};
    si.cb = sizeof si;
    HANDLE null_handle = CreateFileW(L"NUL", GENERIC_READ | GENERIC_WRITE, FILE_SHARE_READ | FILE_SHARE_WRITE, nullptr,
                                     OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    if (null_handle != INVALID_HANDLE_VALUE) {
        si.dwFlags = STARTF_USESTDHANDLES;
        si.hStdInput = si.hStdOutput = si.hStdError = null_handle;
    }
    PROCESS_INFORMATION pi{};
    const BOOL ok = CreateProcessW(nullptr, mutable_command.data(), nullptr, nullptr, TRUE, CREATE_NO_WINDOW, nullptr,
                                    nullptr, &si, &pi);
    if (null_handle != INVALID_HANDLE_VALUE) CloseHandle(null_handle);
    if (!ok) return false;
    CloseHandle(pi.hThread);
    if (detach) {
        CloseHandle(pi.hProcess);
        return true;
    }
    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD exit_code = 1;
    GetExitCodeProcess(pi.hProcess, &exit_code);
    CloseHandle(pi.hProcess);
    code = static_cast<int>(exit_code);
    return true;
#else
    const pid_t pid = fork();
    if (pid < 0) return false;
    if (pid == 0) {
        if (detach) setsid();
        const int devnull = open("/dev/null", O_RDWR);
        if (devnull >= 0) {
            dup2(devnull, STDIN_FILENO);
            dup2(devnull, STDOUT_FILENO);
            dup2(devnull, STDERR_FILENO);
            if (devnull > STDERR_FILENO) close(devnull);
        }
        std::vector<char *> argv;
        for (const auto &arg : args) argv.push_back(const_cast<char *>(arg.c_str()));
        argv.push_back(nullptr);
        execvp(argv[0], argv.data());
        _exit(127);
    }
    if (detach) return true;
    int status = 0;
    if (waitpid(pid, &status, 0) < 0) return true;
    code = WIFEXITED(status) ? WEXITSTATUS(status) : 128 + WTERMSIG(status);
    return true;
#endif
}

bool fetch_to_file(const std::string &url, const std::string &dest, const std::string &user_agent, bool api,
                   std::string &error) {
    int code = 0;
    std::vector<std::string> curl = {"curl", "-fsSL", "--connect-timeout", api ? "10" : "15", "--max-time",
                                     api ? "45" : "600"};
    if (!api) curl.insert(curl.end(), {"--retry", "2"});
    curl.insert(curl.end(), {"-A", user_agent, "-o", dest, url});
    if (run_process(curl, code)) {
        if (code == 0) return true;
        if (code != 127) {
            error = "curl exit " + std::to_string(code);
            return false;
        }
    }
    std::vector<std::string> wget = {"wget", "-q", "--timeout=15"};
    if (!api) wget.push_back("--tries=2");
    wget.insert(wget.end(), {"--user-agent", user_agent, "-O", dest, url});
    if (run_process(wget, code)) {
        if (code == 0) return true;
        error = "wget exit " + std::to_string(code);
        return false;
    }
    error = "curl or wget not found";
    return false;
}

fs::path make_temp_dir(const std::string &tag) {
    std::error_code ec;
    fs::path base = fs::temp_directory_path(ec);
    if (ec) base = fs::current_path(ec);
    const auto ticks = std::chrono::steady_clock::now().time_since_epoch().count();
    const fs::path dir = base / ("OverEtheria-" + tag + "-" + std::to_string(process_id()) + "-" + std::to_string(ticks));
    fs::create_directories(dir, ec);
    return dir;
}

std::string json_string_after(const std::string &json, const std::string &key, std::size_t start = 0,
                              std::size_t *next = nullptr) {
    const std::size_t at = json.find(key, start);
    if (at == std::string::npos) return {};
    std::size_t pos = json.find(':', at + key.size());
    if (pos == std::string::npos) return {};
    ++pos;
    while (pos < json.size() && (json[pos] == ' ' || json[pos] == '\t' || json[pos] == '\n' || json[pos] == '\r')) ++pos;
    if (pos >= json.size() || json[pos] != '"') return {};
    std::string value;
    for (std::size_t i = pos + 1; i < json.size(); ++i) {
        const char c = json[i];
        if (c == '"') {
            if (next) *next = i + 1;
            return value;
        }
        if (c == '\\' && i + 1 < json.size()) {
            const char escaped = json[++i];
            if (escaped == '/' || escaped == '\\' || escaped == '"') value.push_back(escaped);
            else {
                value.push_back('\\');
                value.push_back(escaped);
            }
        } else {
            value.push_back(c);
        }
    }
    return {};
}

#ifdef _WIN32
std::string ps_quote(const std::string &text) {
    std::string out = "'";
    for (char c : text) {
        if (c == '\'') out += "''";
        else out.push_back(c);
    }
    out.push_back('\'');
    return out;
}
#endif

void run_apply(const fs::path &download, const std::string &latest) {
    (void)latest;
#ifdef _WIN32
    const std::string exe = exe_path();
    if (exe.empty()) {
        set_phase(UpdatePhase::Unsupported);
        return;
    }
    const fs::path install_dir = fs::path(exe).parent_path();
    const fs::path dir = download.parent_path();
    const fs::path extract = dir / "extracted";
    std::error_code ec;
    fs::create_directories(extract, ec);
    const std::string command = "Expand-Archive -LiteralPath " + ps_quote(download.string()) + " -DestinationPath " +
                                ps_quote(extract.string()) + " -Force";
    int code = 0;
    if (ec || !run_process({"powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", command}, code) ||
        code != 0) {
        set_error("could not extract update archive");
        return;
    }
    if (!fs::is_regular_file(extract / "overetheria-launcher.exe", ec)) {
        set_error("update archive has no launcher executable");
        return;
    }
    const fs::path script = dir / "apply-update.ps1";
    {
        std::ofstream out(script, std::ios::binary);
        if (!out) {
            set_error("could not write update helper");
            return;
        }
        out << "param([int]$OldPid, [string]$From, [string]$To, [string]$Exe)\n"
               "try {\n"
               "  Wait-Process -Id $OldPid -ErrorAction SilentlyContinue\n"
               "  Start-Sleep -Milliseconds 500\n"
               "  & robocopy.exe $From $To /E /R:2 /W:1 /NFL /NDL /NJH /NJS /NP | Out-Null\n"
               "  if ($LASTEXITCODE -ge 8) { throw \"robocopy failed ($LASTEXITCODE)\" }\n"
               "  Start-Process -FilePath $Exe -WorkingDirectory $To\n"
               "} catch {\n"
               "  try { Set-Content -LiteralPath (Join-Path $To 'update-error.txt') -Value $_.Exception.Message } catch {}\n"
               "}\n";
    }
    int helper_code = 0;
    if (!run_process({"powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-WindowStyle", "Hidden", "-File",
                      script.string(), "-OldPid", std::to_string(process_id()), "-From", extract.string(), "-To",
                      install_dir.string(), "-Exe", exe},
                     helper_code, true)) {
        set_error("could not start update helper");
        return;
    }
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        g_shared.status.phase = UpdatePhase::Restarting;
        g_shared.status.error.clear();
    }
    g_restart = true;
#elif defined(__linux__)
    const char *appimage = std::getenv("APPIMAGE");
    if (!appimage || !appimage[0]) {
        set_phase(UpdatePhase::Unsupported);
        return;
    }
    const fs::path target(appimage);
    fs::path staged = target;
    staged += ".new";
    std::error_code ec;
    fs::copy_file(download, staged, fs::copy_options::overwrite_existing, ec);
    if (ec) {
        set_error("could not stage update: " + ec.message());
        return;
    }
    if (chmod(staged.c_str(), 0755) != 0) {
        fs::remove(staged, ec);
        set_error("could not make the new AppImage executable");
        return;
    }
    fs::rename(staged, target, ec);
    if (ec) {
        fs::remove(staged, ec);
        set_error("could not replace the AppImage: " + ec.message());
        return;
    }
    int code = 0;
    if (!run_process({target.string()}, code, true)) {
        set_error("could not restart the launcher");
        return;
    }
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        g_shared.status.phase = UpdatePhase::Restarting;
        g_shared.status.error.clear();
    }
    g_restart = true;
#else
    set_phase(UpdatePhase::Unsupported);
#endif
}

void finish_busy(bool restarting) {
    if (!restarting) g_busy = false;
}

}  // namespace

bool version_is_newer(const std::string &candidate, const std::string &current) {
    const std::vector<int> a = version_numbers(candidate);
    const std::vector<int> b = version_numbers(current);
    if (a.empty()) return false;
    if (b.empty()) return true;
    const std::size_t n = std::max(a.size(), b.size());
    for (std::size_t i = 0; i < n; ++i) {
        const int left = i < a.size() ? a[i] : 0;
        const int right = i < b.size() ? b[i] : 0;
        if (left != right) return left > right;
    }
    return false;
}

std::string release_version_from_json(const std::string &json) {
    std::string tag = json_string_after(json, "\"tag_name\"");
    if (!tag.empty() && (tag.front() == 'v' || tag.front() == 'V')) tag.erase(0, 1);
    return tag;
}

std::string release_asset_url_from_json(const std::string &json, const std::string &suffix) {
    if (suffix.empty()) return {};
    const std::string key = "\"browser_download_url\"";
    std::size_t start = 0;
    while (start < json.size()) {
        std::size_t next = 0;
        const std::string url = json_string_after(json, key, start, &next);
        if (url.empty()) break;
        if (url.rfind(kReleaseDownloadPrefix, 0) == 0 && ends_with(url, suffix)) return url;
        if (next <= start) break;
        start = next;
    }
    return {};
}

UpdateStatus update_status() {
    std::lock_guard<std::mutex> lock(g_mutex);
    return g_shared.status;
}

bool update_busy() { return g_busy.load(); }

bool update_take_restart() { return g_restart.exchange(false); }

void update_check(const std::string &current_version) {
    if (g_busy.exchange(true)) return;
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        g_shared.status = UpdateStatus{UpdatePhase::Checking, {}, {}};
        g_shared.asset_url.clear();
    }
    std::thread([current_version] {
        if (asset_suffix().empty() || !can_apply()) {
            std::lock_guard<std::mutex> lock(g_mutex);
            g_shared.status.phase = UpdatePhase::Unsupported;
            g_shared.status.latest.clear();
            g_shared.status.error.clear();
            g_shared.asset_url.clear();
            g_busy = false;
            return;
        }
        const fs::path dir = make_temp_dir("check");
        std::string error;
        UpdatePhase phase = UpdatePhase::Error;
        std::string latest, asset_url;
        if (dir.empty()) {
            error = "could not create a temporary folder";
        } else {
            const fs::path json_path = dir / "latest.json";
            const std::string user_agent = std::string("OverEtheria-Launcher/") + current_version;
            if (!fetch_to_file(kApiUrl, json_path.string(), user_agent, true, error)) {
                // error already set
            } else {
                std::ifstream in(json_path, std::ios::binary);
                const std::string body((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
                latest = release_version_from_json(body);
                asset_url = release_asset_url_from_json(body, asset_suffix());
                if (latest.empty()) error = "release tag not found";
                else if (asset_url.empty()) error = "no release asset for this platform";
                else phase = version_is_newer(latest, current_version) ? UpdatePhase::Available : UpdatePhase::UpToDate;
            }
            std::error_code ec;
            fs::remove_all(dir, ec);
        }
        std::lock_guard<std::mutex> lock(g_mutex);
        g_shared.status.phase = phase;
        g_shared.status.latest = latest;
        g_shared.status.error = error;
        g_shared.asset_url = phase == UpdatePhase::Available ? asset_url : std::string();
        g_busy = false;
    }).detach();
}

void update_install() {
    if (g_busy.exchange(true)) return;
    std::string url;
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        if (g_shared.status.phase != UpdatePhase::Available || g_shared.asset_url.empty()) {
            g_busy = false;
            return;
        }
        url = g_shared.asset_url;
        g_shared.status.phase = UpdatePhase::Downloading;
        g_shared.status.error.clear();
    }
    std::thread([url] {
        if (asset_suffix().empty() || !can_apply()) {
            std::lock_guard<std::mutex> lock(g_mutex);
            g_shared.status.phase = UpdatePhase::Unsupported;
            g_busy = false;
            return;
        }
        const fs::path dir = make_temp_dir("update");
        if (dir.empty()) {
            set_error("could not create a temporary folder");
            finish_busy(false);
            return;
        }
        const std::size_t slash = url.find_last_of('/');
        std::string filename = slash == std::string::npos ? std::string("download") : url.substr(slash + 1);
        if (filename.empty()) filename = "download";
        const fs::path download = dir / filename;
        std::string error;
        if (!fetch_to_file(url, download.string(), "OverEtheria-Launcher", false, error)) {
            set_error(error);
            std::error_code ec;
            fs::remove_all(dir, ec);
            finish_busy(false);
            return;
        }
        std::error_code ec;
        if (!fs::is_regular_file(download, ec) || fs::file_size(download, ec) < 1024) {
            set_error("downloaded file is missing or too small");
            fs::remove_all(dir, ec);
            finish_busy(false);
            return;
        }
        set_phase(UpdatePhase::Applying);
        run_apply(download, std::string());
        UpdateStatus after = update_status();
        if (after.phase == UpdatePhase::Restarting) {
#ifndef _WIN32
            fs::remove_all(dir, ec);
#endif
            finish_busy(true);
            return;
        }
        fs::remove_all(dir, ec);
        finish_busy(false);
    }).detach();
}

}  // namespace oe
