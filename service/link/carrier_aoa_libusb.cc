// The USB operations over libusb (LGPL-2.1, linked dynamically). Without CHAIRLINK_LIBUSB there is no cable.
#include "carrier_aoa.hh"

#ifndef CHAIRLINK_LIBUSB
namespace chairlink {
std::unique_ptr<UsbHost> system_usb() noexcept { return nullptr; }
}  // namespace chairlink
#else
#include <libusb-1.0/libusb.h>

namespace chairlink {
namespace {

class Device : public UsbDevice {
 public:
  explicit Device(libusb_device_handle* h) : h_(h) {}
  ~Device() override {
    if (claimed_) libusb_release_interface(h_, 0);
    libusb_close(h_);
  }
  int control(bool in, uint8_t request, uint16_t index, uint8_t* data, uint16_t len) noexcept override {
    const uint8_t type = static_cast<uint8_t>(int(LIBUSB_REQUEST_TYPE_VENDOR) | int(in ? LIBUSB_ENDPOINT_IN : LIBUSB_ENDPOINT_OUT));
    const int n = libusb_control_transfer(h_, type, request, 0, index, data, len, 1000);
    return n < 0 ? -1 : n;
  }
  bool claim() noexcept override {
    libusb_config_descriptor* c = nullptr;
    if (libusb_get_active_config_descriptor(libusb_get_device(h_), &c) != 0) return false;
    if (c->bNumInterfaces > 0 && c->interface[0].num_altsetting > 0) {
      const libusb_interface_descriptor& i = c->interface[0].altsetting[0];
      for (int e = 0; e < i.bNumEndpoints; e++) {
        const libusb_endpoint_descriptor& d = i.endpoint[e];
        if ((d.bmAttributes & LIBUSB_TRANSFER_TYPE_MASK) != LIBUSB_TRANSFER_TYPE_BULK) continue;
        (d.bEndpointAddress & LIBUSB_ENDPOINT_IN ? in_ : out_) = d.bEndpointAddress;
      }
    }
    libusb_free_config_descriptor(c);
    libusb_set_auto_detach_kernel_driver(h_, 1);
    claimed_ = in_ && out_ && libusb_claim_interface(h_, 0) == 0;
    return claimed_;
  }
  int bulk_in(uint8_t* data, int cap, int wait_ms) noexcept override { return bulk(in_, data, cap, wait_ms); }
  int bulk_out(const uint8_t* data, int len, int wait_ms) noexcept override {
    return bulk(out_, const_cast<uint8_t*>(data), len, wait_ms);
  }

 private:
  int bulk(uint8_t ep, uint8_t* data, int len, int wait_ms) noexcept {
    int moved = 0;
    const int r = libusb_bulk_transfer(h_, ep, data, len, &moved, static_cast<unsigned>(wait_ms));
    if (r == 0 || r == LIBUSB_ERROR_TIMEOUT || r == LIBUSB_ERROR_INTERRUPTED) return moved;
    return -1;
  }
  libusb_device_handle* h_;
  uint8_t in_ = 0, out_ = 0;
  bool claimed_ = false;
};

class Host : public UsbHost {
 public:
  explicit Host(libusb_context* c) : ctx_(c) {}
  ~Host() override { libusb_exit(ctx_); }
  // Devices opened from it must be gone before it is.
  std::unique_ptr<UsbDevice> open(uint16_t vendor, int product) noexcept override {
    libusb_device** list = nullptr;
    const ssize_t n = libusb_get_device_list(ctx_, &list);
    std::unique_ptr<UsbDevice> out;
    for (ssize_t i = 0; i < n && !out; i++) {
      libusb_device_descriptor d;
      libusb_device_handle* h = nullptr;
      if (libusb_get_device_descriptor(list[i], &d) == 0 && d.idVendor == vendor &&
          (product < 0 || d.idProduct == product) && libusb_open(list[i], &h) == 0)
        out = std::make_unique<Device>(h);
    }
    if (n >= 0) libusb_free_device_list(list, 1);
    return out;
  }

 private:
  libusb_context* ctx_;
};

}  // namespace

std::unique_ptr<UsbHost> system_usb() noexcept {
  libusb_context* c = nullptr;
  if (libusb_init(&c) != 0) return nullptr;
  return std::make_unique<Host>(c);
}

}  // namespace chairlink
#endif
