// The phone link's messages and session (CH-IF-002, "The link"): every message is a length of three bytes, high
// byte first, then its bytes; three handshake messages, then each message sealed and holding one frame. Nothing
// here knows what a frame says, or what carries the bytes.
#pragma once
#include <memory>

#include "noise.hh"

namespace chairlink {

constexpr size_t kMaxFrame = 64u << 10;   // a frame's plain bytes
constexpr size_t kMaxPicture = 1u << 20;  // a picture answer's plain bytes
constexpr size_t kMaxHandshakePayload = 1024;

// What carries the link. Used from one thread.
class ByteStream {
 public:
  virtual ~ByteStream() = default;
  // Bytes read (1..cap); 0: nothing within wait_ms; -1: the stream has ended or failed.
  virtual int read(uint8_t* buf, int cap, int wait_ms) noexcept = 0;
  // All of it within wait_ms, or false.
  virtual bool write(const uint8_t* data, size_t len, int wait_ms) noexcept = 0;
  virtual void close() noexcept = 0;
};

enum class End {
  none,
  peer_closed,        // the stream ended between two messages
  cut,                // the stream ended inside a message
  too_long,           // a length over its bound, refused before it was read
  bad_handshake,
  bad_seal,
  unpaired,           // a whole handshake from a key that is not paired
  silent,             // no message for the idle time
  handshake_timeout,
  write_failed,
  closed_here,
};
const char* end_text(End e) noexcept;

// Called from inside step(). A callee may send and close.
class Handler {
 public:
  virtual ~Handler() = default;
  virtual bool paired(const PublicKey& peer) noexcept = 0;
  virtual void opened(const PublicKey& peer) noexcept { (void)peer; }
  virtual void frame(const uint8_t* data, size_t len) noexcept = 0;
  virtual void ended(End why, const PublicKey& peer) noexcept = 0;
};

struct Options {
  bool initiator = false;  // the chair answers; the tests initiate
  Dialect dialect = Dialect::phone;
  size_t max_receive = kMaxFrame;
  int idle_ms = 2000;  // no message for so long ends the session; 0: never
  int handshake_ms = 10000;
  int write_ms = 1000;
};

// One session over one stream: a new handshake for a new Session. All memory is taken at construction.
class Session {
 public:
  Session(ByteStream& stream, const KeyPair& statics, Handler& handler, const Options& options = {});
  ~Session();
  Session(const Session&) = delete;
  Session& operator=(const Session&) = delete;

  // Reads once (waiting at most wait_ms) and handles at most one message. now_ns: any monotonic clock, the same
  // on every call. False once the session has ended.
  bool step(uint64_t now_ns, int wait_ms) noexcept;
  // One frame, or one picture answer. False if the session is not open, or it is too long (the session stays),
  // or the write failed (the session ends).
  bool send(const uint8_t* data, size_t len) noexcept { return send_bounded(data, len, kMaxFrame); }
  bool send_picture(const uint8_t* data, size_t len) noexcept { return send_bounded(data, len, kMaxPicture); }
  void close() noexcept { end(End::closed_here); }

  bool open() const noexcept { return open_ && why_ == End::none; }
  End why() const noexcept { return why_; }

 private:
  bool send_bounded(const uint8_t* data, size_t len, size_t max) noexcept;
  bool put(size_t len) noexcept;
  void take() noexcept;
  void end(End why) noexcept;
  size_t bound() const noexcept;

  ByteStream& stream_;
  Handler& handler_;
  const Options opt_;
  Handshake hs_;
  Cipher send_, recv_;
  PublicKey peer_{};
  std::unique_ptr<uint8_t[]> rx_, plain_, tx_;
  size_t rx_cap_, have_ = 0, want_ = 0;  // want_: the message's length once its three bytes are in
  uint8_t head_[3] = {};
  int messages_ = 0;  // handshake messages done
  uint64_t since_ns_ = 0;
  bool started_ = false, open_ = false;
  End why_ = End::none;
};

}  // namespace chairlink
