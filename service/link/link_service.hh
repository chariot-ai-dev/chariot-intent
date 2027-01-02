// The service around the chair's side of the records: its folder (keys, the paired phone, the numbers that outlast a
// restart), the carrier, pairing and the picture service. One thread calls step(); nothing in it waits for the phone.
#pragma once
#include <memory>
#include <string>

#include "carrier_aoa.hh"
#include "carrier_tcp.hh"
#include "chair_facts.hh"
#include "chair_side.hh"
#include "picture_client.hh"
#include "usb_hub.hh"

namespace chairlink {

struct ServiceConfig {
  std::string dir = "/var/lib/chair/link";  // its own: mode 0700
  std::string carrier = "usb";              // usb, or tcp for development
  std::string tcp_address = "127.0.0.1";    // no other is taken
  int tcp_port = 7411;                      // 0: any free one
  // The makers of phones, in hex: only a device of one of these is asked into accessory mode.
  std::string usb_vendors = "18d1,2717,04e8";
  // A hub (USB 3 half, "vvvv:pppp") whose ports are kept at high speed (usb_hub.hh); empty: none.
  std::string usb_hub;
  std::string pictures = "/run/chair/pictures.sock";
  std::string chair_id = "chair";
  bool simulation = false;  // a simulated chair: says so to the phone, and takes a spoken go
};

// What the service hands to its owner.
struct ServiceHost {
  virtual ~ServiceHost() = default;
  // The one way into the chair.
  virtual void publish(const chair::Wish& w) noexcept = 0;
  // Fixed texts and paths; never a key.
  virtual void log(const char* text) noexcept { (void)text; }
};

// Records wait here when the phone reads slowly, so that sending never waits and a stop is read at once.
class Outbox : public ByteStream {
 public:
  static constexpr size_t kCapacity = 256u << 10;
  Outbox() : buf_(std::make_unique<uint8_t[]>(kCapacity)) {}
  void over(ByteStream* s) noexcept { inner_ = s, n_ = at_ = 0, failed_ = false; }
  int read(uint8_t* buf, int cap, int wait_ms) noexcept override;
  bool write(const uint8_t* data, size_t len, int wait_ms) noexcept override;
  void close() noexcept override {
    if (inner_) inner_->close();
    inner_ = nullptr;
  }
  void pump() noexcept;
  size_t waiting() const noexcept { return n_ - at_; }

 private:
  ByteStream* inner_ = nullptr;
  std::unique_ptr<uint8_t[]> buf_;
  size_t n_ = 0, at_ = 0;
  bool failed_ = false;
};

class LinkService : private Port, private Handler, private Output {
 public:
  LinkService(const ServiceConfig& config, ServiceHost& host);
  ~LinkService() override;

  // Folder, key, numbers, carrier. False: `error` says why; call again later.
  bool start(uint64_t now_ms, const char*& error) noexcept;
  // now_ns: CLOCK_MONOTONIC. Waits at most wait_ms for bytes of the phone; never for anything else.
  void step(uint64_t now_ns, int wait_ms) noexcept;

  ChairFacts& facts() noexcept { return facts_; }
  bool connected() const noexcept { return session_ != nullptr; }
  int port() const noexcept { return listener_.port(); }
  size_t backlog() const noexcept { return outbox_.waiting(); }  // bytes the phone has not taken

 private:
  void stop() noexcept override;
  vocab::Reason wish(const vocab::Request& r) noexcept override;
  void answered(uint32_t question, bool agree) noexcept override;
  void cancelled(uint64_t request) noexcept override;
  void weather(const vocab::Weather& w) noexcept override;
  bool picture(vocab::View view, uint64_t after, Picture& out) noexcept override;
  bool picture_pending() noexcept override { return picture_pending_; }
  bool paired(const PublicKey& peer) noexcept override;
  void opened(const PublicKey& peer) noexcept override;
  void frame(const uint8_t* data, size_t len) noexcept override;
  void ended(End why, const PublicKey& peer) noexcept override;
  bool send(const uint8_t* record, size_t len) noexcept override;
  bool congested() const noexcept override { return outbox_.waiting() > 0; }

  void connect(uint64_t now_ns) noexcept;
  void disconnect() noexcept;
  void serve(uint64_t now_ns, int wait_ms) noexcept;
  bool pairing_allowed() noexcept;
  std::string file(const char* name) const { return cfg_.dir + "/" + name; }

  const ServiceConfig cfg_;
  ServiceHost& host_;
  ChairFacts facts_;
  Journal journal_;
  ChairConfig chair_cfg_;
  std::unique_ptr<ChairSide> side_;
  KeyPair key_;
  TcpListener listener_;
  TcpStream tcp_;
  std::unique_ptr<UsbHost> usb_;
  std::unique_ptr<AoaStream> aoa_;
  HubWatch hub_;
  uint64_t next_hub_ms_ = 0;
  uint16_t vendors_[8] = {};
  size_t n_vendors_ = 0;
  Outbox outbox_;
  std::unique_ptr<Session> session_;
  PictureClient pictures_;
  PublicKey peer_{};
  uint64_t now_ms_ = 0, next_probe_ms_ = 0, next_check_ms_ = 0, next_figures_ms_ = 0, drained_ms_ = 0, window_ms_ = 0;
  uint32_t messages_ = 0, stop_bytes_ = 0;
  bool started_ = false, open_ = false, picture_pending_ = false;
};

}  // namespace chairlink
