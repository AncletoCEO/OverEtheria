#include "update.hpp"

#include <cstdio>
#include <string>

int main() {
    using namespace oe;
    int failures = 0;
    auto expect = [&](bool condition, const char *what) {
        if (!condition) {
            std::fprintf(stderr, "FAIL: %s\n", what);
            ++failures;
        }
    };

    expect(version_is_newer("0.1.13", "0.1.12"), "0.1.13 newer than 0.1.12");
    expect(version_is_newer("v0.2.0", "0.1.12"), "v0.2.0 newer than 0.1.12");
    expect(version_is_newer("0.1.9", "0.1.12") == false, "0.1.9 is not newer than 0.1.12");
    expect(version_is_newer("1.0", "0.9.9"), "1.0 newer than 0.9.9");
    expect(version_is_newer("0.1.12", "0.1.12") == false, "same version is not newer");
    expect(version_is_newer("0.1.12", "dev"), "dev build accepts a numeric release");

    const std::string json =
        "{\n"
        "  \"tag_name\": \"v0.1.13\",\n"
        "  \"assets\": [\n"
        "    {\"name\": \"OverEtheria-0.1.13-windows-x86_64.zip\",\n"
        "     \"browser_download_url\": \"https:\\/\\/github.com\\/AncletoCEO\\/OverEtheria\\/releases\\/download\\/v0.1.13\\/"
        "OverEtheria-0.1.13-windows-x86_64.zip\"},\n"
        "    {\"name\": \"OverEtheria-0.1.13-linux-x86_64.AppImage\",\n"
        "     \"browser_download_url\": \"https://github.com/AncletoCEO/OverEtheria/releases/download/v0.1.13/"
        "OverEtheria-0.1.13-linux-x86_64.AppImage\"}\n"
        "  ]\n"
        "}\n";
    expect(release_version_from_json(json) == "0.1.13", "release tag parsed without v");
    expect(release_version_from_json("{ \"tag_name\": \"0.2.0\" }") == "0.2.0", "release tag without v");
    expect(release_asset_url_from_json(json, "-windows-x86_64.zip") ==
               "https://github.com/AncletoCEO/OverEtheria/releases/download/v0.1.13/OverEtheria-0.1.13-windows-x86_64.zip",
           "windows asset URL parsed and unescaped");
    expect(release_asset_url_from_json(json, "-linux-x86_64.AppImage") ==
               "https://github.com/AncletoCEO/OverEtheria/releases/download/v0.1.13/OverEtheria-0.1.13-linux-x86_64.AppImage",
           "linux asset URL parsed");
    expect(release_asset_url_from_json(json, "-macos.zip").empty(), "missing asset suffix returns empty");
    expect(release_asset_url_from_json(
               "{ \"assets\": [{\"browser_download_url\": \"https://evil.example/OverEtheria-0.1.13-windows-x86_64.zip\"}] }",
               "-windows-x86_64.zip")
               .empty(),
           "asset URL outside the repository is rejected");

    if (failures == 0) std::printf("update helpers ok\n");
    return failures == 0 ? 0 : 1;
}
