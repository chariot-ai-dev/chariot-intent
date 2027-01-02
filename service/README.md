# service

chair intent service: scoped, expiring requests, snapshot and events; no actuator authority.

`link/`: the phone link (CH-IF-002): handshake and sealed records, TCP and USB accessory carriers, the chair's side of the records, and a fake chair for the application's developer. The vocabulary is `link/contract/chair_link.contract`, from which `gen.py` makes the C++ and the plugin's Go. `bazel test //service/link/...`, or `make -C service/link check check-go`.
