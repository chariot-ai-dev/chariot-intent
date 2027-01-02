// A carrier for development: TCP on the loopback address only (`adb reverse`), never on a network.
#pragma once
#include "frames.hh"

namespace chairlink {

class TcpStream : public ByteStream {
 public:
  TcpStream() = default;
  explicit TcpStream(int fd) noexcept : fd_(fd) {}
  ~TcpStream() override { close(); }
  TcpStream(const TcpStream&) = delete;
  TcpStream& operator=(const TcpStream&) = delete;
  void take(int fd) noexcept { close(); fd_ = fd; }
  bool connect_loopback(int port) noexcept;
  int read(uint8_t* buf, int cap, int wait_ms) noexcept override;
  bool write(const uint8_t* data, size_t len, int wait_ms) noexcept override;
  int write_some(const uint8_t* data, size_t len) noexcept override;
  void close() noexcept override;

 private:
  int fd_ = -1;
};

class TcpListener {
 public:
  ~TcpListener();
  // port 0: any free one; port() says which.
  bool listen_loopback(int port) noexcept;
  int port() const noexcept { return port_; }
  // A connection into out, or false when none came within wait_ms.
  bool accept(TcpStream& out, int wait_ms) noexcept;

 private:
  int fd_ = -1, port_ = 0;
};

}  // namespace chairlink
