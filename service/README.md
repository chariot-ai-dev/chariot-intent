# service

chair intent service: scoped, expiring requests, snapshot and events; no actuator authority.

`link/`: the phone link (CH-IF-002). On the chair it is the node `ChairLink` (system/link, src/link) over `link_service`: `chair_facts` turns the chair's messages into records and requests into a person's wishes, its one message out. A person lets a phone pair by making the file `pair` in the link's folder (valid 2 minutes, used once) and takes it away by removing `paired`. Parts: handshake that proves both keys, then plain records (nothing on the stream is encrypted or checked), TCP and USB accessory carriers, the chair's side of the records, and a fake chair for the application's developer. The vocabulary is `link/contract/chair_link.contract`, from which `gen.py` makes the C++ and the plugin's Go. `bazel test //service/link/...`, or `make -C service/link check check-go`.
