#include "chair_side.hh"

#include <fcntl.h>
#include <openssl/sha.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <cstring>

namespace chairlink {
namespace v = vocab;
using v::Phase;
using v::Reason;

namespace {

bool pending(Phase p) noexcept {
  return p == Phase::sent_ || p == Phase::asking_ || p == Phase::accepted_ || p == Phase::executing_;
}

struct Saved {
  char magic[4];
  uint32_t next;
  uint64_t highest;
  Journal::Entry e[Journal::kEntries];
  uint8_t sum[32];
};

}  // namespace

Journal::Journal(const char* path) noexcept {
  if (!path) return;
  if (snprintf(path_, sizeof path_, "%s", path) >= static_cast<int>(sizeof path_) - 4) {
    broken_ = true;
    return;
  }
  const int fd = open(path_, O_RDONLY | O_CLOEXEC);
  if (fd < 0) {
    broken_ = errno != ENOENT;  // none yet is a new pairing; one that cannot be read is not
    return;
  }
  Saved s;
  uint8_t sum[32];
  broken_ = read(fd, &s, sizeof s) != static_cast<ssize_t>(sizeof s) || memcmp(s.magic, "CLJ1", 4) != 0;
  close(fd);
  if (!broken_) {
    SHA256(reinterpret_cast<const uint8_t*>(&s), offsetof(Saved, sum), sum);
    broken_ = memcmp(sum, s.sum, 32) != 0;
  }
  if (broken_) return;
  next_ = s.next % kEntries;
  highest_ = s.highest;
  memcpy(e_, s.e, sizeof e_);
  // What was under way when the process ended is not known to have happened.
  for (Entry& e : e_)
    if (e.id && pending(e.phase)) e.phase = Phase::unknown_;
}

Journal::Entry* Journal::find(uint64_t id) noexcept {
  for (Entry& e : e_)
    if (id && e.id == id) return &e;
  return nullptr;
}

Journal::Entry* Journal::add(uint64_t id) noexcept {
  Entry& e = e_[next_];
  next_ = (next_ + 1) % kEntries;
  e = Entry{};
  e.id = id;
  highest_ = id;
  return &e;
}

bool Journal::save() noexcept {
  if (broken_) return false;
  if (!path_[0]) return true;
  Saved s;
  memset(static_cast<void*>(&s), 0, sizeof s);
  memcpy(s.magic, "CLJ1", 4);
  s.next = next_;
  s.highest = highest_;
  memcpy(s.e, e_, sizeof e_);
  SHA256(reinterpret_cast<const uint8_t*>(&s), offsetof(Saved, sum), s.sum);
  char tmp[sizeof path_ + 4];
  snprintf(tmp, sizeof tmp, "%s.new", path_);
  const int fd = open(tmp, O_WRONLY | O_CREAT | O_TRUNC | O_CLOEXEC, 0600);
  if (fd < 0) return false;
  const bool ok = write(fd, &s, sizeof s) == static_cast<ssize_t>(sizeof s) && fsync(fd) == 0;
  close(fd);
  if (!ok || rename(tmp, path_) != 0) return false;
  // The new name too must survive a loss of power.
  char* slash = strrchr(tmp, '/');
  if (slash) *slash = '\0';
  const int dir = open(slash ? tmp : ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
  if (dir < 0) return false;
  const bool kept = fsync(dir) == 0;
  close(dir);
  return kept;
}

ChairConfig::ChairConfig() noexcept { memcpy(vocab_hash, v::kVocabHash, 32); }

ChairSide::ChairSide(Port& port, Journal& journal, const ChairConfig& config)
    : port_(port),
      journal_(journal),
      cfg_(config),
      tx_rec_(std::make_unique<v::Record>()),
      rx_rec_(std::make_unique<v::Record>()),
      tx_(std::make_unique<uint8_t[]>(v::kMaxRecord)),
      picture_(std::make_unique<uint8_t[]>(kMaxPictureBytes)) {}

v::Record& ChairSide::start(v::Record::Body body, uint64_t now) noexcept {
  v::Record& r = *tx_rec_;
  memset(static_cast<void*>(&r), 0, sizeof r);
  r.boot = cfg_.boot;
  r.session = session_;
  r.send_ms = now;
  r.body = body;
  return r;
}

void ChairSide::send(uint64_t) noexcept {
  if (!out_) return;
  tx_rec_->seq = tx_seq_ + 1;
  pb::Writer w(tx_.get(), v::kMaxRecord);
  v::encode(w, *tx_rec_);
  if (!w.bad && out_->send(tx_.get(), w.n)) tx_seq_++;
}

void ChairSide::open(Output& out, uint64_t now) noexcept {
  closed(now);
  out_ = &out;
  session_++;
  tx_seq_ = rx_seq_ = 0;
  stops_ = 0;  // "in this session"
  hello(now);
}

void ChairSide::closed(uint64_t now) noexcept {
  out_ = nullptr;
  ready_ = mismatch_ = greeted_ = pic_active_ = false;
  end_question(Reason::link_lost_, now);
}

void ChairSide::hello(uint64_t now) noexcept {
  v::Record& r = start(v::Record::Body::hello_, now);
  v::Hello& h = r.hello;
  h.base_version = 1;
  h.vocab_major = v::kVersionMajor;
  h.vocab_minor = v::kVersionMinor;
  h.vocab_hash.set(cfg_.vocab_hash, 32);
  h.chair_id.set(cfg_.chair_id, strnlen(cfg_.chair_id, 32));
  h.boot = cfg_.boot;
  h.session = session_;
  h.scopes = cfg_.scopes;
  h.grant_expiry_ms = now + 3600000;
  send(now);
}

bool ChairSide::record(const uint8_t* data, size_t len, uint64_t now) noexcept {
  // Stop first: it needs a paired phone and nothing more.
  if (len == 1 && data[0] == v::kStopByte) {
    stop(now);
    return true;
  }
  v::Record& r = *rx_rec_;
  if (len > kMaxRecordBytes || !v::decode(pb::Reader(data, len), r, !ready_)) return false;
  if (r.boot != cfg_.boot || r.session != session_ || r.seq != rx_seq_ + 1) return false;
  rx_seq_++;
  if (r.body == v::Record::Body::clock_) {
    const v::Clock probe = r.clock;
    v::Clock& c = start(v::Record::Body::clock_, now).clock;
    c.probe = probe.probe;
    c.phone_send_ms = probe.phone_send_ms;
    c.chair_receive_ms = c.chair_send_ms = now;
    send(now);
    return true;
  }
  if (r.body == v::Record::Body::hello_) {
    if (greeted_) return false;
    greeted_ = true;
    const v::Hello& h = r.hello;
    if (h.boot != cfg_.boot || h.session != session_) return false;
    ready_ = h.base_version == 1 && h.vocab_hash.len == 32 && memcmp(h.vocab_hash.data, cfg_.vocab_hash, 32) == 0;
    mismatch_ = !ready_;
    next_state_ms_ = now;
    return true;
  }
  if (mismatch_) return true;  // update needed: only clock and stop
  if (!ready_) return false;
  switch (r.body) {
    case v::Record::Body::request_:
      request(r.request, now);
      return true;
    case v::Record::Body::weather_: {
      const v::Weather& w = r.weather;
      const bool same = w.warning.len == warning_.len && memcmp(w.warning.data, warning_.data, warning_.len) == 0;
      if (same && w.revision <= warning_revision_) return true;  // an older word changes nothing
      warning_ = w.warning;
      warning_revision_ = w.revision;
      port_.weather(w);
      return true;
    }
    case v::Record::Body::picture_request_:
      picture(r.picture_request, now);
      return true;
    default:
      return false;  // the chair's own records, or none
  }
}

void ChairSide::stop(uint64_t now) noexcept {
  port_.stop();
  stops_++;
  end_question(Reason::stopped_, now);
  for (size_t i = 0; i < Journal::kEntries; i++) {
    Journal::Entry& e = journal_.entries()[i];
    if (e.id && pending(e.phase)) decide(e, Phase::failed_, Reason::stopped_, now);
  }
  v::StopReceipt& s = start(v::Record::Body::stop_receipt_, now).stop_receipt;
  s.count = stops_;
  s.rules_ms = 0;  // not yet seen in the rules: rules_stopped() says when
  send(now);
}

void ChairSide::rules_stopped(uint64_t rules_ms, uint64_t now) noexcept {
  if (!out_ || !stops_) return;
  v::StopReceipt& s = start(v::Record::Body::stop_receipt_, now).stop_receipt;
  s.count = stops_;
  s.rules_ms = rules_ms;
  send(now);
}

void ChairSide::figures(const v::Figures& f, uint64_t now) noexcept {
  if (!ready_ || !out_ || out_->congested()) return;
  v::Figures& x = start(v::Record::Body::figures_, now).figures;
  x = f;
  x.state_number = state_number_;
  send(now);
}

void ChairSide::receipt(uint64_t id, uint64_t parent, Phase phase, Reason reason, uint64_t now) noexcept {
  v::Receipt rc{};
  rc.request = id;
  rc.parent = parent;
  rc.phase = phase;
  rc.reason = reason;
  rc.time_ms = now;
  rc.state_number = state_number_;
  if (recent_.n == 8) memmove(recent_.at, recent_.at + 1, 7 * sizeof rc), recent_.n--;
  *recent_.add() = rc;
  start(v::Record::Body::receipt_, now).receipt = rc;
  send(now);
}

void ChairSide::decide(Journal::Entry& e, Phase phase, Reason reason, uint64_t now) noexcept {
  e.phase = phase;
  e.reason = reason;
  e.decided_ms = now;
  journal_.save();  // a phase that cannot be kept reads as unknown after a restart
  receipt(e.id, e.parent, phase, reason, now);
}

// What makes a new request refused before the chair hears of it.
Reason ChairSide::admit(const v::Request& r, uint64_t now) const noexcept {
  const uint64_t life = r.lifetime_ms < cfg_.lifetime_limit_ms ? r.lifetime_ms : cfg_.lifetime_limit_ms;
  // An age nobody knows is too old: a time from the future, beyond what the phone says it is unsure of.
  if (r.uncertainty_ms > life || r.created_ms > now + r.uncertainty_ms) return Reason::too_old_;
  const uint64_t age = now > r.created_ms ? now - r.created_ms : 0;
  if (age + r.uncertainty_ms > life) return Reason::too_old_;
  if (!(cfg_.scopes & 2)) return Reason::not_allowed_;
  // Whatever is not a touch is a voice. Spoken movement is for a simulated chair alone.
  if (r.origin != v::Origin::touch_ && !cfg_.voice_moves) {
    const bool moves = (r.what == v::Request::What::answer_ && r.answer.answer == v::AnswerWord::agree_) ||
                       (r.what == v::Request::What::wish_ &&
                        (r.wish.kind == v::WishKind::go_on_ || r.wish.kind == v::WishKind::resume_plan_ ||
                         r.wish.kind == v::WishKind::turn_at_ || r.wish.kind == v::WishKind::park_at_));
    if (moves) return Reason::not_allowed_;
  }
  if (r.what != v::Request::What::wish_) return Reason::unset_;
  const v::Wish& w = r.wish;
  switch (w.kind) {
    case v::WishKind::set_pace_:
      return w.pace == v::WishPace::unset_ ? Reason::not_possible_ : Reason::unset_;
    case v::WishKind::turn_at_: {
      // Only the fork the phone meant, while it is still the one ahead, and only a way it has.
      const v::ForkReading& f = readings_.fork;
      const bool fresh = f.valid && now <= f.sample_ms + v::kForkLifetimeMs && f.id == w.fork;
      const bool has = (w.way == v::Way::left_ && f.left) || (w.way == v::Way::right_ && f.right) ||
                       (w.way == v::Way::straight_ && f.straight);
      return fresh && has ? Reason::unset_ : Reason::not_possible_;
    }
    case v::WishKind::park_at_:
      if (w.spot == v::Spot::unset_ || w.stand == v::Stand::unset_) return Reason::not_possible_;
      if (w.spot == v::Spot::touched_ && !(w.egg && w.x >= 0 && w.x <= 1 && w.y >= 0 && w.y <= 1))
        return Reason::not_possible_;
      return Reason::unset_;
    case v::WishKind::unset_:
      return Reason::not_possible_;
    default:
      return Reason::unset_;
  }
}

void ChairSide::request(const v::Request& r, uint64_t now) noexcept {
  // "The same again" means the same bytes of the request, however they were wrapped.
  uint8_t canon[256], sum[32];
  pb::Writer w(canon, sizeof canon);
  v::encode(w, r);
  if (w.bad) return;
  SHA256(canon, w.n, sum);
  const uint64_t parent = r.what == v::Request::What::answer_ ? r.answer.parent
                          : r.what == v::Request::What::cancel_ ? r.cancel.request
                                                                : 0;
  if (Journal::Entry* old = journal_.find(r.id)) {
    if (memcmp(old->hash, sum, 16) == 0) return receipt(old->id, old->parent, old->phase, old->reason, now);
    return receipt(r.id, parent, Phase::refused_, Reason::changed_, now);
  }
  if (journal_.broken()) return receipt(r.id, parent, Phase::refused_, Reason::storage_, now);
  if (r.id == 0 || r.id <= journal_.highest()) return receipt(r.id, parent, Phase::refused_, Reason::old_number_, now);
  Journal::Entry* e = journal_.add(r.id);
  e->parent = parent;
  memcpy(e->hash, sum, 16);
  e->phase = Phase::sent_;
  e->decided_ms = now;
  // On disk before anything is done.
  if (!journal_.save()) return decide(*e, Phase::refused_, Reason::storage_, now);
  const Reason no = admit(r, now);
  if (no != Reason::unset_) return decide(*e, Phase::refused_, no, now);
  switch (r.what) {
    case v::Request::What::wish_: {
      const Reason said = port_.wish(r);
      if (e->id != r.id || e->phase != Phase::sent_) return;  // it asked, or ended it
      return decide(*e, said == Reason::unset_ ? Phase::accepted_ : Phase::refused_, said, now);
    }
    case v::Request::What::answer_: {
      const v::Answer& a = r.answer;
      if (!has_question_ || now >= question_.expires_ms || a.question != question_.id || a.parent != question_.parent ||
          a.answer == v::AnswerWord::unset_)
        return decide(*e, Phase::refused_, Reason::no_question_, now);
      const bool agree = a.answer == v::AnswerWord::agree_;
      has_question_ = false;  // an answer is used once
      decide(*e, Phase::done_, Reason::unset_, now);  // taken here: nothing more happens to an answer
      if (Journal::Entry* p = journal_.find(a.parent); p && p->phase == Phase::asking_)
        decide(*p, agree ? Phase::accepted_ : Phase::refused_, agree ? Reason::unset_ : Reason::cancelled_, now);
      port_.answered(a.question, agree);
      return;
    }
    case v::Request::What::cancel_: {
      Journal::Entry* t = journal_.find(r.cancel.request);
      if (!t || t == e || !pending(t->phase)) return decide(*e, Phase::refused_, Reason::not_possible_, now);
      if (has_question_ && question_.parent == t->id) has_question_ = false;
      decide(*t, Phase::failed_, Reason::cancelled_, now);
      port_.cancelled(r.cancel.request);
      return decide(*e, Phase::done_, Reason::unset_, now);
    }
    case v::Request::What::none_:
      return decide(*e, Phase::refused_, Reason::not_possible_, now);
  }
}

bool ChairSide::ask(uint64_t parent, v::Question q, uint64_t now) noexcept {
  Journal::Entry* p = journal_.find(parent);
  if (!ready_ || (parent && (!p || !pending(p->phase)))) return false;
  end_question(Reason::overtaken_, now);
  q.id = ++question_id_;
  q.parent = parent;
  q.expires_ms = now + cfg_.question_ms;
  question_ = q;
  has_question_ = true;
  start(v::Record::Body::question_, now).question = q;
  send(now);
  if (p) decide(*p, Phase::asking_, Reason::unset_, now);
  return true;
}

void ChairSide::end_question(Reason why, uint64_t now) noexcept {
  if (!has_question_) return;
  has_question_ = false;  // and the consent with it
  if (Journal::Entry* p = journal_.find(question_.parent); p && p->phase == Phase::asking_)
    decide(*p, Phase::refused_, why, now);
}

bool ChairSide::progress(uint64_t request, Phase phase, Reason reason, uint64_t observed_ms, uint64_t now) noexcept {
  Journal::Entry* e = journal_.find(request);
  if (!e || (e->phase != Phase::accepted_ && e->phase != Phase::executing_)) return false;
  if (phase != Phase::executing_ && phase != Phase::done_ && phase != Phase::failed_ && phase != Phase::unknown_)
    return false;
  if (phase == Phase::done_ && (observed_ms <= e->decided_ms || observed_ms > now)) return false;
  decide(*e, phase, reason, now);
  return true;
}

void ChairSide::fault(v::Fault f, uint64_t now) noexcept {
  f.number = ++fault_number_;
  size_t i = 0;
  while (i < faults_.n && !(faults_.at[i].system == f.system && faults_.at[i].episode == f.episode)) i++;
  if (f.event == v::FaultEvent::cleared_) {
    if (i < faults_.n) memmove(faults_.at + i, faults_.at + i + 1, (faults_.n - i - 1) * sizeof f), faults_.n--;
  } else if (i < faults_.n) {
    faults_.at[i] = f;
  } else if (v::Fault* slot = faults_.add()) {
    *slot = f;
  }
  if (!ready_) return;
  start(v::Record::Body::fault_, now).fault = f;
  send(now);
}

void ChairSide::state(uint64_t now) noexcept {
  v::State& s = start(v::Record::Body::state_, now).state;
  s = readings_;
  v::expire(s, now);
  s.number = ++state_number_;
  s.last_request = journal_.highest();
  s.source = cfg_.source;
  s.has_question = has_question_;
  s.question = question_;
  if (!has_question_) memset(static_cast<void*>(&s.question), 0, sizeof s.question);
  s.receipts = recent_;
  s.faults = faults_;
  send(now);
}

void ChairSide::picture(const v::PictureRequest& r, uint64_t now) noexcept {
  (void)now;
  if (!(cfg_.scopes & 4)) return;
  // A newer request ends an older picture (rule 10).
  want_ = r;
  pic_ = Picture{};
  pic_at_ = 0;
  pic_active_ = true;
  fetch();
}

void ChairSide::fetch() noexcept {
  Picture p;
  const bool got = port_.picture(want_.view, want_.after, p);
  pic_waiting_ = !got && port_.picture_pending();
  if (got && p.data && p.len && p.len <= kMaxPictureBytes && p.number > want_.after) {
    memcpy(picture_.get(), p.data, p.len);
    pic_ = p;
    pic_.data = picture_.get();
  }
}

void ChairSide::chunk(uint64_t now) noexcept {
  if (!pic_active_) return;
  if (pic_waiting_) fetch();
  if (pic_waiting_) return;
  v::PictureChunk& c = start(v::Record::Body::picture_chunk_, now).picture_chunk;
  c.request = want_.request;
  c.view = want_.view;
  if (!pic_.data) {
    c.no_update = true;
    pic_active_ = false;
  } else {
    c.number = pic_.number;
    c.capture_ms = pic_.capture_ms;
    c.age_ms = now > pic_.capture_ms ? static_cast<uint32_t>(now - pic_.capture_ms) : 0;
    c.source = pic_.source;
    c.valid_mask = pic_.valid_mask;
    c.total = static_cast<uint32_t>(pic_.len);
    c.offset = static_cast<uint32_t>(pic_at_);
    const size_t n = pic_.len - pic_at_ < sizeof c.data.data ? pic_.len - pic_at_ : sizeof c.data.data;
    c.data.set(pic_.data + pic_at_, n);
    pic_at_ += n;
    pic_active_ = pic_at_ < pic_.len;
  }
  send(now);
}

void ChairSide::tick(uint64_t now) noexcept {
  if (has_question_ && now >= question_.expires_ms) end_question(Reason::expired_, now);
  const v::DrivesReading& d = readings_.drives;
  if (has_question_ && d.valid && d.who == v::Driver::person_) end_question(Reason::taken_over_, now);
  if (!ready_ || !out_ || out_->congested()) return;
  if (now >= next_state_ms_) {
    next_state_ms_ = now + cfg_.state_ms;
    state(now);
  }
  chunk(now);
}

}  // namespace chairlink
