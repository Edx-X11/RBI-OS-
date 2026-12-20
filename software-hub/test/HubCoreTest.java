import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class HubCoreTest {
    @Test void parsesRepositoryBadges() {
        assertEquals("[RBI]", HubCore.repositoryBadge(HubCore.Source.SYSTEM, "rbi"));
        assertEquals("[CachyOS]", HubCore.repositoryBadge(HubCore.Source.SYSTEM, "cachyos-v3"));
        assertEquals("[Arch]", HubCore.repositoryBadge(HubCore.Source.SYSTEM, "extra"));
        assertEquals("[AUR / Shelly]", HubCore.repositoryBadge(HubCore.Source.AUR, "AUR"));
        assertEquals("[Flatpak]", HubCore.repositoryBadge(HubCore.Source.FLATPAK, "Flathub"));
        assertEquals("[Snap]", HubCore.repositoryBadge(HubCore.Source.SNAP, "Snap Store"));
    }
    @Test void generatesPackageManagerArgumentsWithoutShell() {
        assertEquals(List.of("pkexec","pacman","-S","--needed","steam"), HubCore.installCommand(HubCore.Source.SYSTEM,"steam"));
        assertEquals(List.of("konsole","--separate","--hold","-e","shelly","install","aur","foo-bin"), HubCore.installCommand(HubCore.Source.AUR,"foo-bin"));
        assertEquals(List.of("flatpak","install","--user","--noninteractive","flathub","org.foo.App"), HubCore.installCommand(HubCore.Source.FLATPAK,"org.foo.App"));
        assertEquals(List.of("pkexec","snap","install","code"), HubCore.installCommand(HubCore.Source.SNAP,"code"));
        assertEquals(List.of("pkexec","pacman","-Rns","steam"), HubCore.packageCommand(HubCore.Source.SYSTEM,"steam",true));
        assertThrows(IllegalArgumentException.class, () -> HubCore.installCommand(HubCore.Source.SYSTEM,"x; rm -rf /"));
    }
    @Test void checksSnapSocketThroughInjectedRunner() {
        assertTrue(HubCore.snapServiceActive(args -> { assertEquals(List.of("systemctl","is-active","snapd.socket"),args); return "active\n"; }));
        assertFalse(HubCore.snapServiceActive(args -> "inactive\n"));
        assertFalse(HubCore.snapServiceActive(args -> { throw new RuntimeException("not installed"); }));
        assertEquals(List.of("pkexec","systemctl","enable","--now","snapd.socket"), HubCore.snapEnableCommand());
    }

    @Test void knowsWhetherSnapdIsInstalled() {
        assertTrue(HubCore.snapInstalled(args -> { assertEquals(List.of("systemctl","list-unit-files","snapd.socket","--no-legend"),args); return "snapd.socket disabled enabled\n"; }));
        assertFalse(HubCore.snapInstalled(args -> "\n"));
        assertFalse(HubCore.snapInstalled(args -> { throw new RuntimeException("no systemctl"); }));
        assertEquals(List.of("konsole","--separate","--hold","-e","shelly","install","aur","snapd"), HubCore.snapInstallCommand());
    }
}
