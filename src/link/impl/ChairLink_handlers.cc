// ChairLink: a thin layer over chairlink::LinkService (service/link, tested without Theia). Every message of the chair
// only replaces what was known; the tick talks with the phone. Its one message out is the wish.
#include "lib/ChairLink.hh"

#include <chrono>
#include <cstdio>
#include <cstring>

#include "ParamsConfig.hh"
#include "TimerService.hh"
#include "chair/convert.hh"

namespace ara::link {

namespace {

// With a phone a stop is read within one tick; without one the tick only looks for a phone.
constexpr uint32_t kTickMs = 10, kIdleMs = 100, kStartAgainMs = 5000;

uint64_t now_ns() {                                       // CLOCK_MONOTONIC, as every *_ns in system.drive
    return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now().time_since_epoch()).count());
}

// convert.hh reads a wish but does not write one yet.
system_drive_Wish message(const ::chair::Wish& w) {
    system_drive_Wish m = system_drive_Wish_init_zero;
    m.seq = w.seq; m.t_ns = w.t_ns; m.valid_ms = w.valid_ms; m.source = w.source;
    m.kind = decltype(m.kind)(w.kind);
    m.x = w.at.x; m.y = w.at.y; m.heading = w.at.heading; m.has_heading = w.has_heading;
    return m;
}
}  // namespace

void ChairLinkState::Host::publish(const ::chair::Wish& w) noexcept {
    if (node) node->broadcast_wish_out_wish(message(w));
}
void ChairLinkState::Host::log(const char* text) noexcept { std::fprintf(stderr, "[%s] %s\n", ChairLink::kNodeName, text); }

void ChairLink::init(ChairLinkState& s) {
    const auto cfg = ::theia::runtime::get_config().node(kNodeName);
    ::chairlink::ServiceConfig c;
    c.dir = cfg.str("dir", c.dir);
    c.carrier = cfg.str("carrier", c.carrier);
    c.tcp_address = cfg.str("tcp_address", c.tcp_address);
    c.tcp_port = int(cfg.u32("tcp_port", uint32_t(c.tcp_port)));
    c.usb_vendor = int(cfg.u32("usb_vendor", uint32_t(c.usb_vendor)));
    const uint32_t product = cfg.u32("usb_product", 0);
    c.usb_product = product ? int(product) : -1;
    c.pictures = cfg.str("pictures", c.pictures);
    c.chair_id = cfg.str("chair_id", c.chair_id);
    c.simulation = cfg.boolean("simulation", false);
    s.host.node = this;
    s.service = std::make_unique<::chairlink::LinkService>(c, s.host);
    pg_join<PoseOdom>();
    pg_join<StickState>();
    pg_join<DrivePermit>();
    pg_join<TrackSet>();
    pg_join<DrivePlan>();
    pg_join<MavState>();
    pg_join<MavHealth>();
    pg_watch<Wish>();                                     // who hears a wish is known before the first one: it may be a stop
    ::theia::runtime::send_after(::theia::runtime::process_timers(), kIdleMs, *this, "tick");
}

void ChairLink::handle_info(const char* info, ChairLinkState& s) {
    if (!info || std::strcmp(info, "tick") != 0) return;
    const uint64_t now = now_ns(), ms = now / 1000000u;
    if (ms >= s.next_start_ms) {
        const char* error = "";
        if (!s.service->start(ms, error)) {
            s.next_start_ms = ms + kStartAgainMs;
            if (error != s.said) { s.said = error; s.host.log(error); }
        } else s.next_start_ms = UINT64_MAX;
    }
    s.service->step(now, 0);
    ::theia::runtime::send_after(::theia::runtime::process_timers(), s.service->connected() ? kTickMs : kIdleMs, *this, "tick");
}

void ChairLink::handle_cast(const PoseOdom& m, ChairLinkState& s) { s.service->facts().pose(::chair::from(m)); }
void ChairLink::handle_cast(const StickState& m, ChairLinkState& s) { s.service->facts().stick(::chair::from(m)); }
void ChairLink::handle_cast(const DrivePermit& m, ChairLinkState& s) { s.service->facts().permit(::chair::from(m)); }
void ChairLink::handle_cast(const TrackSet& m, ChairLinkState& s) { s.service->facts().tracks(::chair::from(m)); }
void ChairLink::handle_cast(const DrivePlan& m, ChairLinkState& s) { s.service->facts().plan(::chair::from(m)); }

void ChairLink::handle_cast(const MavState& m, ChairLinkState& s) {
    s.service->facts().controller(m.link == system_mavlink_MavLinkState_MavLinkState_MAV_LINK_UP, m.ts_ms);
    // Bit 32: the controller has told its power. Its age counts from there; 0: a producer that says neither.
    const bool told = m.samples == 0 || (m.samples & 32u);
    if (told && m.ts_ms > m.sys_age_ms) s.service->facts().battery(m.battery_pct, m.ts_ms - m.sys_age_ms);
    else s.service->facts().battery(-1, 0);
}

void ChairLink::handle_cast(const MavHealth& m, ChairLinkState& s) {
    s.service->facts().controller(m.link == system_mavlink_MavLinkState_MavLinkState_MAV_LINK_UP, m.ts_ms);
}

}  // namespace ara::link
