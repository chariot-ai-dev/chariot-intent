// engine.hh: plays a composition of linear-logic rules (Metis) from constant tables (program.hh, written on the PC by
// tools/compile.py). Nothing is allocated, nothing is read from a file, no clock, no exception.
//
// What it does in a tick is what the Metis agent's Live does with the same image, step by step:
//   each member, in the image's order, takes the tick's facts and fires its rules until none is left, `beats` times;
//   the director last: grants, revokes, generations and cancels it gives reach the members at the tick's end;
//   the members' reports and statuses reach the director at the tick's end, so it answers them in the next tick;
//   in the tick of a stop the director comes first and alone.
// Which rule fires when several can: the sampler of Metis (SplitMix64, the normative order of events), so the same facts
// give the same run, on every machine.
#pragma once
#include <cstdint>
#include <cstring>

namespace rules {

constexpr int kVars = 10, kArgs = 3, kMembers = 8, kAtoms = 1024, kPreds = 96, kFacts = 1024, kLits = 16, kMostEnabled = 256, kMostFired = 256;
constexpr int kMostSteps = 200;                      // rules one member may fire in one beat; more: it does not settle, and that is a fault

struct Pred { const char* name; uint16_t base, cells; uint8_t arity, type[kArgs]; int16_t fact; bool sink; };      // fact: its first cell among the facts, or -1. sink: nobody reads it here
struct Type { const char* const* names; uint8_t n; };
enum LitKind : uint8_t { kConsume, kPersist, kFixed };
struct Lit { uint8_t pred; LitKind kind; int8_t arg[kArgs]; bool spends; };             // arg: a variable, or ~constant. spends: the fact is used up for this tick
enum Port : uint8_t { kNoPort, kWant, kReleased, kActive, kDone, kOther, kGrant, kRevoke, kGen, kCancel };
struct Out { uint8_t pred; int8_t arg[kArgs]; Port port; };
struct Rule {
    const char* name; const char* says; const char* binds; double weight;      // binds: its variables' names, one after the other with commas
    uint16_t lit, lits, out, outs, apart, aparts;
    uint8_t stage, vars; int8_t post; bool beat; uint8_t type[kVars];                   // post: a link's next stage. beat: its command uses up `now`
};
struct Apart { uint8_t a, b; };
struct Start { uint16_t atom, n; };
struct Member {
    const char* name; const Type* types; const Pred* preds; const Rule* rules; const Lit* lits; const Out* outs; const Apart* aparts;
    const uint16_t* rank; const Start* starts;                                         // rank: of an atom in the normative order
    uint16_t npreds, nrules, atoms, nstarts; uint8_t beats, stages; int8_t now, grant, gen, cancel;   // preds, or -1
};
struct Image {
    const char* name; const char* hash; const Member* members; uint8_t n;               // the director is the last
    uint16_t facts;
    // the director's preds and the members' numbers as its constants
    int16_t d_stop, d_tick, d_tick_s, d_changed, d_status, d_age, d_want, d_released, d_active, d_done;
};

struct Fired { uint8_t member; uint16_t rule; uint8_t v[kVars]; };

// The facts of one tick: how many of each atom. A fact is named by the constants in program.hh.
struct Facts {
    uint8_t n[kFacts];
    Facts() { clear(); }
    void clear() { std::memset(n, 0, sizeof n); }
    void set(int atom) { n[atom] = 1; }
    bool has(int atom) const { return n[atom] != 0; }
};

class Session {                                      // one member's state
  public:
    void start(const Member& m, uint64_t seed) {
        m_ = &m; rng_ = seed; stage_ = 0;
        std::memset(count_, 0, sizeof count_); std::memset(live_, 0, sizeof live_);
        for (int i = 0; i < m.nstarts; ++i) put(m.starts[i].atom, m.starts[i].n);
    }
    const Member& member() const { return *m_; }
    uint16_t count(int atom) const { return count_[atom]; }
    int stage() const { return stage_; }
    uint64_t rng() const { return rng_; }
    void put(int atom, uint16_t n) {
        const int p = owner(atom);
        live_[p] = uint16_t(live_[p] + (n != 0) - (count_[atom] != 0));
        count_[atom] = n;
    }
    void add(int atom) { if (count_[atom] < 60000) put(atom, uint16_t(count_[atom] + 1)); }
    int atom(int pred, const int* arg) const {
        const Pred& p = m_->preds[pred];
        int i = 0;
        for (int k = 0; k < p.arity; ++k) i = i * m_->types[p.type[k]].n + arg[k];
        return p.base + i;
    }

