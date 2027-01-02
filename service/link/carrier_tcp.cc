#include "carrier_tcp.hh"

#include <arpa/inet.h>
#include <netinet/in.h>
#include <netinet/tcp.h>
#include <poll.h>
#include <sys/socket.h>
#include <unistd.h>

#include <cerrno>
#include <ctime>

namespace chairlink {
namespace {

int64_t now_ms() noexcept {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return int64_t{t.tv_sec} * 1000 + t.tv_nsec / 1000000;
}

sockaddr_in loopback(int port) noexcept {
  sockaddr_in a{};
  a.sin_family = AF_INET;
  a.sin_port = htons(static_cast<uint16_t>(port));
  a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
  return a;
}

bool wait_for(int fd, short events, int wait_ms) noexcept {
  pollfd p{fd, events, 0};
  return poll(&p, 1, wait_ms) > 0;
}

}  // namespace

bool TcpStream::connect_loopback(int port) noexcept {
  take(socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0));
  sockaddr_in a = loopback(port);
  if (fd_ >= 0 && ::connect(fd_, reinterpret_cast<sockaddr*>(&a), sizeof a) == 0) return true;
  close();
  return false;
}

int TcpStream::read(uint8_t* buf, int cap, int wait_ms) noexcept {
  if (fd_ < 0) return -1;
  if (!wait_for(fd_, POLLIN, wait_ms)) return 0;
  const ssize_t n = recv(fd_, buf, static_cast<size_t>(cap), MSG_DONTWAIT);
  if (n > 0) return static_cast<int>(n);
  return n < 0 && (errno == EAGAIN || errno == EINTR) ? 0 : -1;
}

bool TcpStream::write(const uint8_t* data, size_t len, int wait_ms) noexcept {
  const int64_t until = now_ms() + wait_ms;
  while (len > 0 && fd_ >= 0) {
    const ssize_t n = send(fd_, data, len, MSG_NOSIGNAL | MSG_DONTWAIT);
    if (n > 0) {
      data += n;
      len -= static_cast<size_t>(n);
      continue;
    }
    if (n < 0 && errno != EAGAIN && errno != EINTR) return false;
    const int64_t left = until - now_ms();
    if (left <= 0) return false;
    wait_for(fd_, POLLOUT, static_cast<int>(left));
  }
  return len == 0;
}

int TcpStream::write_some(const uint8_t* data, size_t len) noexcept {
  if (fd_ < 0) return -1;
  const ssize_t n = send(fd_, data, len, MSG_NOSIGNAL | MSG_DONTWAIT);
  if (n >= 0) return static_cast<int>(n);
  return errno == EAGAIN || errno == EINTR ? 0 : -1;
}

void TcpStream::close() noexcept {
  if (fd_ >= 0) ::close(fd_);
  fd_ = -1;
}

TcpListener::~TcpListener() {
  if (fd_ >= 0) ::close(fd_);
}

bool TcpListener::listen_loopback(int port) noexcept {
  if (fd_ >= 0) ::close(fd_);
  fd_ = socket(AF_INET, SOCK_STREAM | SOCK_CLOEXEC, 0);
  if (fd_ < 0) return false;
  const int one = 1;
  setsockopt(fd_, SOL_SOCKET, SO_REUSEADDR, &one, sizeof one);
  sockaddr_in a = loopback(port);
  socklen_t n = sizeof a;
  if (bind(fd_, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0 || listen(fd_, 1) != 0 ||
      getsockname(fd_, reinterpret_cast<sockaddr*>(&a), &n) != 0)
    return false;
  port_ = ntohs(a.sin_port);
  return true;
}

bool TcpListener::accept(TcpStream& out, int wait_ms) noexcept {
  if (fd_ < 0 || !wait_for(fd_, POLLIN, wait_ms)) return false;
  const int c = accept4(fd_, nullptr, nullptr, SOCK_CLOEXEC);
  if (c < 0) return false;
  const int one = 1;
  setsockopt(c, IPPROTO_TCP, TCP_NODELAY, &one, sizeof one);  // a stop does not wait for company
  const int small = 32 << 10;  // a slow reader shows at once, instead of piling up old records in the kernel
  setsockopt(c, SOL_SOCKET, SO_SNDBUF, &small, sizeof small);
  out.take(c);
  return true;
}

}  // namespace chairlink
