#include "carrier_aoa.hh"

#include <poll.h>

#include <cstring>

namespace chairlink {
namespace {

constexpr uint16_t kGoogle = 0x18d1;
// The products that carry the accessory interface: alone, with adb, and each with audio.
constexpr uint16_t kAccessory[] = {0x2d00, 0x2d01, 0x2d04, 0x2d05};
constexpr uint8_t kGetProtocol = 51, kSendString = 52, kStart = 53;

std::unique_ptr<AoaStream> take_accessory(UsbHost& host) noexcept {
  for (uint16_t p : kAccessory)
    if (auto d = host.open(kGoogle, p))
      if (d->claim()) return std::make_unique<AoaStream>(std::move(d));
  return nullptr;
}

}  // namespace

bool start_accessory(UsbDevice& device, const AccessoryId& id) noexcept {
  uint8_t version[2] = {};
  if (device.control(true, kGetProtocol, 0, version, 2) != 2 || (version[0] | version[1] << 8) < 1) return false;
  const char* strings[] = {id.manufacturer, id.model, id.description, id.version, id.uri, id.serial};
  for (uint16_t i = 0; i < 6; i++) {
    uint8_t buf[256];
    const size_t n = strlen(strings[i]) + 1;
    if (n > sizeof buf) return false;
    memcpy(buf, strings[i], n);
    if (device.control(false, kSendString, i, buf, static_cast<uint16_t>(n)) != static_cast<int>(n)) return false;
  }
  return device.control(false, kStart, 0, nullptr, 0) >= 0;
}

std::unique_ptr<AoaStream> open_accessory(UsbHost& host, uint16_t vendor, int product, const AccessoryId& id,
                                          int settle_ms) noexcept {
  if (auto s = take_accessory(host)) return s;
  {
    auto phone = host.open(vendor, product);
    if (!phone || !start_accessory(*phone, id)) return nullptr;
  }
  for (int waited = 0; waited < settle_ms; waited += 100) {
    poll(nullptr, 0, 100);
    if (auto s = take_accessory(host)) return s;
  }
  return nullptr;
}

int AoaStream::read(uint8_t* buf, int cap, int wait_ms) noexcept {
  if (!dev_ || cap <= 0) return -1;
  if (at_ == end_) {
    // Always the whole buffer: a shorter read than the phone's transfer would lose its rest.
    const int n = dev_->bulk_in(in_, sizeof in_, wait_ms > 0 ? wait_ms : 1);
    if (n <= 0) return n;
    at_ = 0;
    end_ = n;
  }
  const int n = cap < end_ - at_ ? cap : end_ - at_;
  memcpy(buf, in_ + at_, static_cast<size_t>(n));
  at_ += n;
  return n;
}

bool AoaStream::write(const uint8_t* data, size_t len, int wait_ms) noexcept {
  if (!dev_) return false;
  int idle = 0;
  while (len > 0) {
    size_t n = len < sizeof in_ ? len : sizeof in_;
    // The phone's read ends on a short packet. A last transfer that is a multiple of the packet would leave it
    // waiting, and an empty packet can read as the end of the stream there: so keep one byte back.
    if (n == len && n % 512 == 0) n--;
    const int w = dev_->bulk_out(data, static_cast<int>(n), 100);
    if (w < 0) return false;
    if (w == 0 && (idle += 100) >= wait_ms) return false;
    data += w;
    len -= static_cast<size_t>(w);
  }
  return true;
}

int AoaStream::write_some(const uint8_t* data, size_t len) noexcept {
  if (!dev_ || !len) return -1;
  size_t n = len < sizeof in_ ? len : sizeof in_;
  if (n == len && n % 512 == 0) n--;  // as in write()
  return dev_->bulk_out(data, static_cast<int>(n), 2);
}

}  // namespace chairlink
