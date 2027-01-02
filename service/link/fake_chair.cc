// A fake chair for whoever writes the phone's side: the link's real transport, and frames made from a text file.
// The words are the file's (fake_chair_words.txt); the frames' layout below is PROVISIONAL, CH-IF-002 gives only
// their letters, their content and the closing dot line:
//
//   H <version> <vocabulary hash> <chair> <boot> <session>      both, first
//   S <seq> <chair ms>, then "+ atom" and "- atom" lines        chair -> phone
//   X                                                            phone -> chair: stop
//   C <wish> <made, chair ms> <valid ms> <question or ->, then one atom line
//   R <wish> confirmed | R <wish> refused <reason>
//   T <phone ms>   answered by   T <phone ms> <chair ms>
//
// Each frame ends with a line holding one dot.
#include <poll.h>
#include <sys/stat.h>
#include <unistd.h>

#include <algorithm>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <vector>

#include "carrier_aoa.hh"
#include "carrier_tcp.hh"

using namespace chairlink;

namespace {

uint64_t now_ns() {
  timespec t;
  clock_gettime(CLOCK_MONOTONIC, &t);
  return uint64_t(t.tv_sec) * 1000000000u + uint64_t(t.tv_nsec);
}
uint64_t now_ms() { return now_ns() / 1000000u; }

struct Words {
  std::map<std::string, std::string> one;  // section -> the rest of its header line
  std::vector<std::string> state, stop, wishes;
  std::vector<std::vector<std::string>> changes;
  bool load(const std::string& path) {
    std::ifstream f(path);
    std::string line, section;
    while (std::getline(f, line)) {
      if (line.empty() || line[0] == '#') continue;
      if (line[0] == '[') {
        const size_t e = line.find(']');
        section = line.substr(1, e - 1);
        if (e + 2 < line.size()) one[section] = line.substr(e + 2);
        if (section == "change") changes.emplace_back();
        continue;
      }
      if (section == "state") state.push_back(line);
      else if (section == "stop") stop.push_back(line);
      else if (section == "wishes") wishes.push_back(line);
      else if (section == "change") changes.back().push_back(line);
    }
    return !state.empty() && !wishes.empty() && one.count("vocabulary_hash");
  }
};

// A frame on the screen: what the other side sent cannot steer the terminal.
void show(const char* mark, const std::string& s) {
  std::string out = mark;
  for (char c : s.substr(0, 400)) out += c == '\n' ? '|' : (c >= 32 && c < 127 ? c : '?');
  puts(out.c_str());
  fflush(stdout);
}

struct Chair : Handler {
  const Words& words;
  std::string paired_path;
  bool pair_next = false;
  Session* session = nullptr;
  std::vector<std::string> state;
  uint64_t seq = 0, boot = 0, sessions = 0, next_s = 0, next_change = 0;
  size_t change = 0;
  long long last_wish = -1;  // kept over sessions while the program runs; a real chair keeps it over restarts
  bool other_vocabulary = false;
  bool stopped = false;  // after a stop the script rests until go_on or resume_plan

  explicit Chair(const Words& w) : words(w), state(w.state) {}

  bool paired(const PublicKey& peer) noexcept override {
    if (is_paired(paired_path.c_str(), peer)) return true;
    char hex[65];
    to_hex(peer, hex);
    if (pair_next && add_paired(paired_path.c_str(), peer)) {
      pair_next = false;  // one key, once
      printf("paired %s\n", hex);
      return true;
    }
    printf("unpaired %s\n", hex);
    return false;
  }

  void put(const std::string& body) {
    const std::string f = body + ".\n";
    if (session && session->send(reinterpret_cast<const uint8_t*>(f.data()), f.size())) show("-> ", f);
  }

  void put_state(const std::vector<std::string>& lines) {
    std::string b = "S " + std::to_string(++seq) + " " + std::to_string(now_ms()) + "\n";
    for (const auto& l : lines) b += l + "\n";
    put(b);
  }

  // Applies changes to the held state and sends those that changed something.
  void apply(const std::vector<std::string>& lines) {
    std::vector<std::string> sent;
    for (const auto& l : lines) {
      if (l.size() < 3) continue;
      const std::string atom = l.substr(2);
      const auto at = std::find(state.begin(), state.end(), atom);
      if (l[0] == '+' && at == state.end()) state.push_back(atom), sent.push_back(l);
      if (l[0] == '-' && at != state.end()) state.erase(at), sent.push_back(l);
    }
    put_state(sent);
  }

