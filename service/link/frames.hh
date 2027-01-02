// The phone link's messages and session (CH-IF-002, "The link"): every message is a length of three bytes, high
// byte first, then its bytes; three handshake messages, then each message one plain record, neither sealed nor checked: the
// keys say who opened the session, not that what follows is unchanged or unread. Nothing
// here knows what a record says, or what carries the bytes.
#pragma once
#include <memory>

#include "noise.hh"

namespace chairlink {

constexpr size_t kMaxRecord = 16u << 10;  // a record's bytes
constexpr size_t kMaxHandshakePayload = 1024;

// What carries the link. Used from one thread.
class ByteStream {
 public:
  virtual ~ByteStream() = default;
  // Bytes read (1..cap); 0: nothing within wait_ms; -1: the stream has ended or failed.
  virtual int read(uint8_t* buf, int cap, int wait_ms) noexcept = 0;
  // All of it within wait_ms, or false.
  virtual bool write(const uint8_t* data, size_t len, int wait_ms) noexcept = 0;
  // What can be handed over now without waiting: bytes taken (0: none), or -1.
  virtual int write_some(const uint8_t* data, size_t len) noexcept {
    return write(data, len, 0) ? static_cast<int>(len) : -1;
  }
  virtual void close() noexcept = 0;
};

enum class End {
  none,
  peer_closed,        // the stream ended between two messages
  cut,                // the stream ended inside a message
  too_long,           // a length over its bound, refused before it was read
  bad_handshake,
  bad_record,  // an empty message after the handshake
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
  // One record. False if the session is not open, or it is too long (the session stays), or the write failed (the
  // session ends).
  bool send(const uint8_t* data, size_t len) noexcept;
  // The last step() read something: more may be waiting.
  bool progressed() const noexcept { return progressed_; }
  void close() noexcept { end(End::closed_here); }

  bool open() const noexcept { return open_ && why_ == End::none; }
  End why() const noexcept { return why_; }
  // The responder sent its answer and never had an acceptable third message: how a peer of another version looks.
  bool answer_refused() const noexcept { return !opt_.initiator && !open_ && messages_ == 2 && why_ != End::none; }

 private:
  bool put(size_t len) noexcept;
  void take() noexcept;
  void end(End why) noexcept;
  size_t bound() const noexcept;

  ByteStream& stream_;
  Handler& handler_;
  const Options opt_;
  Handshake hs_;
  PublicKey peer_{};
  std::unique_ptr<uint8_t[]> rx_, payload_, tx_;
  bool progressed_ = false;
  size_t rx_cap_, have_ = 0, want_ = 0;  // want_: the message's length once its three bytes are in
  uint8_t head_[3] = {};
  int messages_ = 0;  // handshake messages done
  uint64_t since_ns_ = 0;
  bool started_ = false, open_ = false;
  End why_ = End::none;
};

}  // namespace chairlink
