// For the Go round trip test: a record a line in hex on stdin; out comes the C++ codec's own encoding of it in hex,
// or "no". With "lenient" as argument, as from a peer of another vocabulary.
#include <cstdio>
#include <cstring>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

#include "contract/gen/chair_link.hh"

using namespace chairlink;

int main(int argc, char** argv) {
  const bool lenient = argc > 1 && std::string(argv[1]) == "lenient";
  auto r = std::make_unique<vocab::Record>();
  std::vector<uint8_t> out(vocab::kMaxRecord);
  std::string line;
  while (std::getline(std::cin, line)) {
    std::vector<uint8_t> in;
    for (size_t i = 0; i + 1 < line.size(); i += 2) in.push_back(uint8_t(std::stoi(line.substr(i, 2), nullptr, 16)));
    // An exact allocation, so that a read past the end is seen.
    std::unique_ptr<uint8_t[]> exact(new uint8_t[in.size()]);
    if (!in.empty()) memcpy(exact.get(), in.data(), in.size());
    pb::Writer w(out.data(), out.size());
    if (in.size() <= vocab::kMaxRecord && vocab::decode(pb::Reader(exact.get(), in.size()), *r, lenient)) {
      vocab::encode(w, *r);
      if (w.bad) {
        puts("no");
      } else {
        for (size_t i = 0; i < w.n; i++) printf("%02x", out[i]);
        puts("");
      }
    } else {
      puts("no");
    }
    fflush(stdout);
  }
}