  void opened(const PublicKey&) noexcept override {
    puts("session open");
    seq = 0;
    other_vocabulary = false;
    const auto get = [&](const char* k) { return words.one.count(k) ? words.one.at(k) : std::string("-"); };
    put("H " + get("version") + " " + get("vocabulary_hash") + " " + get("chair") + " " + std::to_string(boot) + " " +
        std::to_string(++sessions) + "\n");
    std::vector<std::string> whole;
    for (const auto& a : state) whole.push_back("+ " + a);
    put_state(whole);
    next_s = now_ms() + 1000;
    next_change = now_ms() + 2000;
  }

  // Once a second an S frame, empty if nothing changed (2 s without one and the phone holds all as unseen);
  // every 2 s the next change.
  void tick() {
    if (!session || !session->open()) return;
    const uint64_t t = now_ms();
    if (t >= next_change && !stopped && !words.changes.empty()) {
      next_change = t + 2000;
      next_s = t + 1000;
      apply(words.changes[change++ % words.changes.size()]);
    } else if (t >= next_s) {
      next_s = t + 1000;
      put_state({});
    }
  }

  void receipt(const std::string& wish, const char* reason) {
    put("R " + wish + (reason ? " refused " + std::string(reason) : std::string(" confirmed")) + "\n");
  }

  void wish(const std::string& head, const std::string& atom) {
    std::istringstream in(head);
    std::string letter, question;
    long long number = -1, made = -1, valid = -1;
    in >> letter >> number >> made >> valid >> question;
    const std::string name = atom.substr(0, atom.find('('));
    const std::string id = std::to_string(number);
    if (!in || number < 0 || made < 0 || valid < 0) return receipt(id, "not_a_wish");
    if (other_vocabulary) return receipt(id, "other_vocabulary");
    if (number <= last_wish) return receipt(id, "not_newer");
    last_wish = number;
    const long long now = static_cast<long long>(now_ms());
    if (made > now || now - made > valid) return receipt(id, "too_old");
    if (std::find(words.wishes.begin(), words.wishes.end(), name) == words.wishes.end())
      return receipt(id, "unknown_word");
    if (name == "agree" || name == "never_mind") {
      const std::string prefix = "asks(" + question + ",";
      if (std::none_of(state.begin(), state.end(), [&](const std::string& a) { return a.rfind(prefix, 0) == 0; }))
        return receipt(id, "no_question");
    }
    receipt(id, nullptr);
    if (stopped && (name == "go_on" || name == "resume_plan")) restart();
  }

  // Back to the first state, and the script from its start.
  void restart() {
    std::vector<std::string> lines;
    for (const auto& a : state)
      if (std::find(words.state.begin(), words.state.end(), a) == words.state.end()) lines.push_back("- " + a);
    for (const auto& a : words.state) lines.push_back("+ " + a);
    stopped = false;
    change = 0;
    next_change = now_ms() + 2000;
    apply(lines);
  }

  void frame(const uint8_t* data, size_t len) noexcept override {
    const std::string f(reinterpret_cast<const char*>(data), len);
    show("<- ", f);
    // Stop first: it needs a paired phone and nothing more, however the rest of the frame looks.
    if (!f.empty() && f[0] == 'X') {
      puts("STOP");
      stopped = true;
      return apply(words.stop);
    }
    if (f.size() < 3 || f.compare(f.size() - 3, 3, "\n.\n") != 0) return show("?? no closing dot line: ", f);
    const std::string head = f.substr(0, f.find('\n'));
    const std::string rest = f.substr(head.size() + 1);
    if (f[0] == 'H') {
      std::istringstream in(head);
      std::string letter, version, hash;
      in >> letter >> version >> hash;
      other_vocabulary = !words.one.count("vocabulary_hash") || hash != words.one.at("vocabulary_hash");
      if (other_vocabulary) puts("the phone has another vocabulary: no wish is taken, only stop");
    } else if (f[0] == 'C') {
      wish(head, rest.substr(0, rest.find('\n')));
    } else if (f[0] == 'T') {
      put(head + " " + std::to_string(now_ms()) + "\n");
    }
  }

