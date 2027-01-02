// The link's core: what the chair's messages say, as the records of CH-IF-002, and a phone's request as the chair's own
// wish. No Theia, no I/O, no clock: time is passed in, CLOCK_MONOTONIC in ms. What is missing, old, from the future or
// no number gives an invalid reading, never a friendly one. Nothing is allocated.
#pragma once
#include "chair/chair.hh"
#include "contract/gen/chair_link.hh"

namespace chairlink {

// In Figures: not known (CH-IF-002). A 0 left on the wire reads as a real 0.
constexpr uint32_t kBatteryUnknown = 255;
constexpr float kWhUnknown = -1.0f;

// The chair's wishes that one request turns into, in their order.
struct Wishes {
  uint32_t n = 0;
  chair::Wish w[4];
};

struct Progress {
  uint64_t request = 0, observed_ms = 0;
  vocab::Phase phase{};
  vocab::Reason reason{};
};

class ChairFacts {
 public:
  // seq_base: where the wishes' numbers start. Take the time of the start, so that a number is not used again after a
  // restart: a wish with the number of the one before it is not heard.
  explicit ChairFacts(uint32_t seq_base) noexcept : seq_(seq_base) {}

  // The newest of each message.
  void pose(const chair::PoseAt& p) noexcept { pose_ = p; }
  void stick(const chair::Stick& s) noexcept { stick_ = s; }
  void permit(const chair::Permit& p) noexcept { permit_ = p; }
  void tracks(const chair::Tracks& t) noexcept { tracks_ = t; }
  void plan(const chair::Plan& p) noexcept { plan_ = p; }
  // From the controller's connector: whether its link is up, and the battery (percent; below 0: unknown).
  void controller(bool up, uint64_t heard_ms) noexcept { link_up_ = up, link_ms_ = heard_ms; }
  void battery(int percent, uint64_t sample_ms) noexcept { battery_ = percent, battery_ms_ = sample_ms; }

  // Only the reading members are written.
  void readings(vocab::State& out, uint64_t now_ms) const noexcept;
  // False without a fresh pose: then there are no figures.
  bool figures(vocab::Figures& out, uint64_t now_ms) const noexcept;
  // The next fault event, if there is one. Call until false.
  bool fault(vocab::Fault& out, uint64_t now_ms) noexcept;

  // A request's wish. unset_: `out` is to be published; else why not, and nothing is.
  vocab::Reason wish(const vocab::Request& r, uint64_t now_ms, Wishes& out) noexcept;
  chair::Wish stop(uint64_t now_ms) noexcept;  // forgets what was under way
  // A yes or no to the chair's question. False: the chair does not ask (any more), so nothing is said.
  bool answer(bool agree, uint64_t now_ms, chair::Wish& out) noexcept;
  // A request was taken back. True: `out` (a stop) is to be published.
  bool cancel(uint64_t request, uint64_t now_ms, chair::Wish& out) noexcept;
  // The phone is gone for good (unpaired): true with a stop if a wish of its is still waiting to take effect.
  bool revoke(uint64_t now_ms, chair::Wish& out) noexcept;

  // What was seen of accepted requests. Call until false.
  bool progress(Progress& out, uint64_t now_ms) noexcept;
  // True once when the rules are seen to stand the chair after the last stop().
  bool stop_seen(uint64_t& rules_ms, uint64_t now_ms) noexcept;
  // The chair asks (the rules' permission says so).
  bool asking(uint64_t now_ms) const noexcept;
  // True once for each time the chair begins to ask.
  bool question(vocab::Question& out, uint64_t now_ms) noexcept;

 private:
  struct Pending {
    uint64_t request = 0, since_ms = 0;
    vocab::WishKind kind{};
    bool executing = false;
  };
  chair::Wish make(chair::WishKind kind, uint64_t t_ms, uint32_t valid_ms, uint32_t source) noexcept;
  bool permit_fresh(uint64_t now_ms) const noexcept;

  chair::PoseAt pose_;
  chair::Stick stick_;
  chair::Permit permit_;
  chair::Tracks tracks_;
  chair::Plan plan_;
  uint64_t link_ms_ = 0, battery_ms_ = 0, stop_ms_ = 0;
  bool link_up_ = false, asked_ = false;
  int battery_ = -1;
  uint32_t seq_;
  Pending pending_[8];
  // The one fault with a source: the network to the controller.
  uint64_t bad_since_ = 0, good_ms_ = 0, fault_seen_ms_ = 0;
  uint32_t episode_ = 0;
  bool active_ = false, gone_good_ = false, said_silent_ = false;
};

}  // namespace chairlink
