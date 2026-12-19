import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.function.Function;

/** Pure package/source logic shared by the Hub and its offline tests. */
public final class HubCore {
    public enum Source { SYSTEM, AUR, FLATPAK, SNAP }
    private HubCore() {}

    public static String repositoryBadge(Source source, String repository) {
        if (source == Source.AUR) return "[AUR / Shelly]";
        if (source == Source.FLATPAK) return "[Flatpak]";
        if (source == Source.SNAP) return "[Snap]";
        String r = repository == null ? "" : repository.toLowerCase(Locale.ROOT);
        if (r.equals("rbi")) return "[RBI]";
        if (r.startsWith("cachyos")) return "[CachyOS]";
        return "[Arch]";
    }

    public static List<String> installCommand(Source source, String id) {
        if (id == null || !id.matches("[A-Za-z0-9@._+:/-]{1,200}")) throw new IllegalArgumentException("Invalid package identifier");
        return switch (source) {
            case SYSTEM -> List.of("pkexec", "pacman", "-S", "--needed", id);
            case AUR -> List.of("konsole", "--separate", "--hold", "-e", "shelly", "install", "aur", id);
            case FLATPAK -> List.of("flatpak", "install", "--user", "--noninteractive", "flathub", id);
            case SNAP -> List.of("pkexec", "snap", "install", id);
        };
    }

    public static List<String> packageCommand(Source source, String id, boolean remove) {
        installCommand(source, id); // validate before constructing either operation
        if (!remove) return installCommand(source, id);
        return switch (source) {
            case SYSTEM -> List.of("pkexec", "pacman", "-Rns", id);
            case AUR -> List.of("konsole", "--separate", "--hold", "-e", "shelly", "remove", "aur", id);
            case FLATPAK -> List.of("flatpak", "uninstall", "--user", "--noninteractive", id);
            case SNAP -> List.of("pkexec", "snap", "remove", id);
        };
    }

    public static List<String> snapEnableCommand() {
        return List.of("pkexec", "systemctl", "enable", "--now", "snapd.socket");
    }

    /** snapd isn't in the Arch or CachyOS repositories, only the AUR: Shelly builds it, in a terminal you can read. */
    public static List<String> snapInstallCommand() {
        return List.of("konsole", "--separate", "--hold", "-e", "shelly", "install", "aur", "snapd");
    }

    /** Whether snapd is installed: systemd knows its socket unit (the runner answers list-unit-files). */
    public static boolean snapInstalled(Function<List<String>, String> runner) {
        try { return runner.apply(List.of("systemctl", "list-unit-files", "snapd.socket", "--no-legend")).contains("snapd.socket"); }
        catch (RuntimeException ex) { return false; }
    }

    /** Runs the supplied command and interprets only systemctl's exact active state. */
    public static boolean snapServiceActive(Function<List<String>, String> runner) {
        try { return "active".equals(runner.apply(List.of("systemctl", "is-active", "snapd.socket")).trim()); }
        catch (RuntimeException ex) { return false; }
    }

    public record FeaturedApp(String name, String packageId, Source source) {}
    public record FeaturedCategory(String name, List<FeaturedApp> apps) {}
    public static final List<FeaturedCategory> FEATURED = List.of(
        new FeaturedCategory("RBIndustries Suite", List.of(
            new FeaturedApp("EDX Quill", "edx-quill-bin", Source.SYSTEM), new FeaturedApp("EDX Live Weather", "edx-live-weather", Source.SYSTEM),
            new FeaturedApp("RBIScript", "rbiscript-bin", Source.SYSTEM), new FeaturedApp("RB-Term", "rb-term", Source.SYSTEM),
            new FeaturedApp("RB-Files", "rb-files", Source.SYSTEM), new FeaturedApp("RBiPlaneDE", "rbiplanede", Source.SYSTEM))),
        new FeaturedCategory("Gaming & VR", List.of(
            new FeaturedApp("Steam", "steam", Source.SYSTEM), new FeaturedApp("Proton-GE", "proton-ge-custom-bin", Source.AUR),
            new FeaturedApp("Gamescope", "gamescope", Source.SYSTEM), new FeaturedApp("MangoHud", "mangohud", Source.SYSTEM),
            new FeaturedApp("VRChat / SteamVR", "steam", Source.SYSTEM), new FeaturedApp("Prism Launcher", "prismlauncher", Source.SYSTEM))),
        new FeaturedCategory("Creation & Media", List.of(
            new FeaturedApp("Blender", "blender", Source.SYSTEM), new FeaturedApp("Blockbench", "blockbench-bin", Source.AUR),
            new FeaturedApp("Krita", "krita", Source.SYSTEM), new FeaturedApp("OBS Studio", "obs-studio", Source.SYSTEM)))
    );
}
