// Noise_XX_25519_AESGCM_SHA256 for the phone link (CH-IF-002, "The link"). The chair is the responder; the
// initiator is here for the tests. Every primitive is OpenSSL's (libcrypto, Apache-2.0).
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>

struct evp_cipher_ctx_st;

namespace chairlink {

constexpr size_t kKeyLen = 32;
constexpr size_t kTagLen = 16;
constexpr char kPrologue[] = "chair_link 1";

using PublicKey = std::array<uint8_t, kKeyLen>;

// A key pair; the private half is wiped when it goes.
struct KeyPair {
  std::array<uint8_t, kKeyLen> priv{};
  PublicKey pub{};
  KeyPair() = default;
  KeyPair(const KeyPair&) = delete;
  KeyPair& operator=(const KeyPair&) = delete;
  ~KeyPair();
};

bool generate(KeyPair& out) noexcept;
bool from_private(const uint8_t priv[kKeyLen], KeyPair& out) noexcept;

// One direction of the transport: AES-GCM with a counting nonce. Any failure leaves it dead.
class Cipher {
 public:
  Cipher();
  ~Cipher();
  Cipher(const Cipher&) = delete;
  Cipher& operator=(const Cipher&) = delete;
  bool set_key(const uint8_t key[kKeyLen], uint64_t first_nonce = 0) noexcept;
  // out takes len + kTagLen bytes; out may be in.
  bool seal(const uint8_t* ad, size_t ad_len, const uint8_t* in, size_t len, uint8_t* out) noexcept;
  // len counts the tag; out takes len - kTagLen bytes; out may be in.
  bool open(const uint8_t* ad, size_t ad_len, const uint8_t* in, size_t len, uint8_t* out) noexcept;
  void drop() noexcept;

 private:
  evp_cipher_ctx_st* ctx_;
  uint64_t n_ = 0;
  bool keyed_ = false;
};

// What is mixed into the hash after the first message's key. The Noise specification (rev. 34) mixes the empty
// payload there; the phone application's implementation, as WhatsApp's, leaves that step out. The two do not
// understand each other, so the chair takes the phone's form unless told otherwise.
enum class Dialect { phone, rev34 };

// The three messages: 0 = e (initiator), 1 = e, ee, s, es (responder), 2 = s, se (initiator).
class Handshake {
 public:
  Handshake(bool initiator, const KeyPair& statics, Dialect dialect = Dialect::phone,
            const void* prologue = kPrologue, size_t prologue_len = sizeof(kPrologue) - 1) noexcept;
  ~Handshake();
  Handshake(const Handshake&) = delete;
  Handshake& operator=(const Handshake&) = delete;

  // The next message to send. The first carries no payload.
  bool write(const uint8_t* payload, size_t len, uint8_t* out, size_t cap, size_t& out_len) noexcept;
  // The next message received; payload takes the plain payload (may be in-place safe: a separate buffer).
  bool read(const uint8_t* msg, size_t len, uint8_t* payload, size_t cap, size_t& payload_len) noexcept;
  bool done() const noexcept { return step_ == 3 && ok_; }
  // Their static key: known to the responder when done.
  const PublicKey& peer() const noexcept { return rs_; }
  bool split(Cipher& send, Cipher& recv) noexcept;

 private:
  bool mix_hash(const uint8_t* p, size_t len) noexcept;
  bool mix_key(const uint8_t* ikm, size_t len) noexcept;
  bool mix_dh(const KeyPair& mine, const PublicKey& theirs) noexcept;
  bool encrypt_and_hash(const uint8_t* in, size_t len, uint8_t* out) noexcept;
  bool decrypt_and_hash(const uint8_t* in, size_t len, uint8_t* out) noexcept;
  bool fail() noexcept;

  const bool initiator_;
  const Dialect dialect_;
  const KeyPair& s_;
  KeyPair e_;
  PublicKey re_{}, rs_{};
  std::array<uint8_t, 32> h_{}, ck_{};
  Cipher k_;
  int step_ = 0;
  bool ok_ = true;
};

// Key files. A private key file is readable by its owner alone (mode 0600), or it is not used.
// Errors are fixed texts without key material.
bool keygen_file(const char* path, PublicKey& pub, const char*& error) noexcept;
bool load_key_file(const char* path, KeyPair& out, const char*& error) noexcept;

// The paired phones: one public key in hex a line, '#' starts a comment. A missing file pairs nobody.
bool is_paired(const char* path, const PublicKey& key) noexcept;
bool add_paired(const char* path, const PublicKey& key) noexcept;

void to_hex(const PublicKey& key, char out[2 * kKeyLen + 1]) noexcept;

}  // namespace chairlink
