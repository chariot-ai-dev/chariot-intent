#include "noise.hh"

#include <fcntl.h>
#include <openssl/core_names.h>
#include <openssl/crypto.h>
#include <openssl/evp.h>
#include <openssl/hmac.h>
#include <openssl/sha.h>
#include <sys/stat.h>
#include <unistd.h>

#include <cstdio>
#include <cstring>

namespace chairlink {
namespace {

constexpr char kName[] = "Noise_XX_25519_AESGCM_SHA256";  // 28 bytes: padded with zeros into h

bool hmac(const uint8_t* key, const uint8_t* data, size_t len, uint8_t out[32]) noexcept {
  unsigned n = 0;
  static const uint8_t none = 0;
  return HMAC(EVP_sha256(), key, 32, len ? data : &none, len, out, &n) != nullptr && n == 32;
}

// Noise's HKDF with two outputs.
bool hkdf2(const uint8_t ck[32], const uint8_t* ikm, size_t len, uint8_t a[32], uint8_t b[32]) noexcept {
  uint8_t temp[32], in[33], out1[32];
  const uint8_t one = 1;
  bool ok = hmac(ck, ikm, len, temp) && hmac(temp, &one, 1, out1);
  if (ok) {
    memcpy(in, out1, 32);
    in[32] = 2;
    ok = hmac(temp, in, 33, b);
  }
  if (ok) memcpy(a, out1, 32);
  OPENSSL_cleanse(temp, sizeof temp);
  OPENSSL_cleanse(in, sizeof in);
  OPENSSL_cleanse(out1, sizeof out1);
  return ok;
}

bool x25519(const uint8_t priv[32], const uint8_t pub[32], uint8_t out[32]) noexcept {
  EVP_PKEY* mine = EVP_PKEY_new_raw_private_key(EVP_PKEY_X25519, nullptr, priv, 32);
  EVP_PKEY* theirs = EVP_PKEY_new_raw_public_key(EVP_PKEY_X25519, nullptr, pub, 32);
  EVP_PKEY_CTX* ctx = mine ? EVP_PKEY_CTX_new(mine, nullptr) : nullptr;
  size_t n = 32;
  bool ok = ctx && theirs && EVP_PKEY_derive_init(ctx) == 1 && EVP_PKEY_derive_set_peer(ctx, theirs) == 1 &&
            EVP_PKEY_derive(ctx, out, &n) == 1 && n == 32;
  static const uint8_t zero[32] = {};
  if (ok && CRYPTO_memcmp(out, zero, 32) == 0) ok = false;  // a point of small order
  EVP_PKEY_CTX_free(ctx);
  EVP_PKEY_free(theirs);
  EVP_PKEY_free(mine);
  if (!ok) OPENSSL_cleanse(out, 32);
  return ok;
}

int nibble(char c) noexcept {
  if (c >= '0' && c <= '9') return c - '0';
  if (c >= 'a' && c <= 'f') return c - 'a' + 10;
  if (c >= 'A' && c <= 'F') return c - 'A' + 10;
  return -1;
}

bool from_hex(const char* s, uint8_t out[32]) noexcept {
  for (int i = 0; i < 32; i++) {
    int a = nibble(s[2 * i]);
    int b = a < 0 ? -1 : nibble(s[2 * i + 1]);
    if (b < 0) return false;
    out[i] = static_cast<uint8_t>(a << 4 | b);
  }
  return s[64] == '\0' || s[64] == '\n' || s[64] == '\r' || s[64] == ' ' || s[64] == '\t';
}

bool write_all(int fd, const char* p, size_t n) noexcept {
  while (n > 0) {
    ssize_t w = write(fd, p, n);
    if (w <= 0) return false;
    p += w;
    n -= static_cast<size_t>(w);
  }
  return true;
}

}  // namespace

KeyPair::~KeyPair() { OPENSSL_cleanse(priv.data(), priv.size()); }

bool from_private(const uint8_t priv[32], KeyPair& out) noexcept {
  memcpy(out.priv.data(), priv, 32);
  EVP_PKEY* k = EVP_PKEY_new_raw_private_key(EVP_PKEY_X25519, nullptr, priv, 32);
  size_t n = 32;
  bool ok = k && EVP_PKEY_get_raw_public_key(k, out.pub.data(), &n) == 1 && n == 32;
  EVP_PKEY_free(k);
  return ok;
}

bool generate(KeyPair& out) noexcept {
  EVP_PKEY_CTX* ctx = EVP_PKEY_CTX_new_id(EVP_PKEY_X25519, nullptr);
  EVP_PKEY* k = nullptr;
  uint8_t priv[32];
  size_t n = 32;
  bool ok = ctx && EVP_PKEY_keygen_init(ctx) == 1 && EVP_PKEY_keygen(ctx, &k) == 1 &&
            EVP_PKEY_get_raw_private_key(k, priv, &n) == 1 && n == 32 && from_private(priv, out);
  OPENSSL_cleanse(priv, sizeof priv);
  EVP_PKEY_free(k);
  EVP_PKEY_CTX_free(ctx);
  return ok;
}

Cipher::Cipher() : ctx_(EVP_CIPHER_CTX_new()) {}
Cipher::~Cipher() { EVP_CIPHER_CTX_free(ctx_); }

void Cipher::drop() noexcept {
  keyed_ = false;
  if (ctx_) EVP_CIPHER_CTX_reset(ctx_);
}

bool Cipher::set_key(const uint8_t key[32], uint64_t first_nonce) noexcept {
  keyed_ = ctx_ && EVP_CipherInit_ex(ctx_, EVP_aes_256_gcm(), nullptr, key, nullptr, 1) == 1;
  n_ = first_nonce;
  return keyed_;
}

bool Cipher::seal(const uint8_t* ad, size_t ad_len, const uint8_t* in, size_t len, uint8_t* out) noexcept {
  // Noise reserves the last nonce.
  if (!keyed_ || n_ == UINT64_MAX || len > (1u << 30)) return false;
  uint8_t iv[12] = {};
  for (int i = 0; i < 8; i++) iv[11 - i] = static_cast<uint8_t>(n_ >> (8 * i));
  int n = 0;
  bool ok = EVP_CipherInit_ex(ctx_, nullptr, nullptr, nullptr, iv, 1) == 1 &&
            (ad_len == 0 || EVP_CipherUpdate(ctx_, nullptr, &n, ad, static_cast<int>(ad_len)) == 1) &&
            (len == 0 || EVP_CipherUpdate(ctx_, out, &n, in, static_cast<int>(len)) == 1) &&
            EVP_CipherFinal_ex(ctx_, out + len, &n) == 1 &&
            EVP_CIPHER_CTX_ctrl(ctx_, EVP_CTRL_GCM_GET_TAG, kTagLen, out + len) == 1;
  n_++;
  if (!ok) drop();
  return ok;
}

bool Cipher::open(const uint8_t* ad, size_t ad_len, const uint8_t* in, size_t len, uint8_t* out) noexcept {
  if (!keyed_ || n_ == UINT64_MAX || len < kTagLen || len > (1u << 30)) return false;
  const size_t plain = len - kTagLen;
  uint8_t iv[12] = {}, tag[kTagLen];
  for (int i = 0; i < 8; i++) iv[11 - i] = static_cast<uint8_t>(n_ >> (8 * i));
  memcpy(tag, in + plain, kTagLen);
  int n = 0;
  bool ok = EVP_CipherInit_ex(ctx_, nullptr, nullptr, nullptr, iv, 0) == 1 &&
            (ad_len == 0 || EVP_CipherUpdate(ctx_, nullptr, &n, ad, static_cast<int>(ad_len)) == 1) &&
            (plain == 0 || EVP_CipherUpdate(ctx_, out, &n, in, static_cast<int>(plain)) == 1) &&
            EVP_CIPHER_CTX_ctrl(ctx_, EVP_CTRL_GCM_SET_TAG, kTagLen, tag) == 1 &&
            EVP_CipherFinal_ex(ctx_, out + plain, &n) == 1;
  n_++;
  if (!ok) {
    if (plain) OPENSSL_cleanse(out, plain);
    drop();
  }
  return ok;
}

Handshake::Handshake(bool initiator, const KeyPair& statics, Dialect dialect, const void* prologue,
                     size_t prologue_len) noexcept
    : initiator_(initiator), dialect_(dialect), s_(statics) {
  memcpy(h_.data(), kName, sizeof(kName) - 1);
  ck_ = h_;
  ok_ = mix_hash(static_cast<const uint8_t*>(prologue), prologue_len) && generate(e_);
}

Handshake::~Handshake() {
  OPENSSL_cleanse(ck_.data(), ck_.size());
  OPENSSL_cleanse(h_.data(), h_.size());
}

bool Handshake::fail() noexcept {
  ok_ = false;
  k_.drop();
  OPENSSL_cleanse(ck_.data(), ck_.size());
  return false;
}

bool Handshake::mix_hash(const uint8_t* p, size_t len) noexcept {
  SHA256_CTX c;
  return SHA256_Init(&c) == 1 && SHA256_Update(&c, h_.data(), 32) == 1 && (len == 0 || SHA256_Update(&c, p, len) == 1) &&
         SHA256_Final(h_.data(), &c) == 1;
}

bool Handshake::mix_key(const uint8_t* ikm, size_t len) noexcept {
  uint8_t k[32];
  bool ok = hkdf2(ck_.data(), ikm, len, ck_.data(), k) && k_.set_key(k);
  OPENSSL_cleanse(k, sizeof k);
  return ok;
}

bool Handshake::mix_dh(const KeyPair& mine, const PublicKey& theirs) noexcept {
  uint8_t dh[32];
  bool ok = x25519(mine.priv.data(), theirs.data(), dh) && mix_key(dh, 32);
  OPENSSL_cleanse(dh, sizeof dh);
  return ok;
}

// mix_key has set a fresh key with nonce 0 before each use, as in this pattern each key seals at most two texts.
bool Handshake::encrypt_and_hash(const uint8_t* in, size_t len, uint8_t* out) noexcept {
  return k_.seal(h_.data(), 32, in, len, out) && mix_hash(out, len + kTagLen);
}

bool Handshake::decrypt_and_hash(const uint8_t* in, size_t len, uint8_t* out) noexcept {
  uint8_t next[32];
  SHA256_CTX c;
  if (SHA256_Init(&c) != 1 || SHA256_Update(&c, h_.data(), 32) != 1 || SHA256_Update(&c, in, len) != 1 ||
      SHA256_Final(next, &c) != 1 || !k_.open(h_.data(), 32, in, len, out))
    return false;
  memcpy(h_.data(), next, 32);
  return true;
}

bool Handshake::write(const uint8_t* payload, size_t len, uint8_t* out, size_t cap, size_t& out_len) noexcept {
  out_len = 0;
  const bool mine = initiator_ ? (step_ == 0 || step_ == 2) : step_ == 1;
  if (!ok_ || !mine || len > 65535) return false;
  if (step_ == 0) {
    if (len != 0 || cap < 32) return fail();
    memcpy(out, e_.pub.data(), 32);
    if (!mix_hash(out, 32) || (dialect_ == Dialect::rev34 && !mix_hash(nullptr, 0))) return fail();
    out_len = 32;
  } else if (step_ == 1) {
    const size_t need = 32 + 48 + len + kTagLen;
    if (cap < need) return fail();
    memcpy(out, e_.pub.data(), 32);
    if (!mix_hash(out, 32) || !mix_dh(e_, re_) ||               // e, ee
        !encrypt_and_hash(s_.pub.data(), 32, out + 32) ||       // s
        !mix_dh(s_, re_) ||                                     // es
        !encrypt_and_hash(payload, len, out + 80))
      return fail();
    out_len = need;
  } else {
    const size_t need = 48 + len + kTagLen;
    if (cap < need) return fail();
    if (!encrypt_and_hash(s_.pub.data(), 32, out) || !mix_dh(s_, re_) ||  // s, se
        !encrypt_and_hash(payload, len, out + 48))
      return fail();
    out_len = need;
  }
  step_++;
  return true;
}

bool Handshake::read(const uint8_t* msg, size_t len, uint8_t* payload, size_t cap, size_t& payload_len) noexcept {
  payload_len = 0;
  const bool theirs = initiator_ ? step_ == 1 : (step_ == 0 || step_ == 2);
  if (!ok_ || !theirs) return false;
  if (step_ == 0) {
    if (len != 32) return fail();
    memcpy(re_.data(), msg, 32);
    if (!mix_hash(msg, 32) || (dialect_ == Dialect::rev34 && !mix_hash(nullptr, 0))) return fail();
  } else if (step_ == 1) {
    if (len < 32 + 48 + kTagLen || len - 32 - 48 - kTagLen > cap) return fail();
    memcpy(re_.data(), msg, 32);
    if (!mix_hash(msg, 32) || !mix_dh(e_, re_) || !decrypt_and_hash(msg + 32, 48, rs_.data()) || !mix_dh(e_, rs_) ||
        !decrypt_and_hash(msg + 80, len - 80, payload))
      return fail();
    payload_len = len - 80 - kTagLen;
  } else {
    if (len < 48 + kTagLen || len - 48 - kTagLen > cap) return fail();
    if (!decrypt_and_hash(msg, 48, rs_.data()) || !mix_dh(e_, rs_) || !decrypt_and_hash(msg + 48, len - 48, payload))
      return fail();
    payload_len = len - 48 - kTagLen;
  }
  step_++;
  return true;
}

bool Handshake::split(Cipher& send, Cipher& recv) noexcept {
  if (!done()) return false;
  uint8_t a[32], b[32];
  bool ok = hkdf2(ck_.data(), nullptr, 0, a, b) && send.set_key(initiator_ ? a : b) && recv.set_key(initiator_ ? b : a);
  OPENSSL_cleanse(a, sizeof a);
  OPENSSL_cleanse(b, sizeof b);
  // Once only.
  ok_ = false;
  k_.drop();
  OPENSSL_cleanse(ck_.data(), ck_.size());
  OPENSSL_cleanse(e_.priv.data(), e_.priv.size());
  return ok;
}

void to_hex(const PublicKey& key, char out[65]) noexcept {
  for (int i = 0; i < 32; i++) snprintf(out + 2 * i, 3, "%02x", key[i]);
}

bool keygen_file(const char* path, PublicKey& pub, const char*& error) noexcept {
  KeyPair k;
  if (!generate(k)) return error = "no key could be made", false;
  char line[66];
  for (int i = 0; i < 32; i++) snprintf(line + 2 * i, 3, "%02x", k.priv[i]);
  line[64] = '\n';
  // Never over an existing key.
  int fd = open(path, O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC, 0600);
  bool ok = fd >= 0 && fchmod(fd, 0600) == 0 && write_all(fd, line, 65);
  if (fd >= 0) close(fd);
  OPENSSL_cleanse(line, sizeof line);
  if (!ok) return error = fd < 0 ? "the key file exists or cannot be made" : "the key file could not be written", false;
  pub = k.pub;
  return true;
}

bool load_key_file(const char* path, KeyPair& out, const char*& error) noexcept {
  int fd = open(path, O_RDONLY | O_CLOEXEC);
  if (fd < 0) return error = "the key file cannot be opened", false;
  struct stat st;
  char line[67] = {};
  uint8_t priv[32];
  bool ok = false;
  if (fstat(fd, &st) != 0 || !S_ISREG(st.st_mode))
    error = "the key file is not a file";
  else if (st.st_mode & 077)
    error = "the key file is open to others (it must be mode 0600)";
  else if (ssize_t n = read(fd, line, 66); n < 64 || n > 65 || !from_hex(line, priv))
    error = "the key file does not hold a key";
  else if (!from_private(priv, out))
    error = "the key cannot be used";
  else
    ok = true;
  close(fd);
  OPENSSL_cleanse(line, sizeof line);
  OPENSSL_cleanse(priv, sizeof priv);
  return ok;
}

bool is_paired(const char* path, const PublicKey& key) noexcept {
  FILE* f = fopen(path, "re");
  if (!f) return false;
  char line[256];
  uint8_t k[32];
  bool found = false, line_start = true;
  while (fgets(line, sizeof line, f)) {
    if (line_start && line[0] != '#' && from_hex(line, k) && CRYPTO_memcmp(k, key.data(), 32) == 0) found = true;
    line_start = strchr(line, '\n') != nullptr;
  }
  fclose(f);
  return found;
}

bool add_paired(const char* path, const PublicKey& key) noexcept {
  if (is_paired(path, key)) return true;
  char hex[66];
  to_hex(key, hex);
  hex[64] = '\n';
  int fd = open(path, O_RDWR | O_APPEND | O_CREAT | O_CLOEXEC, 0600);
  if (fd < 0) return false;
  off_t end = lseek(fd, 0, SEEK_END);
  char last = '\n';
  if (end > 0 && pread(fd, &last, 1, end - 1) != 1) last = '\0';
  bool ok = (last == '\n' || write_all(fd, "\n", 1)) && write_all(fd, hex, 65) && fsync(fd) == 0;
  close(fd);
  return ok;
}

}  // namespace chairlink
