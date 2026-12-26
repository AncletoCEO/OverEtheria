#pragma once

#include <string>

namespace oe {

enum class UpdatePhase {
    Idle,
    Checking,
    Available,
    UpToDate,
    Downloading,
    Applying,
    Restarting,
    Error,
    Unsupported,
};

struct UpdateStatus {
    UpdatePhase phase = UpdatePhase::Idle;
    std::string latest;  // version without the leading v
    std::string error;   // detail for UpdatePhase::Error
};

// Starts a background check against the GitHub releases API (no UI blocking).
void update_check(const std::string &current_version);
// Starts the background download and self-replacement for the available update.
void update_install();
UpdateStatus update_status();
bool update_busy();
// True once after an update scheduled a restart of the launcher.
bool update_take_restart();

// Pure helpers (also covered by launcher tests).
bool version_is_newer(const std::string &candidate, const std::string &current);
std::string release_version_from_json(const std::string &json);
std::string release_asset_url_from_json(const std::string &json, const std::string &suffix);

}  // namespace oe
