// The cable: Android Open Accessory with the chair as USB host (CH-IF-002, "The link"). The handshake and the
// stream are written against a few USB operations, so that they are tested without a device.
#pragma once
#include <memory>

#include "frames.hh"

namespace chairlink {

// One opened USB device.
class UsbDevice {
 public:
  virtual ~UsbDevice() = default;
  // A vendor request to the device. Bytes moved, or -1.
  virtual int control(bool in, uint8_t request, uint16_t index, uint8_t* data, uint16_t len) noexcept = 0;
  // Claims interface 0 and finds its two bulk endpoints.
  virtual bool claim() noexcept = 0;
  // Bytes read; 0: none within wait_ms; -1: gone.
  virtual int bulk_in(uint8_t* data, int cap, int wait_ms) noexcept = 0;
  // Bytes written within wait_ms (may be fewer than len); -1: gone.
  virtual int bulk_out(const uint8_t* data, int len, int wait_ms) noexcept = 0;
};

class UsbHost {
 public:
  virtual ~UsbHost() = default;
  // The first device of this vendor (and of this product, unless product is -1) that can be opened, or none.
  virtual std::unique_ptr<UsbDevice> open(uint16_t vendor, int product) noexcept = 0;
};

// libusb's; none when the program was built without it.
std::unique_ptr<UsbHost> system_usb() noexcept;

struct AccessoryId {
  const char* manufacturer = "Nina";
  const char* model = "chair";  // the name the plugin opens
  const char* description = "chair";
  const char* version = "1";
  const char* uri = "";
  const char* serial = "0";
};

// Asks the device into accessory mode; it then leaves the bus and comes back as one.
bool start_accessory(UsbDevice& device, const AccessoryId& id) noexcept;

class AoaStream : public ByteStream {
 public:
  explicit AoaStream(std::unique_ptr<UsbDevice> device) noexcept : dev_(std::move(device)) {}
  int read(uint8_t* buf, int cap, int wait_ms) noexcept override;
  bool write(const uint8_t* data, size_t len, int wait_ms) noexcept override;
  int write_some(const uint8_t* data, size_t len) noexcept override;
  void close() noexcept override { dev_.reset(); }

 private:
  std::unique_ptr<UsbDevice> dev_;
  uint8_t in_[16384];  // Android's accessory driver moves at most this at once
  int at_ = 0, end_ = 0;
};

// A phone in accessory mode, or nothing yet. Only a device of the phone's vendor (and product, unless -1) is ever
// sent a request; call again until there is a stream.
std::unique_ptr<AoaStream> open_accessory(UsbHost& host, uint16_t vendor, int product, const AccessoryId& id,
                                          int settle_ms = 3000) noexcept;

}  // namespace chairlink
