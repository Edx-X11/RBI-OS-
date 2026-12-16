# Secure Boot

PCs with Secure Boot on only start programs signed with a key in their firmware. `rbis build --sign` builds the RBI
Kernel image so the whole chain can be trusted:

1. The kernel is pinned by its BLAKE2b hash in `limine.conf`. Limine refuses a kernel that doesn't match.
2. The config's own hash is enrolled into Limine's EFI loader, so the config can't be edited.
3. That loader is signed with your key, on the disc and in the EFI boot image.

## Make a signed image

```sh
openssl req -newkey rsa:4096 -nodes -keyout db.key -new -x509 -sha256 -days 3650 -subj "/CN=RBI Kernel/" -out db.crt
sh build.sh --sign db.key db.crt
```

This needs `sbsigntool` and `mtools` as well as the usual tools.

## Trust your key

The PC's firmware has to trust `db.crt`. Either:

- enrol it in the firmware's `db`, with `sbctl` (from a Linux system on that PC), KeyTool, or the firmware's setup
  screen if it offers that; or
- boot through shim and enrol it as a Machine Owner Key: `mokutil --import db.crt`, then confirm on the next boot.

Keep `db.key` private and offline: anything signed with it will start on that PC.

## What's tested

RBIScript's CI makes a signed image with a throwaway key and checks that the loader's signature is valid
(`sbverify`). It boots the image under UEFI firmware, then changes a few bytes of the kernel inside it and checks
that Limine refuses to start it. The firmware in that test doesn't enforce Secure Boot itself, so the firmware's
part is still to be tried on a real PC.
