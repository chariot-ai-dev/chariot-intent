// A hub whose SuperSpeed ports are kept out of use: some phones take the accessory request at high speed and come
// back at SuperSpeed, where they cannot be enumerated. The hub's USB 3 half is set to link state SS.Disabled, port by
// port; the ports keep their power, and the next device comes up on the USB 2 half. A hub reset undoes it, so it is
// looked at again and again.
#pragma once
#include <cstdint>
#include <string>

namespace chairlink {

// A control transfer to the hub. Bytes moved, or -1.
class HubControl {
 public:
  virtual ~HubControl() = default;
  virtual int control(uint8_t type, uint8_t request, uint16_t value, uint16_t index, uint8_t* data,
                      uint16_t len) noexcept = 0;
};

struct HubPass {
  int ports = 0, changed = 0, failed = 0;  // failed: asked, and not read back as SS.Disabled
};

// Every port not yet in SS.Disabled is set so and read back.
HubPass disable_superspeed(HubControl& hub, int ports) noexcept;

// "0451:8140", in hex.
bool parse_hub_id(const std::string& text, uint16_t& vendor, uint16_t& product) noexcept;

class HubWatch {
 public:
  void set(uint16_t vendor, uint16_t product) noexcept { vendor_ = vendor, product_ = product; }
  void where(const std::string& sysfs, const std::string& nodes) { sysfs_ = sysfs, nodes_ = nodes; }  // for tests
  // Looks for the hub and does what is needed. A line to log, or empty: each thing is said once.
  std::string look() noexcept;

 private:
  uint16_t vendor_ = 0, product_ = 0;
  std::string sysfs_ = "/sys/bus/usb/devices", nodes_ = "/dev/bus/usb", said_;
};

}  // namespace chairlink
