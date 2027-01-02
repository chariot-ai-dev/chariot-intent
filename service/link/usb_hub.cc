#include "usb_hub.hh"

#include <dirent.h>
#include <fcntl.h>
#include <linux/usbdevice_fs.h>
#include <sys/ioctl.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace chairlink {
namespace {

// USB 3.2, chapter 10: hub class requests to a port.
constexpr uint8_t kSetPort = 0x23, kGetPort = 0xa3, kSetFeature = 3, kGetStatus = 0;
constexpr uint16_t kPortLinkState = 5, kSsDisabled = 4;
constexpr unsigned kTimeoutMs = 100;  // the link waits for this: a stop must not

int link_state(HubControl& hub, int port) noexcept {
  uint8_t s[4] = {};
  if (hub.control(kGetPort, kGetStatus, 0, static_cast<uint16_t>(port), s, sizeof s) != sizeof s) return -1;
  return (s[0] | s[1] << 8) >> 5 & 15;
}

class Node : public HubControl {
 public:
  explicit Node(const char* path) noexcept : fd_(open(path, O_RDWR | O_CLOEXEC)) {}
  ~Node() override {
    if (fd_ >= 0) close(fd_);
  }
  bool ok() const noexcept { return fd_ >= 0; }
  int control(uint8_t type, uint8_t request, uint16_t value, uint16_t index, uint8_t* data,
              uint16_t len) noexcept override {
    usbdevfs_ctrltransfer t{};
    t.bRequestType = type, t.bRequest = request, t.wValue = value, t.wIndex = index, t.wLength = len;
    t.timeout = kTimeoutMs, t.data = data;
    return ioctl(fd_, USBDEVFS_CONTROL, &t);
  }

 private:
  int fd_;
};

long number(const std::string& path, int base) noexcept {
  char text[32] = {};
  const int fd = open(path.c_str(), O_RDONLY | O_CLOEXEC);
  if (fd < 0) return -1;
  const ssize_t n = read(fd, text, sizeof text - 1);
  close(fd);
  return n > 0 ? strtol(text, nullptr, base) : -1;
}

}  // namespace

HubPass disable_superspeed(HubControl& hub, int ports) noexcept {
  HubPass p;
  p.ports = ports;
  for (int port = 1; port <= ports; port++) {
    if (link_state(hub, port) == kSsDisabled) continue;
    const auto index = static_cast<uint16_t>(port | kSsDisabled << 8);
    const bool taken = hub.control(kSetPort, kSetFeature, kPortLinkState, index, nullptr, 0) >= 0;
    if (taken && link_state(hub, port) == kSsDisabled) p.changed++;
    else p.failed++;
  }
  return p;
}

bool parse_hub_id(const std::string& text, uint16_t& vendor, uint16_t& product) noexcept {
  if (text.size() != 9 || text[4] != ':' || text.find_first_not_of("0123456789abcdefABCDEF:") != std::string::npos ||
      text.find(':') != 4 || text.find(':', 5) != std::string::npos)
    return false;
  vendor = static_cast<uint16_t>(strtoul(text.c_str(), nullptr, 16));
  product = static_cast<uint16_t>(strtoul(text.c_str() + 5, nullptr, 16));
  return vendor != 0;
}

std::string HubWatch::look() noexcept {
  if (!vendor_) return {};
  DIR* dir = opendir(sysfs_.c_str());
  if (!dir) return {};
  std::string line;
  bool settled = false;
  while (const dirent* e = readdir(dir)) {
    const std::string d = sysfs_ + "/" + e->d_name + "/";
    // Only a SuperSpeed hub has a link state: the USB 2 half of the same part is another device.
    if (number(d + "idVendor", 16) != vendor_ || number(d + "idProduct", 16) != product_ || number(d + "speed", 10) < 5000)
      continue;
    const long bus = number(d + "busnum", 10), dev = number(d + "devnum", 10), ports = number(d + "maxchild", 10);
    if (bus <= 0 || dev <= 0 || ports <= 0 || ports > 15) continue;
    char path[48], id[16];
    snprintf(path, sizeof path, "/%03ld/%03ld", bus, dev);
    snprintf(id, sizeof id, "%04x:%04x", vendor_, product_);
    Node node((nodes_ + path).c_str());
    char text[200];
    if (!node.ok()) {
      snprintf(text, sizeof text, "usb hub %s: it cannot be opened (%s): its USB 3 ports stay in use", id, strerror(errno));
    } else {
      const HubPass p = disable_superspeed(node, static_cast<int>(ports));
      if (!p.changed && !p.failed) {
        settled = true;
        continue;
      }
      if (p.failed)
        snprintf(text, sizeof text, "usb hub %s: %d of %d ports did not take USB 3 out of use", id, p.failed, p.ports);
      else
        snprintf(text, sizeof text, "usb hub %s: USB 3 taken out of use on %d of %d ports, read back as SS.Disabled", id,
                 p.changed, p.ports);
    }
    line = text;
  }
  closedir(dir);
  if (line.empty()) {
    if (settled) said_.clear();  // what is done anew, after a reset, is said anew
    return {};
  }
  if (line == said_) return {};
  said_ = line;
  return line;
}

}  // namespace chairlink
