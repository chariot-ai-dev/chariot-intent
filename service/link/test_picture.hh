// A small grayscale JPEG made here, so the fake chair needs no picture files: 320x240, flat blocks that move with
// `seed`, padded with a comment to about `bytes` so that it takes several chunks.
#pragma once
#include <cstdint>
#include <vector>

namespace chairlink {

inline std::vector<uint8_t> test_jpeg(uint32_t seed, size_t bytes) {
  std::vector<uint8_t> j = {0xff, 0xd8};
  const auto segment = [&](uint8_t marker, const std::vector<uint8_t>& body) {
    j.insert(j.end(), {0xff, marker, uint8_t((body.size() + 2) >> 8), uint8_t(body.size() + 2)});
    j.insert(j.end(), body.begin(), body.end());
  };
  std::vector<uint8_t> q(65, 16);
  q[0] = 0;
  segment(0xdb, q);
  segment(0xc0, {8, 0, 240, 1, 64, 1, 1, 0x11, 0});
  // DC: categories 0..11, each a code of 4 bits. AC: one code, end of block, of 1 bit.
  std::vector<uint8_t> dc(17 + 12), ac(18);
  dc[4] = 12;
  for (int i = 0; i < 12; i++) dc[17 + i] = uint8_t(i);
  segment(0xc4, dc);
  ac[0] = 0x10, ac[1] = 1;
  segment(0xc4, ac);
  for (size_t left = bytes > 1600 ? bytes - 1600 : 0; left > 0;) {
    const size_t n = left < 60000 ? left : 60000;
    segment(0xfe, std::vector<uint8_t>(n, '.'));
    left -= n;
  }
  segment(0xda, {1, 1, 0, 0, 63, 0});
  uint32_t bits = 0;
  int have = 0, last = 0;
  const auto put = [&](uint32_t value, int n) {
    bits = bits << n | (value & ((1u << n) - 1)), have += n;
    while (have >= 8) {
      const uint8_t b = uint8_t(bits >> (have - 8));
      j.push_back(b);
      if (b == 0xff) j.push_back(0);
      have -= 8;
    }
  };
  for (uint32_t y = 0; y < 30; y++)
    for (uint32_t x = 0; x < 40; x++) {
      const int level = int((x + y + seed) % 8) * 8 - 28;  // the DC coefficient
      const int diff = level - last;
      last = level;
      int size = 0;
      for (int m = diff < 0 ? -diff : diff; m; m >>= 1) size++;
      put(uint32_t(size), 4);
      if (size) put(uint32_t(diff < 0 ? diff - 1 : diff), size);
      put(0, 1);
    }
  if (have) put(0x7f, 8 - have);
  j.insert(j.end(), {0xff, 0xd9});
  return j;
}

}  // namespace chairlink
