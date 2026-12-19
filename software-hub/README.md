# RBI OS Software Hub

The Software Hub is a Rose-themed Java 21 desktop app bundled into the CachyOS live profile and copied into the installed system by Calamares. It uses the package manager for each source rather than a separate package database.

## Sources and catalog

- **System repositories**: Arch, CachyOS, and RBI repositories, searched with `pacman`.
- **AUR**: searched and installed with CachyOS Shelly. Builds open in a terminal so package build prompts remain reviewable.
- **Flatpak**: searches configured remotes and installs for the current user from Flathub.
- **Snap**: snapd is only in the AUR, so RBI OS doesn't install it. Choosing Snap shows **Install snapd**, which builds it with Shelly in a terminal, and then **Enable Snap Service**, which starts `snapd.socket` with PolicyKit. Both ask first.

Featured sections cover **RBIndustries Suite**, **Gaming & VR**, and **Creation & Media**. Catalog suggestions depend on enabled repositories and package availability. Search results show repository badges and version. Package size is shown when the source provides it; otherwise the Hub labels it “Not reported”. Every package operation shows a confirmation with the selected package, source, and command.

## Build and test

```sh
bash build.sh /tmp/rbi-software-hub.jar
mvn test
```

JUnit 5 tests exercise badge parsing, package-manager argument generation, and Snap service state using an injected command runner. They do not require root, a package manager, or live repository calls.
