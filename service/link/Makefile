# The phone link: transport, records, tests and the fake chair, with the system's compiler, OpenSSL 3 and, if it is
# there, libusb. Bazel builds the same (BUILD.bazel).
#   make            the fake chair and the tests into $(OUT)
#   make check      the tests under AddressSanitizer and UBSan, and that the generated code is current
#   make check-go   the Go codec against the C++ one
#   make fuzz       30 s of random input to the transport
#   make gen        the code from contract/chair_link.contract
CXX ?= g++
GO ?= go
OUT ?= ../../out
CONTRACTS ?= ../../../chariot-contracts/include
FLAGS = -std=c++17 -O1 -g -Wall -Wextra -Wno-deprecated-declarations -I. -I$(CONTRACTS)
ifeq ($(shell pkg-config --exists libusb-1.0 && echo y),y)
USB_FLAGS = -DCHAIRLINK_LIBUSB
USB_LIBS = -lusb-1.0
endif
SRC = usb_hub.cc noise.cc frames.cc carrier_tcp.cc carrier_aoa.cc carrier_aoa_libusb.cc chair_side.cc contract/gen/chair_link.cc \
	chair_facts.cc picture_client.cc link_service.cc
HDR = usb_hub.hh noise.hh frames.hh carrier_tcp.hh carrier_aoa.hh chair_side.hh test_picture.hh chair_facts.hh picture_client.hh link_service.hh contract/pb.hh contract/gen/chair_link.hh
SAN = -fsanitize=address,undefined -fno-sanitize-recover=all

TESTS = $(OUT)/link_test $(OUT)/chair_test $(OUT)/facts_test $(OUT)/service_test

all: $(OUT)/fake_chair $(TESTS)

$(OUT)/fake_chair: fake_chair.cc $(SRC) $(HDR) fake_chair_script.txt
	@mkdir -p $(OUT)
	$(CXX) $(FLAGS) $(USB_FLAGS) fake_chair.cc $(SRC) -o $@ -lcrypto $(USB_LIBS)
	cp fake_chair_script.txt $(OUT)/

$(OUT)/%_test: test/%_test.cc $(SRC) $(HDR)
	@mkdir -p $(OUT)
	$(CXX) $(FLAGS) $(SAN) $(USB_FLAGS) $< $(SRC) -o $@ -lcrypto $(USB_LIBS)

$(OUT)/record_echo: test/record_echo.cc contract/gen/chair_link.cc contract/gen/chair_link.hh contract/pb.hh
	@mkdir -p $(OUT)
	$(CXX) $(FLAGS) $(SAN) test/record_echo.cc contract/gen/chair_link.cc -o $@

check: $(TESTS)
	python3 -I contract/gen.py --check
	$(OUT)/link_test
	$(OUT)/chair_test
	$(OUT)/facts_test
	$(OUT)/service_test

check-go: $(OUT)/record_echo
	cd contract/gen/go && ECHO=$(abspath $(OUT)/record_echo) $(GO) test -count=1 -v ./...

fuzz: $(OUT)/link_test
	$(OUT)/link_test fuzz 30

gen:
	python3 -I contract/gen.py

.PHONY: all check check-go fuzz gen
