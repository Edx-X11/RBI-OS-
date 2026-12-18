# RBI OS Software Hub

The first Software Hub implementation is a small Java desktop app styled with the E_DX Rose palette. It is bundled
into the CachyOS live image, copied into the installed system by Calamares, and runs on the OpenJDK runtime. The build needs a Java 21+ JDK (`javac` and `jar`) on the Arch/CachyOS machine that builds the ISO.

## Sources

- System repositories: Arch or CachyOS sync databases and the RBI `[rbi]` repository, searched with `pacman -Ss`.
- AUR: searched and installed with CachyOS Shelly CLI. AUR builds open in a terminal so the user can review the build prompts.
- Flatpak: searches configured remotes and installs into the current user from Flathub.
- Snap: uses the installed `snap` client. Snap support must be set up on the system first.

Every install, removal and update action shows the selected package, source and command for confirmation. Pacman and
Snap uses PolicyKit (`pkexec`); AUR actions run through Shelly in a reviewable terminal; Flatpak actions are per-user.

## Build

```sh
bash software-hub/build.sh /tmp/rbi-software-hub.jar
```

The CachyOS ISO builder compiles the app and installs its launcher and desktop entry into the live system. Calamares copies the Hub into the installed system. The Hub
uses each source's own package manager and never keeps a separate package database.
