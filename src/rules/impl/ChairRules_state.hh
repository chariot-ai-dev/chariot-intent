#pragma once
#include <cstdint>
#include <memory>
#include <vector>

#include "chair/director.hh"
#include "chair/missing.hh"
#include "chair/wishes.hh"
#include "ground/map_shelf.hh"

namespace ara::rules {
struct ChairRulesState {
    std::unique_ptr<::rules::Director> core = std::make_unique<::rules::Director>();      // 0.3 MB: not on a stack
    ::rules::Wishes wishes;
    std::unique_ptr<::ground::MapReader> shelf = std::make_unique<::ground::MapReader>();
    std::vector<uint8_t> cells = std::vector<uint8_t>(::ground::shelf::kBytes), next = cells;
    ::chair::PoseAt pose; ::chair::MapView map;            // the newest of everything; the map points into `cells`
    ::chair::Tracks tracks; ::chair::Nears nears; ::chair::Stick stick;
    uint32_t seq = 0, maps_lost = 0;
    int shown = -1;                                        // command and reason that were written to the log last
    char lacked[96] = "";                                  // and what was missing then
};
}  // namespace ara::rules
