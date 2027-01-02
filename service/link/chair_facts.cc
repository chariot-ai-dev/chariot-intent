#include "chair_facts.hh"

#include <algorithm>
#include <cmath>

#include "chair/numbers.hh"

namespace chairlink {
namespace v = vocab;
namespace N = chair::num;
using v::Reason;

namespace {

constexpr float kStill = 0.05f;             // m/s, rad/s: below it stands, as the rules take it
constexpr uint64_t kControllerQuietMs = 3000;  // MavHealth comes twice a second
constexpr uint64_t kFaultCameMs = 2000, kFaultClearedMs = 60000;  // CH-DES-007, section 9
constexpr uint64_t kMoveSeenMs = 30000;     // a start may wait this long for its effect; then nobody knows
constexpr uint64_t kPaceSeenMs = 2000;      // a wished pace shows in no message
constexpr uint64_t kWishLifetimeMs = 5000;

uint64_t ms(uint64_t ns) noexcept { return ns / 1000000u; }
bool fresh(uint64_t t_ms, uint64_t now, uint64_t age) noexcept { return t_ms && t_ms <= now && now - t_ms <= age; }
bool finite(const chair::PoseAt& p) noexcept {
  return std::isfinite(p.p.x) && std::isfinite(p.p.y) && std::isfinite(p.p.heading) && std::isfinite(p.v) &&
         std::isfinite(p.w);
}
bool stands(chair::Command c) noexcept {
  return c == chair::Command::stop || c == chair::Command::wait || c == chair::Command::hand_over;
}
bool moving_kind(v::WishKind k) noexcept { return k == v::WishKind::go_on_ || k == v::WishKind::resume_plan_; }

}  // namespace

bool ChairFacts::permit_fresh(uint64_t now) const noexcept {
  return fresh(ms(permit_.t_ns), now, std::min<uint64_t>(permit_.valid_ms, 500));
}

void ChairFacts::readings(v::State& s, uint64_t now) const noexcept {
  s.drives = {}, s.brake = {}, s.standstill = {}, s.pace = {}, s.start = {}, s.leg_end = {}, s.fork = {}, s.weather = {};
  s.margin.n = 0;
  // No message of the chair holds may_start, margin, fork or weather: they stay unseen.
  const bool stick = stick_.link && fresh(ms(stick_.t_ns), now, v::kDrivesLifetimeMs);
  if (stick) {
    const chair::Driver d = stick_.driver;
    const v::Driver who = d == chair::Driver::rider || d == chair::Driver::helper ? v::Driver::person_
                          : d == chair::Driver::self                              ? v::Driver::self_
                          : d == chair::Driver::nobody                            ? v::Driver::nobody_
                                                                                  : v::Driver::unset_;
    if (who != v::Driver::unset_) s.drives = {ms(stick_.t_ns), true, who};
    s.brake = {ms(stick_.t_ns), true, stick_.brake_closed ? v::Brake::set_ : v::Brake::released_};
  }
  if (finite(pose_) && fresh(ms(pose_.t_ns), now, v::kStandstillLifetimeMs))
    s.standstill = {ms(pose_.t_ns), true, std::fabs(pose_.v) < kStill && std::fabs(pose_.w) < kStill};
  if (!permit_fresh(now)) return;
  const uint64_t at = ms(permit_.t_ns);
  // The permission speaks of the chair's own driving. While a person drives, or nobody knows who does, a "stand" of
  // the rules would read as a chair that stands: so it is not said.
  const bool self = s.drives.valid && s.drives.who == v::Driver::self_;
  const bool idle = s.drives.valid && s.drives.who == v::Driver::nobody_ && s.standstill.valid && s.standstill.still;
  if (self || idle) {
    v::Pace p = v::Pace::unset_;
    const float most = permit_.v_max;
    if (stands(permit_.command)) p = v::Pace::stand_;
    else if (permit_.command == chair::Command::creep) p = v::Pace::creep_;
    else if (permit_.command == chair::Command::slow) p = v::Pace::slow_;
    else if (std::isfinite(most))
      p = most <= 0 ? v::Pace::stand_
          : most <= float(N::speed_creep) ? v::Pace::creep_
          : most <= float(N::speed_slow)  ? v::Pace::slow_
                                          : v::Pace::free_;
    if (p != v::Pace::unset_) s.pace = {at, true, p};
  }
  if (permit_.command == chair::Command::hand_over) {
    v::End e = v::End::unset_;
    switch (permit_.reason) {
      case chair::Reason::crossing: e = v::End::crossing_; break;
      case chair::Reason::road: e = v::End::road_; break;
      case chair::Reason::unknown_ground: e = v::End::unknown_; break;
      case chair::Reason::step: e = v::End::over_edge_; break;
      case chair::Reason::no_room: e = v::End::no_room_; break;
      case chair::Reason::thing: e = v::End::near_; break;
      case chair::Reason::person: e = v::End::person_; break;
      case chair::Reason::asked: e = v::End::stop_; break;
      default: break;  // brake, arrived, a fault: the vocabulary has no word that means only that
    }
    if (e != v::End::unset_) s.leg_end = {at, true, e};
  }
}

bool ChairFacts::figures(v::Figures& f, uint64_t now) const noexcept {
  f = {};
  if (!finite(pose_) || !fresh(ms(pose_.t_ns), now, v::kStandstillLifetimeMs)) return false;
  f.sample_ms = ms(pose_.t_ns);
  f.speed_mps = pose_.v;
  f.pose_x = static_cast<float>(pose_.p.x);
  f.pose_y = static_cast<float>(pose_.p.y);
  f.pose_heading = static_cast<float>(pose_.p.heading);
  // 0 would read as an empty battery or no energy: what is not known is said with what cannot be.
  f.battery_percent = battery_ >= 0 && battery_ <= 100 && fresh(battery_ms_, now, kControllerQuietMs)
                          ? static_cast<uint32_t>(battery_)
                          : kBatteryUnknown;
  f.usable_wh = kWhUnknown;  // nothing on the chair says it
  f.profile_revision = N::kVersion;
  f.step_auto_mm = static_cast<uint32_t>(std::lround(N::step_self * 1000));
  f.step_manual_mm = static_cast<uint32_t>(std::lround(N::step_rider * 1000));
  const chair::Pose2 to_chair = chair::inverse(pose_.p);
  const auto put = [&](auto& list, double x, double y) {
    const chair::Pose2 p = chair::compose(to_chair, {x, y, 0});
    if (!std::isfinite(p.x) || !std::isfinite(p.y)) return;
    if (v::Point* at = list.add()) *at = {static_cast<float>(p.x), static_cast<float>(p.y)};
  };
  if (plan_.epoch == pose_.epoch && fresh(ms(plan_.t_ns), now, uint64_t(N::plan_age_max * 1000)) &&
      (plan_.result == chair::PlanResult::good || plan_.result == chair::PlanResult::stop))
    for (uint32_t i = 0; i < plan_.n_way && i < plan_.way.size(); i++) put(f.path, plan_.way[i].x, plan_.way[i].y);
  if (tracks_.epoch == pose_.epoch && fresh(ms(tracks_.t_ns), now, uint64_t(N::view_age_stop * 1000)))
    for (uint32_t i = 0; i < tracks_.n && i < tracks_.t.size(); i++) {
      const chair::Track& t = tracks_.t[i];
      if (t.kind == chair::TrackKind::person) put(f.people, t.x, t.y);
      else put(f.objects, t.x, t.y);
    }
  return true;
}

bool ChairFacts::fault(v::Fault& out, uint64_t now) noexcept {
  const bool heard = fresh(link_ms_, now, kControllerQuietMs);
  const uint64_t step = fault_seen_ms_ && now > fault_seen_ms_ ? now - fault_seen_ms_ : 0;
  fault_seen_ms_ = now;
  v::FaultEvent event = v::FaultEvent::unset_;
  if (!heard) {
    bad_since_ = 0;  // a silent source neither raises nor clears
    if (active_ && !said_silent_) said_silent_ = true, event = v::FaultEvent::silent_;
  } else if (!link_up_) {
    good_ms_ = 0;
    said_silent_ = false;
    if (!active_) {
      if (!bad_since_) bad_since_ = now;
      if (now - bad_since_ >= kFaultCameMs) active_ = true, gone_good_ = false, episode_++, event = v::FaultEvent::came_;
    } else if (gone_good_) {
      gone_good_ = false, event = v::FaultEvent::back_;
    }
  } else {
    bad_since_ = 0;
    said_silent_ = false;
    if (active_) {
      gone_good_ = true;
      good_ms_ += step;
      if (good_ms_ >= kFaultClearedMs) active_ = false, event = v::FaultEvent::cleared_;
    }
  }
  if (event == v::FaultEvent::unset_) return false;
  out = {};
  out.system = v::FaultSystem::vehicle_network_;
  out.episode = episode_;
  out.event = event;
  out.weight = v::FaultWeight::now_;
  out.drive = v::FaultDrive::unknown_;  // what Linux cannot hear, it cannot judge
  out.observed_ms = now;
  return true;
}

chair::Wish ChairFacts::make(chair::WishKind kind, uint64_t t_ms, uint32_t valid_ms, uint32_t source) noexcept {
  chair::Wish w;
  if (++seq_ == 0) ++seq_;
  w.seq = seq_;
  w.t_ns = t_ms * 1000000u;
  w.valid_ms = valid_ms;
  w.source = source;
  w.kind = kind;
  return w;
}

Reason ChairFacts::wish(const v::Request& r, uint64_t now, Wishes& out) noexcept {
  out.n = 0;
  if (r.what != v::Request::What::wish_) return Reason::not_possible_;
  // Rules that do not speak do not hear either.
  if (!permit_fresh(now)) return Reason::not_possible_;
  chair::WishKind k[3];
  uint32_t n = 0;
  using K = chair::WishKind;
  switch (r.wish.kind) {
    case v::WishKind::go_on_: k[n++] = K::go; break;
    case v::WishKind::resume_plan_: k[n++] = K::resume; break;
    case v::WishKind::set_pace_:
      // The chair knows only faster and slower, in three steps: from either end to the wished one.
      if (r.wish.pace == v::WishPace::easy_) k[n++] = K::slower, k[n++] = K::slower;
      else if (r.wish.pace == v::WishPace::brisk_) k[n++] = K::faster, k[n++] = K::faster;
      else if (r.wish.pace == v::WishPace::normal_) k[n++] = K::slower, k[n++] = K::slower, k[n++] = K::faster;
      break;
    case v::WishKind::turn_at_:
      if (r.wish.way == v::Way::left_) k[n++] = K::left;
      if (r.wish.way == v::Way::right_) k[n++] = K::right;
      break;
    // park_at: the chair's wish wants a place in its own frame, and the link has no way to make one of "ahead" or of
    // a point on a picture. what_around: nothing on the chair answers it.
    default: break;
  }
  if (!n) return Reason::not_possible_;
  const uint64_t t = std::min(r.created_ms, now);  // not from the future: the rules would not hear it
  const uint32_t life = static_cast<uint32_t>(std::min<uint64_t>(r.lifetime_ms, kWishLifetimeMs));
  const uint32_t source = r.origin == v::Origin::touch_ ? 1 : 2;
  for (uint32_t i = 0; i < n; i++) out.w[out.n++] = make(k[i], t, life, source);
  // The oldest place is taken over when all are full.
  Pending* slot = &pending_[0];
  for (Pending& p : pending_)
    if (p.since_ms < slot->since_ms || !p.request) {
      slot = &p;
      if (!p.request) break;
    }
  *slot = {r.id, now, r.wish.kind, false};
  return Reason::unset_;
}

chair::Wish ChairFacts::stop(uint64_t now) noexcept {
  for (Pending& p : pending_) p = {};
  stop_ms_ = now;
  return make(chair::WishKind::stop, now, 1000, 1);
}

bool ChairFacts::answer(bool agree, uint64_t now, chair::Wish& out) noexcept {
  if (!asking(now)) return false;
  out = make(agree ? chair::WishKind::yes : chair::WishKind::no, now, 1000, 1);
  return true;
}

bool ChairFacts::cancel(uint64_t request, uint64_t now, chair::Wish& out) noexcept {
  for (Pending& p : pending_)
    if (p.request == request && request) {
      const bool moves = moving_kind(p.kind);
      p = {};
      if (!moves) return false;
      out = make(chair::WishKind::stop, now, 1000, 1);
      return true;
    }
  return false;
}

bool ChairFacts::revoke(uint64_t now, chair::Wish& out) noexcept {
  bool moves = false;
  for (Pending& p : pending_) {
    moves |= p.request && moving_kind(p.kind);
    p = {};
  }
  if (moves) out = make(chair::WishKind::stop, now, 1000, 1);
  return moves;
}

bool ChairFacts::progress(Progress& out, uint64_t now) noexcept {
  const bool stick = stick_.link && fresh(ms(stick_.t_ns), now, v::kDrivesLifetimeMs);
  const bool pose = finite(pose_) && fresh(ms(pose_.t_ns), now, v::kStandstillLifetimeMs);
  for (Pending& p : pending_) {
    if (!p.request) continue;
    const auto say = [&](v::Phase phase, Reason reason, uint64_t observed) {
      out = {p.request, observed, phase, reason};
      if (phase == v::Phase::executing_) p.executing = true;
      else p = {};
      return true;
    };
    if (moving_kind(p.kind)) {
      // Only what was observed after the request counts.
      const bool self = stick && ms(stick_.t_ns) > p.since_ms && stick_.driver == chair::Driver::self;
      if (self && pose && ms(pose_.t_ns) > p.since_ms && std::fabs(pose_.v) >= kStill)
        return say(v::Phase::done_, Reason::unset_, ms(pose_.t_ns));
      if (p.executing && stick && (stick_.driver == chair::Driver::rider || stick_.driver == chair::Driver::helper))
        return say(v::Phase::failed_, Reason::taken_over_, now);
      if (!p.executing && permit_fresh(now) && ms(permit_.t_ns) > p.since_ms && !stands(permit_.command) &&
          permit_.v_max > 0)
        return say(v::Phase::executing_, Reason::unset_, ms(permit_.t_ns));
      if (now - p.since_ms >= kMoveSeenMs) return say(v::Phase::unknown_, Reason::unset_, now);
    } else if (now - p.since_ms >= kPaceSeenMs) {
      return say(v::Phase::unknown_, Reason::unset_, now);
    }
  }
  return false;
}

bool ChairFacts::stop_seen(uint64_t& rules_ms, uint64_t now) noexcept {
  if (!stop_ms_ || !permit_fresh(now) || ms(permit_.t_ns) <= stop_ms_ || !stands(permit_.command)) return false;
  stop_ms_ = 0;
  rules_ms = ms(permit_.t_ns);
  return true;
}

bool ChairFacts::asking(uint64_t now) const noexcept {
  return permit_fresh(now) && permit_.command == chair::Command::wait && permit_.reason == chair::Reason::asked;
}

bool ChairFacts::question(v::Question& out, uint64_t now) noexcept {
  const bool ask = asking(now);
  const bool begins = ask && !asked_;
  asked_ = ask;
  if (!begins) return false;
  out = {};
  out.kind = v::QuestionKind::park_;  // the one thing the rules wait on a yes for and say so in the permission
  return true;
}

}  // namespace chairlink
