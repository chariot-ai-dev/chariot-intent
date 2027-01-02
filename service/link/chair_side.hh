// The chair's side of the records (CH-IF-002 1.0, "Records", rules 1 to 10): hello, snapshots, requests and their
// receipts, the one question, faults, pictures, stop. Above the session, below the chair: the owner gives samples and
// answers wishes through Port. Time is passed in, in the chair's monotonic milliseconds. Nothing is allocated after
// construction.
#pragma once
#include <memory>

#include "contract/gen/chair_link.hh"

namespace chairlink {

constexpr size_t kMaxPictureBytes = 256u << 10;
constexpr size_t kMaxRecordBytes = 16u << 10;

struct Output {
  virtual ~Output() = default;
  virtual bool send(const uint8_t* record, size_t len) noexcept = 0;
  // Earlier records still wait to leave: a snapshot or a picture chunk is not added behind them. Events always are.
  virtual bool congested() const noexcept { return false; }
};

struct Picture {
  const uint8_t* data = nullptr;
  size_t len = 0;
  uint64_t number = 0, capture_ms = 0;
  vocab::Source source{};
  uint32_t valid_mask = 0;
};

// What the link may do to the chair, and nothing else.
struct Port {
  virtual ~Port() = default;
  virtual void stop() noexcept = 0;
  // An admitted wish. none_: taken (or asked about, with ChairSide::ask from inside); else why not.
  virtual vocab::Reason wish(const vocab::Request& r) noexcept = 0;
  virtual void answered(uint32_t question, bool agree) noexcept { (void)question, (void)agree; }
  virtual void cancelled(uint64_t request) noexcept { (void)request; }
  virtual void weather(const vocab::Weather& w) noexcept { (void)w; }
  // A picture of this view newer than `after`, if there is one; the bytes are copied before the call returns to you.
  virtual bool picture(vocab::View view, uint64_t after, Picture& out) noexcept {
    (void)view, (void)after, (void)out;
    return false;
  }
  // The picture just asked for is still being fetched: ask again at the next tick instead of saying "no update".
  virtual bool picture_pending() noexcept { return false; }
};

// The highest request number and the last answers, on disk before anything is done (rule 5). With no path it is in
// memory only. A file that cannot be read as written refuses every new request.
class Journal {
 public:
  static constexpr size_t kEntries = 32;
  struct Entry {
    uint64_t id = 0, parent = 0, decided_ms = 0;
    uint8_t hash[16] = {};
    vocab::Phase phase{};
    vocab::Reason reason{};
  };
  explicit Journal(const char* path = nullptr) noexcept;
  Entry* find(uint64_t id) noexcept;
  Entry* add(uint64_t id) noexcept;  // the oldest is forgotten
  bool save() noexcept;
  uint64_t highest() const noexcept { return highest_; }
  bool broken() const noexcept { return broken_; }
  Entry* entries() noexcept { return e_; }

 private:
  char path_[512] = {};
  Entry e_[kEntries];
  uint64_t highest_ = 0;
  uint32_t next_ = 0;
  bool broken_ = false;
};

struct ChairConfig {
  const char* chair_id = "chair";
  uint64_t boot = 1;
  vocab::Source source = vocab::Source::live_;
  uint8_t vocab_hash[32];
  uint32_t state_ms = 100;
  uint32_t lifetime_limit_ms = 5000;  // a request lives no longer, whatever it says
  uint32_t question_ms = 15000;
  uint32_t scopes = 7;  // bit 0 read, 1 wish, 2 pictures
  // A spoken go, start or consent to movement. Only a simulated chair may set this.
  bool voice_moves = false;
  ChairConfig() noexcept;
};

class ChairSide {
 public:
  ChairSide(Port& port, Journal& journal, const ChairConfig& config = {});

  void open(Output& out, uint64_t now_ms) noexcept;  // a new session: sends hello
  void closed(uint64_t now_ms) noexcept;
  // One record or the stop. False: the peer broke the protocol, end the session.
  bool record(const uint8_t* data, size_t len, uint64_t now_ms) noexcept;
  // A snapshot when one is due, an expired question, and at most one picture chunk: call it between records.
  void tick(uint64_t now_ms) noexcept;

  // The readings: write each with the time of ITS sample. The link never makes a sample younger. Only the reading
  // members are taken; the rest of a snapshot is the link's.
  vocab::State& readings() noexcept { return readings_; }
  // The one question, about the request `parent` (0: about none of the phone's); an older one ends.
  bool ask(uint64_t parent, vocab::Question q, uint64_t now_ms) noexcept;
  // What the chair saw of an accepted request. done counts only if observed after the request was taken.
  bool progress(uint64_t request, vocab::Phase phase, vocab::Reason reason, uint64_t observed_ms, uint64_t now_ms) noexcept;
  void fault(vocab::Fault f, uint64_t now_ms) noexcept;
  // The chair no longer asks: the question and the consent with it are over.
  void withdraw(vocab::Reason why, uint64_t now_ms) noexcept { end_question(why, now_ms); }
  // The rules were seen to have the last stop: a second stop receipt says when.
  void rules_stopped(uint64_t rules_ms, uint64_t now_ms) noexcept;
  // Figures for the page, not kept: dropped while records still wait.
  void figures(const vocab::Figures& f, uint64_t now_ms) noexcept;
  // Another phone is paired: nothing of the old one's is repeated to it.
  void forget() noexcept { recent_.n = 0; warning_ = {}, warning_revision_ = 0; }

  bool update_needed() const noexcept { return mismatch_; }
  bool ready() const noexcept { return ready_; }
  bool asking() const noexcept { return has_question_; }
  uint32_t stops() const noexcept { return stops_; }

 private:
  vocab::Record& start(vocab::Record::Body body, uint64_t now) noexcept;
  void send(uint64_t now) noexcept;
  void hello(uint64_t now) noexcept;
  void state(uint64_t now) noexcept;
  void chunk(uint64_t now) noexcept;
  void stop(uint64_t now) noexcept;
  void request(const vocab::Request& r, uint64_t now) noexcept;
  vocab::Reason admit(const vocab::Request& r, uint64_t now) const noexcept;
  void picture(const vocab::PictureRequest& r, uint64_t now) noexcept;
  void fetch() noexcept;
  void decide(Journal::Entry& e, vocab::Phase phase, vocab::Reason reason, uint64_t now) noexcept;
  void receipt(uint64_t id, uint64_t parent, vocab::Phase phase, vocab::Reason reason, uint64_t now) noexcept;
  void end_question(vocab::Reason why, uint64_t now) noexcept;

  Port& port_;
  Journal& journal_;
  const ChairConfig cfg_;
  Output* out_ = nullptr;
  std::unique_ptr<vocab::Record> tx_rec_, rx_rec_;
  std::unique_ptr<uint8_t[]> tx_, picture_;
  vocab::State readings_{};
  List<vocab::Receipt, 8> recent_{};
  List<vocab::Fault, 16> faults_{};
  vocab::Question question_{};
  bool has_question_ = false, ready_ = false, mismatch_ = false, greeted_ = false;
  uint32_t session_ = 0, stops_ = 0, question_id_ = 0, fault_number_ = 0;
  uint64_t tx_seq_ = 0, rx_seq_ = 0, state_number_ = 0, next_state_ms_ = 0;
  Text<32> warning_{};
  uint32_t warning_revision_ = 0;
  // The picture being sent.
  vocab::PictureRequest want_{};
  Picture pic_{};
  size_t pic_at_ = 0;
  bool pic_active_ = false, pic_waiting_ = false;
};

}  // namespace chairlink