    // The world as it is at this tick. SPENT: facts a rule has used up in it; NOW: the beat's word is still there.
    void sync(const Facts& f, const Facts& spent, bool now) {
        for (int p = 0; p < m_->npreds; ++p) {
            const Pred& q = m_->preds[p];
            if (p == m_->now) { set_at(q.base, now ? 1 : 0); continue; }
            if (q.fact < 0) continue;
            for (int i = 0; i < q.cells; ++i) set_at(q.base + i, spent.n[q.fact + i] ? 0 : f.n[q.fact + i]);
        }
    }

    // One rule fires, if one can. → its index, or -1; -2: more can than there is room for.
    int step(uint8_t* v) {
        for (int link = 0; link < 2; ++link) {
            n_ = 0; full_ = false;
            for (int r = 0; r < m_->nrules; ++r) if (m_->rules[r].stage == stage_ && (m_->rules[r].post >= 0) == (link == 1)) match(r);
            if (full_) return -2;
            if (!n_) continue;
            order();
            double total = 0, acc = 0;
            for (int i = 0; i < n_; ++i) total += on_[i].w;
            const double at = unit() * total;
            int k = n_ - 1;
            for (int i = 0; i < n_; ++i) { acc += on_[i].w; if (at < acc) { k = i; break; } }
            fire(on_[k]);
            std::memcpy(v, on_[k].v, kVars);
            return on_[k].rule;
        }
        return -1;
    }
    int bound(const int8_t* arg, int k, const uint8_t* v) const { return arg[k] >= 0 ? v[arg[k]] : ~arg[k]; }
    int atom(int pred, const int8_t* arg, const uint8_t* v) const {
        int a[kArgs] = {0, 0, 0};
        for (int k = 0; k < m_->preds[pred].arity; ++k) a[k] = bound(arg, k, v);
        return atom(pred, a);
    }

  private:
    struct On { uint16_t rule; uint8_t v[kVars]; double w; uint16_t key[3 * kLits + 3]; uint8_t keys; };

    int owner(int atom) const {
        int lo = 0, hi = m_->npreds - 1;
        while (lo < hi) { const int mid = (lo + hi + 1) / 2; if (m_->preds[mid].base <= atom) lo = mid; else hi = mid - 1; }
        return lo;
    }
    void set_at(int atom, int n) {                   // as the agent's sync: more is added, none is taken away, fewer stays
        if (!n) { if (count_[atom]) put(atom, 0); }
        else if (n > count_[atom]) put(atom, uint16_t(n));
    }
    double unit() {
        rng_ += 0x9E3779B97F4A7C15ull;
        uint64_t z = rng_;
        z = (z ^ (z >> 30)) * 0xBF58476D1CE4E5B9ull; z = (z ^ (z >> 27)) * 0x94D049BB133111EBull; z ^= z >> 31;
        return double(z >> 11) * (1.0 / 9007199254740992.0);
    }

