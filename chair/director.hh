// director.hh: what the chair may do now, as one permission that expires.
//
//   rules::Director d;
//   chair::Permit p = d.step(now_ns, pose, map, tracks, nears, stick, wish);      // ten times a second, five at least
//
// The facts adapter (facts.hh) says what is so, the rules (rules/*.llp, compiled into program.hh) decide, and the table in commands.hh says what a fired rule
// means. Here the tick's fired rules become one permission: who has the controls says how the chair moves, every hold and limit takes away from it, whoever
// says it, and without this tick's `paced` nothing moves.
//
// What others may rely on:
//   generation rises with every new start, every new place and every parking manoeuvre; never while the chair only waits. It begins with the clock's seconds,
//   so that a start after this program was started anew is newer than all before.
//   hand_over stays until the next start, or until a person drives. wait with reason asked: it has asked, and wants a yes or a no.
//   A new Director, or one that lost its way, gives no permission until a person says so again (CH-REQ-02).
#pragma once
#include <algorithm>
#include <cstdint>

#include "chair/facts.hh"

namespace rules {

class Director {
  public:
    explicit Director(const Settings& s = {}) : facts_(s), play_(all::kImage) {}
    Director(const Director&) = delete;
    Director& operator=(const Director&) = delete;

    chair::Permit step(uint64_t now, const chair::PoseAt& pose, const chair::MapView& map, const chair::Tracks& tracks, const chair::Nears& nears,
                       const chair::Stick& stick, const chair::Wish& wish) {
        const In in{now, pose, map, tracks, nears, stick, wish};
        const Facts& f = facts_.read(in, play_, moved_);
        if (facts_.stop) play_.stop();
        play_.tick(f);
        if (play_.faults()) { play_.restart(); ++faults_; ended_ = true; end_ = {chair::Command::hand_over, chair::Reason::fault, chair::Side::any}; n_ = 0; return give(now, end_, 0); }
        n_ = play_.count();
        return mean(now);
    }

    // For the display, the voice and the log.
    const Play& play() const { return play_; }
    const Adapter& facts() const { return facts_; }
    int fired() const { return n_; }                   // rules fired in the last tick: play().fired()[0 …)
    uint32_t faults() const { return faults_; }

  private:
    struct Say { chair::Command command = chair::Command::stop; chair::Reason reason = chair::Reason::none; chair::Side side = chair::Side::any; };

    chair::Permit mean(uint64_t now) {
        Say drive, hold, limit, pass;
        bool drives = false, holds = false, passes = false, paced = false;
        int held = 0, driver = -1;
        double cap = 0;
        double most = 1e9;
        if (facts_.by_hand()) ended_ = false;
        for (int i = 0; i < play_.count(); ++i) {
            const Fired& q = play_.fired()[i];
            const Row* w = row(q);
            if (!w) continue;
            const Say s{w->command, reason_of(q, *w), side_of(q, *w)};
            switch (w->act) {
                case Act::drive: if (!drives || q.member < driver) { drives = true; drive = s; driver = q.member; } break;      // one member has the controls, so there is one
                case Act::asks:
                case Act::hold: if (const int h = weight(s); h > held) { holds = true; held = h; hold = s; } break;
                case Act::limit: { const double v = s.command == chair::Command::creep ? N::speed_creep : N::speed_slow; if (v < most) { most = v; limit = s; } break; }
                case Act::pass: passes = true; pass = s; break;
                case Act::pace: {
                    const char* p = word(q, 'P');
                    paced = true;
                    cap = same(p, "normal") ? N::speed_max : same(p, "slow") ? N::speed_slow : same(p, "creep") ? N::speed_creep : 0;
                    break;
                }
                case Act::begin: next(now); ended_ = false; break;
                case Act::park_begin: next(now); leg_ = 0; facts_.begins_piece(); break;
                case Act::park_mend: ++leg_; facts_.begins_piece(); break;
                case Act::park_end: facts_.parked(); break;
                case Act::end: ended_ = true; end_ = s; break;
                case Act::off: ended_ = false; break;
                case Act::silent: break;
            }
        }
        if (ended_) return give(now, end_, 0);
        if (holds && hold.command == chair::Command::wait && !On::is(play_)) return give(now, hold, 0);      // it may look and ask before it has been started
        if (!On::is(play_)) return give(now, {chair::Command::stop, chair::Reason::asked, chair::Side::any}, 0);
        if (!paced || !(cap > 0)) return give(now, {chair::Command::stop, paced ? chair::Reason::fault : chair::Reason::none, chair::Side::any}, 0);
        if (holds) {
            if (hold.command == chair::Command::yield && drives && driver != kPark) return give(now, hold, std::min({cap, most, N::speed_slow}));      // a little aside, or back
            if (hold.command == chair::Command::yield) hold.command = chair::Command::wait;
            return give(now, hold, 0);
        }
        if (!drives) return give(now, {chair::Command::wait, chair::Reason::none, chair::Side::any}, 0);      // the controls are on their way from one to another
        const double wish = driver == kPark ? N::speed_slow : facts_.wished();
        double v = std::min({wish, cap, most});
        if (drive.command == chair::Command::creep) v = std::min(v, N::speed_creep);
        if (drive.command == chair::Command::slow) v = std::min(v, N::speed_slow);
        if (passes && drive.command == chair::Command::go) { drive.command = pass.command; drive.side = pass.side; drive.reason = pass.reason; }
        if (drive.command == chair::Command::go && std::min(cap, most) < wish) {      // slower than the person wished: that is the word, and why
            drive.command = v <= N::speed_creep ? chair::Command::creep : chair::Command::slow;
            drive.reason = most <= cap ? limit.reason : chair::Reason::fault;
        }
        return give(now, drive, v, driver, most <= N::speed_creep ? N::person_stop : most <= N::speed_slow ? N::person_creep : N::person_slow);
    }
    static int weight(const Say& s) {                  // which of two holds is said
        if (s.reason == chair::Reason::traffic) return 5;
        return s.command == chair::Command::stop ? 4 : s.reason == chair::Reason::asked ? 3 : s.command == chair::Command::wait ? 2 : 1;
    }
    void next(uint64_t now) { generation_ = std::max(generation_ + 1, uint32_t(now / 1000000000ull)); }

    chair::Permit give(uint64_t now, const Say& s, double v, int driver = -1, double room = N::person_slow) {
        chair::Permit p;
        p.seq = ++seq_; p.t_ns = now; p.valid_ms = uint32_t(N::permit_age_max * 1000); p.generation = generation_;
        p.command = s.command; p.reason = s.reason; p.side = s.side; p.v_max = float(std::min(v, N::speed_max)); p.room = float(room);
        if (!ParkIdle::is(play_)) { p.has_goal = facts_.has_place; p.goal = facts_.place; p.leg = leg_; }
        else if (facts_.has_goal) { p.has_goal = true; p.goal = facts_.goal; }
        else if (facts_.goes_onward()) { p.has_goal = true; p.goal = facts_.onward; }
        if (driver == kStream) { const int j = Joins::which(play_), g = Follows::which(play_); p.target = facts_.leader(j >= 0 ? j : g); }
        moved_ = v > 0;
        return p;
    }

    Adapter facts_;
    Play play_;
    uint32_t seq_ = 0, generation_ = 0, leg_ = 0, faults_ = 0;
    bool ended_ = false, moved_ = false;
    int n_ = 0;
    Say end_;
};

}  // namespace rules
