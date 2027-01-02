// The evaluator as a shared library, for the comparison with the Python runtime (tests/parity.py). Not for the chair.
#include PROGRAM
#include <cstdio>
#include <string>
namespace P = rules::NAME;
struct Lib { rules::Play play{P::kImage}; rules::Facts facts; std::string out; };
extern "C" {
void* lib_new() { return new Lib; }
void lib_free(void* p) { delete static_cast<Lib*>(p); }
int lib_facts() { return P::fact::kCount; }
const char* lib_fact(int i) { return P::fact::kName[i]; }
void lib_stop(void* p) { static_cast<Lib*>(p)->play.stop(); }
int lib_holder(void* p) { return static_cast<Lib*>(p)->play.holder(); }
unsigned lib_faults(void* p) { return static_cast<Lib*>(p)->play.faults(); }
int lib_state(void* p, int m, char* out, int room) {          // "atom:n atom:n", sorted as numbered
    const rules::Session& s = static_cast<Lib*>(p)->play.session(m);
    const rules::Member& M = s.member();
    std::string o = std::string(std::to_string(s.stage())) + " " + std::to_string(s.rng());
    for (int q = 0; q < M.npreds; ++q) for (int c = 0; c < M.preds[q].cells; ++c) {
        const rules::Pred& p = M.preds[q];
        if (!s.count(p.base + c)) continue;
        std::string args;
        for (int k = p.arity - 1, rest = c; k >= 0; --k) { const rules::Type& t = M.types[p.type[k]]; args = std::string(k ? "," : "(") + t.names[rest % t.n] + args; rest /= t.n; }
        o += std::string(" ") + p.name + args + (p.arity ? ")" : "") + ":" + std::to_string(s.count(p.base + c));
    }
    return std::snprintf(out, size_t(room), "%s", o.c_str());
}
const char* lib_tick(void* p, const unsigned char* facts) {   // "member rule[V=c,...]" a line
    Lib& l = *static_cast<Lib*>(p);
    for (int i = 0; i < P::fact::kCount; ++i) l.facts.n[i] = facts[i];
    l.play.tick(l.facts);
    l.out.clear();
    for (int i = 0; i < l.play.count(); ++i) {
        const rules::Fired& f = l.play.fired()[i];
        const rules::Member& m = P::kImage.members[f.member];
        const rules::Rule& r = m.rules[f.rule];
        l.out += std::string(m.name) + " " + r.name;
        std::string names = r.binds;
        for (int v = 0; v < r.vars; ++v) {
            const size_t to = names.find(',');
            l.out += (v ? "," : "[") + names.substr(0, to) + "=" + m.types[r.type[v]].names[f.v[v]];
            names = to == std::string::npos ? "" : names.substr(to + 1);
        }
        l.out += r.vars ? "]\n" : "\n";
    }
    return l.out.c_str();
}
}
