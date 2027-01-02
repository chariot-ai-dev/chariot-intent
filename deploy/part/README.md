# The phone link as a part

The node ChairLink as a program of its own, laid under `/usr/lib/chariot/link/<version>/` with the tree file
`/var/lib/theia/tree.d/link.json`, so that an update restarts it alone.

## Build the part

1. `bazel build //deploy/part:link` for ai64, with `-O2` (chariot_contracts, chariot_spatial and pero_theia at the
   chair's release). The cable needs `--define chairlink_usb=1`, libusb 1.0 (LGPL-2.1) for arm64 and libcrypto; linked
   statically, the board needs neither. A header of your own: `--//service/link:libusb_headers=//some:libusb`. Whoever passes such a program on owes what the LGPL asks: the means to link it
   anew with another libusb.
2. Lay out a folder as `files.txt` says. The program 0755, the rest 0644, no links.
3. Hand it to the part tool: `part link VERSION --from FOLDER` (theia-runtime 0.3.12). The tool fills `@VERSION@`;
   the board fills `@DIR@`.

## What the chair's whole package must bring, once

The part cannot do these itself: it runs as the user `link`.

| what | where | why |
|---|---|---|
| the user `link` and the group `chariot-view` with `link` in it | `chariot-view.sysusers`, which the picture service's part brings (chariot-hmi) | its user; the socket of the pictures |
| `/run/chair` | `chariot-view.tmpfiles`, the same | the picture service's socket |
| `chariot-link.tmpfiles` | `/usr/lib/tmpfiles.d/chariot-link.conf` | `/var/lib/chair/link`, mode 0700, `link`'s |
| `60-chariot-link.rules` | `/usr/lib/udev/rules.d/` | `link` may open the phone, before and after it switches |

They act at the next start of the board (by hand: `systemd-sysusers`, `systemd-tmpfiles --create`,
`udevadm control --reload`, then plug the phone in again). No `ChairLink` in the base tree: its name and address
`0xD07D2C01` are the part's.

## Settings

`link.json`, beside the program: the cable, a real chair. A file at `/etc/chariot/link.json` is read in its place. On a
simulated board, and only there:

    sudo install -D -m 644 /usr/lib/chariot/link/VERSION/link-simulated.json /etc/chariot/link.json

It makes the link say "simulation" to the phone and take a spoken go. Remove it and restart the part to undo.

## The hub

Some phones (seen: a Pixel 7) take the accessory request at high speed, come back at SuperSpeed and cannot be
enumerated there. `usb_hub` names the USB 3 half of the board's hub (`0451:8140`; default: none): the link keeps every
port of it in SS.Disabled, power on, so that any device there runs at high speed, and says so once in its log; a phone
already stuck has to be plugged in again.

## Pairing

At the chair, with the phone plugged in: `sudo -u link touch /var/lib/chair/link/pair`. The file lets one new phone in
within 2 minutes and is removed when used. `sudo rm /var/lib/chair/link/paired` takes the pairing away at once. The
chair's public key, for its label: `/var/lib/chair/link/chair.pub`.

## It hears the chair without being in the base tree

Pose, stick, permission, tracks, way and the connector's state come by Theia's process groups, which do not look at the
supervision tree; its wishes go the same way to whoever joined (the rules, the ground mapper). Read from the source, as
for the picture service; not yet seen on a board.
