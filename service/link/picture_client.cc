#include "picture_client.hh"

#include <sys/socket.h>
#include <sys/un.h>
#include <unistd.h>

#include <cerrno>
#include <cstdio>
#include <cstring>

namespace chairlink {
namespace {
constexpr uint64_t kPatienceMs = 1000;
}

PictureClient::PictureClient(const char* path) noexcept : data_(std::make_unique<uint8_t[]>(chair::kPictureBytesMax)) {
  if (snprintf(path_, sizeof path_, "%s", path) >= static_cast<int>(sizeof path_)) path_[0] = 0;  // too long: none
}

void PictureClient::drop() noexcept {
  if (fd_ >= 0) close(fd_);
  fd_ = -1;
  busy_ = false;
  have_ = 0;
}

bool PictureClient::ask(chair::PictureView view, uint64_t after, uint64_t now) noexcept {
  if (fd_ < 0) {
    if (!path_[0]) return false;
    sockaddr_un a{};
    a.sun_family = AF_UNIX;
    memcpy(a.sun_path, path_, sizeof a.sun_path);
    fd_ = socket(AF_UNIX, SOCK_STREAM | SOCK_NONBLOCK | SOCK_CLOEXEC, 0);
    // A local socket connects at once or not at all.
    if (fd_ < 0 || connect(fd_, reinterpret_cast<sockaddr*>(&a), sizeof a) != 0) return drop(), false;
  }
  ask_ = chair::PictureAsk{};
  ask_.view = view;
  ask_.after = after;
  if (send(fd_, &ask_, sizeof ask_, MSG_NOSIGNAL) != static_cast<ssize_t>(sizeof ask_)) return drop(), false;
  busy_ = true;
  have_ = 0;
  since_ms_ = now;
  return true;
}

PictureClient::Answer PictureClient::get(chair::PictureView view, uint64_t after, uint64_t now, Got& got) noexcept {
  if (!busy_) return ask(view, after, now) ? Answer::pending : Answer::none;
  constexpr size_t kHead = sizeof head_;
  while (true) {
    uint8_t* to;
    size_t want;
    if (have_ < kHead) {
      to = reinterpret_cast<uint8_t*>(&head_) + have_;
      want = kHead - have_;
    } else {
      to = data_.get() + (have_ - kHead);
      want = kHead + head_.bytes - have_;
    }
    if (want) {
      const ssize_t n = recv(fd_, to, want, 0);
      if (n < 0 && (errno == EAGAIN || errno == EINTR)) break;
      if (n <= 0) return drop(), Answer::none;
      have_ += static_cast<size_t>(n);
    }
    if (have_ == kHead) {
      const bool picture = head_.status == chair::PictureStatus::picture;
      if (head_.magic != chair::kPictureMagic || head_.bytes > chair::kPictureBytesMax || picture != (head_.bytes > 0))
        return drop(), Answer::none;
    }
    if (have_ >= kHead && have_ == kHead + head_.bytes) {
      busy_ = false;
      // The answer to an older question is not the phone's picture: ask the one that is wanted now.
      if (ask_.view != view || ask_.after != after)
        return ask(view, after, now) ? Answer::pending : Answer::none;
      if (head_.status != chair::PictureStatus::picture || head_.view != view) return Answer::none;
      got.data = data_.get();
      got.head = head_;
      return Answer::ready;
    }
  }
  if (now - since_ms_ >= kPatienceMs) return drop(), Answer::none;
  return Answer::pending;
}

}  // namespace chairlink
