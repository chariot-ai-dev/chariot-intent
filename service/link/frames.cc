#include "frames.hh"

#include <openssl/crypto.h>

#include <cstring>

namespace chairlink {

const char* end_text(End e) noexcept {
  switch (e) {
    case End::none: return "open";
    case End::peer_closed: return "the other side closed";
    case End::cut: return "the stream was cut inside a message";
    case End::too_long: return "a message over its bound";
    case End::bad_handshake: return "the handshake failed";
    case End::bad_seal: return "a message did not authenticate";
    case End::unpaired: return "the other side is not paired";
    case End::silent: return "silence";
    case End::handshake_timeout: return "the handshake took too long";
    case End::write_failed: return "a write failed";
    case End::closed_here: return "closed here";
  }
  return "?";
}

Session::Session(ByteStream& stream, const KeyPair& statics, Handler& handler, const Options& options)
    : stream_(stream), handler_(handler), opt_(options), hs_(options.initiator, statics) {
  const size_t hs_max = 32 + 48 + kMaxHandshakePayload + kTagLen;
  rx_cap_ = kMaxRecord + kTagLen;
  if (rx_cap_ < hs_max) rx_cap_ = hs_max;
  rx_ = std::make_unique<uint8_t[]>(rx_cap_);
  plain_ = std::make_unique<uint8_t[]>(kMaxHandshakePayload);
  tx_ = std::make_unique<uint8_t[]>(3 + kMaxRecord + kTagLen);
}

Session::~Session() {
  OPENSSL_cleanse(rx_.get(), rx_cap_);
  OPENSSL_cleanse(plain_.get(), kMaxHandshakePayload);
}

// The longest message taken now. The handshake's own messages have narrow bounds: nothing long before a key.
size_t Session::bound() const noexcept {
  if (open_) return kMaxRecord + kTagLen;
  if (!opt_.initiator && messages_ == 0) return 32;
  if (opt_.initiator) return 32 + 48 + kMaxHandshakePayload + kTagLen;
  return 48 + kMaxHandshakePayload + kTagLen;
}

void Session::end(End why) noexcept {
  if (why_ != End::none) return;
  why_ = why;
  send_.drop();
  recv_.drop();
  stream_.close();
  handler_.ended(why, peer_);
}

// Writes the message of len bytes that stands at tx_ + 3.
bool Session::put(size_t len) noexcept {
  tx_[0] = static_cast<uint8_t>(len >> 16);
  tx_[1] = static_cast<uint8_t>(len >> 8);
  tx_[2] = static_cast<uint8_t>(len);
  if (stream_.write(tx_.get(), 3 + len, opt_.write_ms)) return true;
  end(End::write_failed);
  return false;
}

bool Session::send(const uint8_t* data, size_t len) noexcept {
  if (!open() || len > kMaxRecord) return false;
  if (!send_.seal(nullptr, 0, data, len, tx_.get() + 3)) {
    end(End::bad_seal);  // the nonces are used up, or the library failed
    return false;
  }
  return put(len + kTagLen);
}

// A whole message is in rx_.
void Session::take() noexcept {
  const size_t len = want_;
  have_ = want_ = 0;
  if (open_) {
    if (!recv_.open(nullptr, 0, rx_.get(), len, rx_.get())) return end(End::bad_seal);
    return handler_.frame(rx_.get(), len - kTagLen);
  }
  size_t n = 0;
  if (!hs_.read(rx_.get(), len, plain_.get(), kMaxHandshakePayload, n)) return end(End::bad_handshake);
  messages_++;
  if (!hs_.done()) {
    // Ours is next: the second message of the chair, the third of an initiator.
    if (!hs_.write(nullptr, 0, tx_.get() + 3, kMaxHandshakePayload, n)) return end(End::bad_handshake);
    messages_++;
    if (!put(n)) return;
  }
  if (!hs_.done()) return;
  peer_ = hs_.peer();
  if (!hs_.split(send_, recv_)) return end(End::bad_handshake);
  if (!handler_.paired(peer_)) return end(End::unpaired);
  open_ = true;
  handler_.opened(peer_);
}

bool Session::step(uint64_t now_ns, int wait_ms) noexcept {
  progressed_ = false;
  if (why_ != End::none) return false;
  if (!started_) {
    started_ = true;
    since_ns_ = now_ns;
    if (opt_.initiator) {
      size_t n = 0;
      if (!hs_.write(nullptr, 0, tx_.get() + 3, kMaxHandshakePayload, n)) return end(End::bad_handshake), false;
      messages_++;
      if (!put(n)) return false;
    }
  }
  uint8_t* to = want_ ? rx_.get() + have_ : head_ + have_;
  const int room = static_cast<int>(want_ ? want_ - have_ : 3 - have_);
  const int n = stream_.read(to, room, wait_ms);
  if (n < 0 || n > room) {
    end(have_ || want_ ? End::cut : End::peer_closed);
    return false;
  }
  have_ += static_cast<size_t>(n);
  progressed_ = n > 0;
  bool whole = false;
  if (n > 0 && !want_ && have_ == 3) {
    const size_t len = static_cast<size_t>(head_[0]) << 16 | static_cast<size_t>(head_[1]) << 8 | head_[2];
    have_ = 0;
    if (len > bound()) return end(End::too_long), false;
    // Nothing shorter than a tag or a key can be right.
    if (len < kTagLen) return end(open_ ? End::bad_seal : End::bad_handshake), false;
    want_ = len;
  } else if (want_ && have_ == want_) {
    whole = true;
  }
  if (whole) {
    take();
    since_ns_ = open_ ? now_ns : since_ns_;
  }
  if (why_ != End::none) return false;
  // Silence counts whole messages, so a trickle of bytes does not hold a session open.
  const int limit = open_ ? opt_.idle_ms : opt_.handshake_ms;
  if (limit > 0 && now_ns - since_ns_ > static_cast<uint64_t>(limit) * 1000000u)
    end(open_ ? End::silent : End::handshake_timeout);
  return why_ == End::none;
}

}  // namespace chairlink
