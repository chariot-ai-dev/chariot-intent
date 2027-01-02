// Fails when contract/gen is not what contract/chair_link.contract gives: runs `gen.py --check`.
#include <unistd.h>

#include <cstdio>

int main(int argc, char** argv) {
  if (argc != 2) return 2;
  execlp("python3", "python3", "-I", argv[1], "--check", static_cast<char*>(nullptr));
  perror("python3");
  return 1;
}
