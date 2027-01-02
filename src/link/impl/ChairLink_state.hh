// ChairLink's state: the service (service/link) and what hands its wishes to the node's port.
#pragma once
#include <cstdint>
#include <memory>

#include "service/link/link_service.hh"

namespace ara::link {

class ChairLink;

struct ChairLinkState {
    struct Host : ::chairlink::ServiceHost {
        ChairLink* node = nullptr;
        void publish(const ::chair::Wish& w) noexcept override;
        void log(const char* text) noexcept override;
    } host;
    std::unique_ptr<::chairlink::LinkService> service;
    uint64_t next_start_ms = 0;
    const char* said = nullptr;        // why it did not start, said once
};

}  // namespace ara::link