    void match(int r) {
        const Rule& R = m_->rules[r];
        for (int i = 0; i < R.lits; ++i) if (!live_[m_->lits[R.lit + i].pred]) return;
        int8_t v[kVars]; std::memset(v, -1, sizeof v);
        join(r, 0, v);
    }
    void join(int r, int i, int8_t* v) {             // no deeper than kLits
        const Rule& R = m_->rules[r];
        if (i == R.lits) { found(r, v); return; }
        const Lit& l = m_->lits[R.lit + i];
        const Pred& p = m_->preds[l.pred];
        uint8_t size[kArgs] = {1, 1, 1};
        int from = 0, free = 0;
        for (int k = 0; k < p.arity; ++k) {
            size[k] = m_->types[p.type[k]].n;
            const int a = l.arg[k] >= 0 ? v[l.arg[k]] : ~l.arg[k];
            free += a < 0;
            from = from * size[k] + (a < 0 ? 0 : a);
        }
        if (!free) { if (count_[p.base + from]) join(r, i + 1, v); return; }
        for (int c = 0; c < p.cells; ++c) {
            if (!count_[p.base + c]) continue;
            int a[kArgs] = {0, 0, 0}, rest = c;
            for (int k = p.arity - 1; k >= 0; --k) { a[k] = rest % size[k]; rest /= size[k]; }
            int8_t was[kVars]; std::memcpy(was, v, kVars);
            bool ok = true;
            for (int k = 0; k < p.arity && ok; ++k) {
                const int have = l.arg[k] >= 0 ? v[l.arg[k]] : ~l.arg[k];
                if (have < 0) v[l.arg[k]] = int8_t(a[k]); else ok = have == a[k];
            }
            if (ok) join(r, i + 1, v);
            std::memcpy(v, was, kVars);
        }
    }
    void found(int r, const int8_t* v) {
        const Rule& R = m_->rules[r];
        for (int i = 0; i < R.aparts; ++i) if (v[m_->aparts[R.apart + i].a] == v[m_->aparts[R.apart + i].b]) return;
        if (n_ == kMostEnabled) { full_ = true; return; }
        On& o = on_[n_];
        o.rule = uint16_t(r); o.keys = 0;
        for (int i = 0; i < kVars; ++i) o.v[i] = uint8_t(v[i] < 0 ? 0 : v[i]);
        double w = 1;
        for (int kind = 0; kind < 3; ++kind) {        // consumed, produced, read: the order of the normative line
            const int from = o.keys;
            if (kind == 1) for (int i = 0; i < R.outs; ++i) o.key[o.keys++] = m_->rank[atom(m_->outs[R.out + i].pred, m_->outs[R.out + i].arg, o.v)];
            else for (int i = 0; i < R.lits; ++i) {
                const Lit& l = m_->lits[R.lit + i];
                if (l.kind != (kind == 0 ? kConsume : kPersist)) continue;
                const int a = atom(l.pred, l.arg, o.v);
                int have = count_[a];
                if (kind == 0) for (int k = from; k < o.keys; ++k) have -= o.key[k] == m_->rank[a];      // the same atom twice: one fewer is left
                if (have <= 0) return;
                w *= have;
                o.key[o.keys++] = m_->rank[a];
            }
            for (int a = from + 1; a < o.keys; ++a) for (int b = a; b > from && o.key[b] < o.key[b - 1]; --b) { const uint16_t t = o.key[b]; o.key[b] = o.key[b - 1]; o.key[b - 1] = t; }
            o.key[o.keys++] = 0;
        }
        o.w = R.weight * w;
        ++n_;
    }
    static bool before(const On& a, const On& b, const Rule* rules) {
        for (int i = 0; i < a.keys && i < b.keys; ++i) if (a.key[i] != b.key[i]) return a.key[i] < b.key[i];
        return a.keys != b.keys ? a.keys < b.keys : rules[a.rule].weight < rules[b.rule].weight;
    }
    void order() {
        for (int i = 1; i < n_; ++i) for (int k = i; k > 0 && before(on_[k], on_[k - 1], m_->rules); --k) { const On t = on_[k]; on_[k] = on_[k - 1]; on_[k - 1] = t; }
    }
    void fire(const On& o) {
        const Rule& R = m_->rules[o.rule];
        for (int i = 0; i < R.lits; ++i) {
            const Lit& l = m_->lits[R.lit + i];
            if (l.kind == kConsume) { const int a = atom(l.pred, l.arg, o.v); put(a, uint16_t(count_[a] - 1)); }
        }
        for (int i = 0; i < R.outs; ++i) { const Out& q = m_->outs[R.out + i]; if (!m_->preds[q.pred].sink) add(atom(q.pred, q.arg, o.v)); }
        if (R.post >= 0) stage_ = R.post;
    }