  void ended(End why, const PublicKey&) noexcept override { printf("session ended: %s\n", end_text(why)); }
};

void run(ByteStream& stream, const KeyPair& key, Chair& chair, const Options& opt) {
  Session s(stream, key, chair, opt);
  chair.session = &s;
  while (s.step(now_ns(), 50)) chair.tick();
  chair.session = nullptr;
  fflush(stdout);
}

int usage() {
  fputs(
      "fake_chair keygen FILE                    make the chair's key (mode 0600), print its public half\n"
      "fake_chair (--tcp PORT | --usb VID[:PID]) --key FILE --paired FILE\n"
      "           [--pair] [--words FILE] [--idle SECONDS] [--serial TEXT] [--rev34] [--once]\n"
      "  --tcp    listen on 127.0.0.1:PORT (with a phone: adb reverse tcp:PORT tcp:PORT)\n"
      "  --usb    the cable: the phone's USB vendor (and product) id, in hex\n"
      "  --pair   accept one new phone key, once\n"
      "  --idle   end a session after so long without a frame (default 2, as the chair; 0: never)\n"
      "  --rev34  Noise as its specification has it, not as the phone application speaks it\n",
      stderr);
  return 2;
}

}  // namespace

int main(int argc, char** argv) {
  std::vector<std::string> a(argv + 1, argv + argc);
  const char* error = "";
  if (a.size() == 2 && a[0] == "keygen") {
    PublicKey pub;
    if (!keygen_file(a[1].c_str(), pub, error)) return fprintf(stderr, "%s\n", error), 1;
    char hex[65];
    to_hex(pub, hex);
    printf("%s\n", hex);
    return 0;
  }
  std::string key_path, paired_path, words_path, usb, serial = "0";
  int port = -1;
  bool pair = false, once = false;
  Options opt;
  for (size_t i = 0; i < a.size(); i++) {
    const auto value = [&]() { return i + 1 < a.size() ? a[++i] : std::string(); };
    if (a[i] == "--tcp") port = atoi(value().c_str());
    else if (a[i] == "--usb") usb = value();
    else if (a[i] == "--key") key_path = value();
    else if (a[i] == "--paired") paired_path = value();
    else if (a[i] == "--words") words_path = value();
    else if (a[i] == "--serial") serial = value();
    else if (a[i] == "--idle") opt.idle_ms = atoi(value().c_str()) * 1000;
    else if (a[i] == "--pair") pair = true;
    else if (a[i] == "--once") once = true;
    else if (a[i] == "--rev34") opt.dialect = Dialect::rev34;
    else return usage();
  }
  if (key_path.empty() || paired_path.empty() || (port < 0) == usb.empty()) return usage();
  if (words_path.empty()) {
    const std::string self = argv[0];
    words_path = self.substr(0, self.find_last_of('/') + 1) + "fake_chair_words.txt";
    if (access(words_path.c_str(), R_OK) != 0) words_path = "fake_chair_words.txt";
  }
  Words words;
  if (!words.load(words_path)) return fprintf(stderr, "no words in %s\n", words_path.c_str()), 1;
  KeyPair key;
  if (!load_key_file(key_path.c_str(), key, error)) return fprintf(stderr, "%s\n", error), 1;
  char hex[65];
  to_hex(key.pub, hex);
  printf("the chair's public key: %s\n", hex);
  Chair chair(words);
  chair.paired_path = paired_path;
  chair.pair_next = pair;
  chair.boot = now_ms();

  if (port >= 0) {
    TcpListener l;
    if (!l.listen_loopback(port)) return fprintf(stderr, "cannot listen on 127.0.0.1:%d\n", port), 1;
    printf("listening on 127.0.0.1:%d\n", l.port());
    fflush(stdout);
    for (;;) {
      TcpStream s;
      if (!l.accept(s, 1000)) continue;
      run(s, key, chair, opt);
      if (once) return 0;
    }
  }

  auto host = system_usb();
  if (!host) return fputs("built without USB (libusb), or USB cannot be reached\n", stderr), 1;
  char* end = nullptr;
  const long vendor = strtol(usb.c_str(), &end, 16);
  const long product = *end == ':' ? strtol(end + 1, nullptr, 16) : -1;
  if (vendor <= 0 || vendor > 0xffff || product > 0xffff) return usage();
  AccessoryId id;
  id.serial = serial.c_str();
  opt.handshake_ms = 30000;  // the phone may still be asking its person
  puts("waiting for the phone on USB");
  fflush(stdout);
  for (;;) {
    auto s = open_accessory(*host, uint16_t(vendor), int(product), id);
    if (!s) {
      poll(nullptr, 0, 500);
      continue;
    }
    run(*s, key, chair, opt);
    if (once) return 0;
  }
}
