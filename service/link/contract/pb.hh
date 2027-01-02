// The small part of the protobuf wire format that chair_link uses, for the generated code: fixed storage, no
// allocation, nothing thrown.
#pragma once
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>

namespace chairlink {

template <size_t N>
struct Text {
  uint16_t len;
  uint8_t data[N];
  bool set(const void* p, size_t n) noexcept {
    if (n > N) return false;
    memcpy(data, p, n);
    len = static_cast<uint16_t>(n);
    return true;
  }
};
template <size_t N>
using Blob = Text<N>;

template <class T, size_t N>
struct List {
  uint16_t n;
  T at[N];
  T* add() noexcept { return n < N ? &at[n++] : nullptr; }
};

namespace pb {

// Writes into out; with out == nullptr it only counts.
struct Writer {
  uint8_t* out;
  size_t cap, n = 0;
  bool bad = false;
  Writer(uint8_t* o, size_t c) noexcept : out(o), cap(c) {}
  void fail() noexcept { bad = true; }
  void raw(const void* p, size_t len) noexcept {
    if (out && n + len <= cap && len) memcpy(out + n, p, len);
    if (out && n + len > cap) bad = true;
    n += len;
  }
  void uvarint(uint64_t v) noexcept {
    uint8_t b[10];
    size_t i = 0;
    for (; v >= 0x80; v >>= 7) b[i++] = static_cast<uint8_t>(v) | 0x80;
    b[i++] = static_cast<uint8_t>(v);
    raw(b, i);
  }
  void varint(uint32_t num, uint64_t v) noexcept { uvarint(num << 3), uvarint(v); }
  void f32(uint32_t num, float v) noexcept {
    uint32_t u;
    memcpy(&u, &v, 4);
    const uint8_t b[4] = {uint8_t(u), uint8_t(u >> 8), uint8_t(u >> 16), uint8_t(u >> 24)};
    uvarint(num << 3 | 5), raw(b, 4);
  }
  void bytes(uint32_t num, const uint8_t* p, size_t len) noexcept { uvarint(num << 3 | 2), uvarint(len), raw(p, len); }
  template <class M>
  void message(uint32_t num, const M& m) noexcept {
    Writer count(nullptr, 0);
    encode(count, m);
    bad = bad || count.bad;
    uvarint(num << 3 | 2), uvarint(count.n);
    encode(*this, m);
  }
};

inline bool once(uint64_t& seen, int bit) noexcept {
  if (seen & (uint64_t{1} << bit)) return false;
  seen |= uint64_t{1} << bit;
  return true;
}

struct Reader {
  const uint8_t* p = nullptr;
  const uint8_t* end = nullptr;
  bool bad = false;
  Reader() = default;
  Reader(const uint8_t* b, size_t n) noexcept : p(b), end(b + n) {}
  bool ok() const noexcept { return !bad; }
  bool uvarint(uint64_t& v) noexcept {
    v = 0;
    for (int i = 0; p < end && i < 10; i++) {
      const uint8_t c = *p++;
      if (i == 9 && c > 1) break;
      v |= uint64_t(c & 0x7f) << (7 * i);
      if (c < 0x80) return true;
    }
    bad = true;
    return false;
  }
  bool tag(uint32_t& num, uint32_t& wire) noexcept {
    if (bad || p >= end) return false;
    uint64_t v;
    if (!uvarint(v) || v >> 3 == 0 || v >> 3 > (1u << 29) - 1) return !(bad = true);
    num = static_cast<uint32_t>(v >> 3), wire = static_cast<uint32_t>(v & 7);
    return true;
  }
  bool u64(uint32_t wire, uint64_t& v) noexcept { return wire == 0 && uvarint(v); }
  bool u32(uint32_t wire, uint32_t& v) noexcept {
    uint64_t x;
    if (!u64(wire, x) || x > UINT32_MAX) return false;
    v = static_cast<uint32_t>(x);
    return true;
  }
  bool boolean(uint32_t wire, bool& v) noexcept {
    uint64_t x;
    if (!u64(wire, x) || x > 1) return false;
    v = x == 1;
    return true;
  }
  // A word out of range is refused; from a peer of another vocabulary it reads as "not said".
  template <class E>
  bool word(uint32_t wire, E& v, uint64_t most, bool lenient) noexcept {
    uint64_t x;
    if (!u64(wire, x) || (x > most && !lenient)) return false;
    v = static_cast<E>(x > most ? 0 : x);
    return true;
  }
  bool f32(uint32_t wire, float& v) noexcept {
    if (wire != 5 || end - p < 4) return false;
    const uint32_t u = p[0] | p[1] << 8 | p[2] << 16 | uint32_t(p[3]) << 24;
    p += 4;
    memcpy(&v, &u, 4);
    return std::isfinite(v);
  }
  bool sub(uint32_t wire, Reader& s) noexcept {
    uint64_t n;
    if (wire != 2 || !uvarint(n) || n > uint64_t(end - p)) return false;
    s = Reader(p, n);
    p += n;
    return true;
  }
  bool blob(uint32_t wire, uint8_t* out, size_t most, uint16_t& len) noexcept {
    Reader s;
    if (!sub(wire, s) || size_t(s.end - s.p) > most) return false;
    len = static_cast<uint16_t>(s.end - s.p);
    if (len) memcpy(out, s.p, len);
    return true;
  }
  bool skip(uint32_t wire) noexcept {
    uint64_t v;
    Reader s;
    if (wire == 0) return uvarint(v);
    if (wire == 2) return sub(wire, s);
    const int n = wire == 5 ? 4 : wire == 1 ? 8 : -1;
    if (n < 0 || end - p < n) return false;
    p += n;
    return true;
  }
};

}  // namespace pb
}  // namespace chairlink