    const Member* m_ = nullptr;
    uint64_t rng_ = 1;
    int stage_ = 0, n_ = 0;
    bool full_ = false;
    uint16_t count_[kAtoms], live_[kPreds];
    On on_[kMostEnabled];
};

class Play {                                         // the whole composition
  public:
    explicit Play(const Image& image, uint64_t seed = 1) : image_(&image), seed_(seed) { restart(); }

    void restart() {
        for (int m = 0; m < image_->n; ++m) s_[m].start(image_->members[m], seed_);
        holder_ = -1; gen_ = 0; stop_ = 0; faults_ = 0; n_ = 0;
        for (int m = 0; m < kMembers; ++m) last_[m] = -1;
        queued_ = 0;
    }
    void stop() { stop_ = 1; }                        // the person's stop: the director acts on it in the next tick, before all others
    int holder() const { return holder_; }            // the member that has the controls, or -1
    const Fired* fired() const { return fired_; }
    int count() const { return n_; }
    uint32_t faults() const { return faults_; }       // beats that did not settle, or ran out of room. Not 0: do not drive by this
    const Session& session(int m) const { return s_[m]; }
    const Image& image() const { return *image_; }

    void tick(const Facts& f) {
        n_ = 0;
        const int d = image_->n - 1;
        for (int m = 0; m < d; ++m) { spent_[m].clear(); now_[m] = true; ran_[m] = did_[m] = false; }
        std::memset(reports_, 0, sizeof reports_);
        if (stop_ == 2) { s_[d].put(pred(d, image_->d_stop), 0); stop_ = 0; }
        const bool first = stop_ == 1;
        if (first) { s_[d].add(pred(d, image_->d_stop)); beat(d); apply(); }
        for (int m = 0; m < d; ++m)
            for (int b = 0; b < image_->members[m].beats; ++b) {
                if (!cut_[m]) s_[m].sync(f, spent_[m], now_[m]);
                beat(m);
            }
        if (!first) beat(d);
        apply();
        if (first) stop_ = 2;
        statuses();
    }

  private:
    struct Told { Port port; uint8_t who, gen; };
    int pred(int m, int p) const { return image_->members[m].preds[p].base; }

    void beat(int m) {
        const Member& M = image_->members[m];
        Session& s = s_[m];
        cut_[m] = true;
        for (int i = 0; i <= kMostSteps; ++i) {
            uint8_t v[kVars];
            const int r = i < kMostSteps ? s.step(v) : -2;
            if (r == -1) { cut_[m] = false; return; }
            if (r < 0) { ++faults_; return; }
            const Rule& R = M.rules[r];
            if (n_ < kMostFired) { Fired& q = fired_[n_++]; q.member = uint8_t(m); q.rule = uint16_t(r); std::memcpy(q.v, v, kVars); } else ++faults_;
            ran_[m] = true;
            if (R.beat) now_[m] = false;
            for (int i2 = 0; i2 < R.lits; ++i2) {
                const Lit& l = M.lits[R.lit + i2];
                if (!l.spends) continue;
                const Pred& p = M.preds[l.pred];
                if (l.pred == M.now) now_[m] = false; else if (p.fact >= 0) spent_[m].set(p.fact + s.atom(l.pred, l.arg, v) - p.base);
            }
            for (int i2 = 0; i2 < R.outs; ++i2) {
                const Out& o = M.outs[R.out + i2];
                if (o.port == kNoPort) continue;
                const int who = s.bound(o.arg, 0, v);
                if (m == image_->n - 1) {
                    if (o.port >= kGrant) { if (queued_ < kMembers * 8) told_[queued_++] = {o.port, uint8_t(who), uint8_t(o.port == kGen ? s.bound(o.arg, 2, v) : 0)}; else ++faults_; }
                } else {
                    if (o.port == kDone) did_[m] = true;
                    const int g = o.port == kReleased ? s.bound(o.arg, 2, v) : 0;
                    if (o.port < kGrant && reports_[who][o.port][g] < 255) ++reports_[who][o.port][g];
                }
            }
        }
    }

