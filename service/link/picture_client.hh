// The asker's side of chair/picture.hh: one question at a time to the picture service, never waiting. A service that is
// absent, slow or says nonsense is "no update".
#pragma once
#include <memory>

#include "chair/picture.hh"

namespace chairlink {

class PictureClient {
 public:
  enum class Answer { none, ready, pending };
  struct Got {
    const uint8_t* data = nullptr;
    chair::PictureHead head;
  };

  explicit PictureClient(const char* path) noexcept;
  ~PictureClient() { drop(); }
  PictureClient(const PictureClient&) = delete;
  PictureClient& operator=(const PictureClient&) = delete;

  // Call again with the same view and number while it says pending. The bytes of `got` last until the next call.
  Answer get(chair::PictureView view, uint64_t after, uint64_t now_ms, Got& got) noexcept;
  void drop() noexcept;

 private:
  bool ask(chair::PictureView view, uint64_t after, uint64_t now_ms) noexcept;

  char path_[108] = {};
  int fd_ = -1;
  bool busy_ = false;
  chair::PictureAsk ask_{};
  chair::PictureHead head_{};
  size_t have_ = 0;  // of the answer: head, then bytes
  uint64_t since_ms_ = 0;
  std::unique_ptr<uint8_t[]> data_;
};

}  // namespace chairlink
