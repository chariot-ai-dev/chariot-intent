// The part's settings lie beside its program (link.json). A file laid by hand at /etc/chariot/link.json wins: that is how
// a simulated board says `simulation`, and an update of the part does not take it away. Theia reads its settings once,
// early in main, from $THEIA_CONFIG, so this names the file before main. A THEIA_CONFIG that is set already stays.
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <string>

namespace {
const bool named = [] {
    std::string p = "/etc/chariot/link.json";
    if (::access(p.c_str(), R_OK) != 0) {
        char exe[4096];
        const ssize_t n = ::readlink("/proc/self/exe", exe, sizeof(exe) - 1);
        if (n <= 0) return false;
        p.assign(exe, size_t(n));
        p.erase(p.rfind('/') + 1);
        p += "link.json";
        if (::access(p.c_str(), R_OK) != 0) return false;
    }
    std::fprintf(stderr, "settings: %s\n", p.c_str());
    return ::setenv("THEIA_CONFIG", p.c_str(), 0) == 0;
}();
}  // namespace
