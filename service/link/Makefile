# The phone link's transport, its tests and the fake chair, built with the system's compiler, OpenSSL 3 and, if it
# is there, libusb. Not part of the Bazel build yet.
#   make            the fake chair and the tests into $(OUT)
#   make check      the tests under AddressSanitizer and UBSan
#   make fuzz       30 s of random input
CXX ?= g++
OUT ?= ../../out
FLAGS = -std=c++20 -O1 -g -Wall -Wextra -Wno-deprecated-declarations
ifeq ($(shell pkg-config --exists libusb-1.0 && echo y),y)
USB_FLAGS = -DCHAIRLINK_LIBUSB
USB_LIBS = -lusb-1.0
endif
SRC = noise.cc frames.cc carrier_tcp.cc carrier_aoa.cc carrier_aoa_libusb.cc
HDR = noise.hh frames.hh carrier_tcp.hh carrier_aoa.hh
SAN = -fsanitize=address,undefined -fno-sanitize-recover=all

all: $(OUT)/fake_chair $(OUT)/link_test

$(OUT)/fake_chair: fake_chair.cc $(SRC) $(HDR) fake_chair_words.txt
	@mkdir -p $(OUT)
	$(CXX) $(FLAGS) $(USB_FLAGS) fake_chair.cc $(SRC) -o $@ -lcrypto $(USB_LIBS)
	cp fake_chair_words.txt $(OUT)/

$(OUT)/link_test: test/link_test.cc $(SRC) $(HDR)
	@mkdir -p $(OUT)
	$(CXX) $(FLAGS) $(SAN) $(USB_FLAGS) -I. test/link_test.cc $(SRC) -o $@ -lcrypto $(USB_LIBS)

check: $(OUT)/link_test
	$(OUT)/link_test

fuzz: $(OUT)/link_test
	$(OUT)/link_test fuzz 30

.PHONY: all check fuzz
