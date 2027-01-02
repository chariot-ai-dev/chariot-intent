// wishes.hh: what was wished between two steps, in its order. A step hears one wish; two may come within a tenth of a second, and the later one must not
// cover the one before. A stop overtakes them all: what was wished before it is over.
#pragma once
#include <cstdint>

#include "chair/chair.hh"

namespace rules {

class Wishes {
  public:
    void add(const chair::Wish& w) {
        if (w.kind == chair::WishKind::stop) n_ = 0;
        if (n_ < kMost) q_[n_++] = w;                     // full: the newest is not heard; the person says it again
    }
    // For this step: the oldest one not heard yet, else the last one again (the rules know it by its seq).
    const chair::Wish& next() {
        if (n_) { last_ = q_[0]; for (int i = 1; i < n_; ++i) q_[i - 1] = q_[i]; --n_; }
        return last_;
    }

  private:
    static constexpr int kMost = 8;
    chair::Wish q_[kMost], last_;
    int n_ = 0;
};

}  // namespace rules