    // what the director said, into the members: generations, then grants and revokes, then cancels
    void apply() {
        for (int pass = 0; pass < 3; ++pass)
            for (int i = 0; i < queued_; ++i) {
                const Told& t = told_[i];
                const Member& M = image_->members[t.who];
                Session& s = s_[t.who];
                const int of = t.who;                 // each of them names its member first, and there is one resource
                if (pass == 0 && t.port == kGen) gen_ = t.gen;
                if (pass == 0 && t.port == kGen && M.gen >= 0) {
                    const Pred& p = M.preds[M.gen];
                    const int gens = p.cells / (image_->n - 1);
                    for (int g = 0; g < gens; ++g) s.put(p.base + of * gens + g, g == t.gen);
                }
                if (pass == 1 && t.port == kGrant) { if (M.grant >= 0) s.put(M.preds[M.grant].base + of, 1); holder_ = of; }
                if (pass == 1 && t.port == kRevoke) { if (M.grant >= 0) s.put(M.preds[M.grant].base + of, 0); if (holder_ == of) holder_ = -1; }
                if (pass == 2 && t.port == kCancel && M.cancel >= 0) s.add(M.preds[M.cancel].base + of);
            }
        queued_ = 0;
    }
    void statuses() {                                 // the members' tick, as the director will read it in the next
        const int d = image_->n - 1;
        const Member& D = image_->members[d];
        Session& s = s_[d];
        if (holder_ >= 0) s.add(pred(d, image_->d_tick));
        for (int m = 0; m < d; ++m) {
            const int now = did_[m] ? 1 : ran_[m] ? 0 : 3;                                // running success failure idle
            const bool read = image_->d_status >= 0;       // a generated director may not look at the status itself, only at its age
            const int st = read ? pred(d, image_->d_status) + 4 * m : 0, ages = D.preds[image_->d_age].cells / d;
            if (last_[m] != now) {
                if (read && last_[m] >= 0 && s.count(st + last_[m])) s.put(st + last_[m], uint16_t(s.count(st + last_[m]) - 1));
                if (read) s.add(st + now);
                s.add(pred(d, image_->d_changed) + m);
            } else if (!s.count(pred(d, image_->d_age) + m * ages + ages - 1)) s.add(pred(d, image_->d_tick_s) + m);
            last_[m] = now;
        }
        for (int m = 0; m < d; ++m) {
            for (int k = 0; k < reports_[m][kWant][0]; ++k) s.add(pred(d, image_->d_want) + m);
            // Who gives back what it only waits for says so with the number of its last grant, and the director takes its ticket away because that number is not the
            // newest. The numbers go round after four: an old one can look like the newest, the ticket stays, and one day the controls go to a member that does not
            // want them any more, and stay there. Here it is known who holds them: an old number is made to look old
            for (int g = 0; g < 4; ++g) for (int k = 0; k < reports_[m][kReleased][g]; ++k) s.add(pred(d, image_->d_released) + 4 * m + (m != holder_ && g == gen_ ? (g + 1) % 4 : g));
            for (int k = 0; k < reports_[m][kActive][0]; ++k) s.add(pred(d, image_->d_active) + m);
            for (int k = 0; k < reports_[m][kDone][0]; ++k) s.add(pred(d, image_->d_done) + m);
        }
    }

    const Image* image_;
    uint64_t seed_;
    Session s_[kMembers];
    Facts spent_[kMembers];
    bool now_[kMembers] = {}, ran_[kMembers] = {}, did_[kMembers] = {}, cut_[kMembers] = {};
    int last_[kMembers], holder_ = -1, gen_ = 0, stop_ = 0, n_ = 0, queued_ = 0;
    uint32_t faults_ = 0;
    uint8_t reports_[kMembers][kOther + 1][4];
    Told told_[kMembers * 8];
    Fired fired_[kMostFired];
};

}  // namespace rules
