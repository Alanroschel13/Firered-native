import java.awt.image.BufferedImage;
import java.io.*;
import java.util.*;
import java.util.zip.*;
import javax.imageio.ImageIO;

/** Confere a arte do pacote e, quando a ROM está nele, se todo mapa tem atlas. */
public class CheckHD {
  static BufferedImage load(ZipFile apk, String name) throws IOException {
    ZipEntry entry = apk.getEntry("assets/hd/" + name);
    if (entry == null) throw new AssertionError("Missing " + name);
    try (InputStream in = apk.getInputStream(entry)) {
      return ImageIO.read(in);
    }
  }
  static void size(BufferedImage b, int w, int h, String name) {
    if (b.getWidth() != w || b.getHeight() != h) throw new AssertionError("Size " + name);
  }
  public static void main(String[] args) throws Exception {
    try (ZipFile apk = new ZipFile(args[0])) {
      size(load(apk, "materials.png"), 512, 768, "materials");
      size(load(apk, "pallet.jpg"), 1536, 1280, "pallet");
      int people = 0;
      for (String line : java.nio.file.Files.readAllLines(java.nio.file.Paths.get("native/people.h"))) {
        String[] part = line.split("\"");
        if (part.length < 3 || part[1].isEmpty()) continue;
        BufferedImage sheet = load(apk, "people/" + part[1] + ".png");
        if (sheet.getWidth() < 64 || !sheet.getColorModel().hasAlpha()) throw new AssertionError(part[1]);
        people++;
      }
      System.out.println("Characters " + people);
      Set<String> sets = new TreeSet<>();
      for (Enumeration<? extends ZipEntry> all = apk.entries(); all.hasMoreElements();) {
        String name = all.nextElement().getName();
        if (!name.matches("assets/hd/08.*[.]jpg")) continue;
        String key = name.substring(10, 18);
        BufferedImage color = load(apk, key + ".jpg");
        if (color.getWidth() != 1024 || color.getHeight() % 64 != 0 || color.getHeight() > 2560)
          throw new AssertionError("Atlas " + key);
        size(load(apk, key + ".png"), 1024, color.getHeight(), key);
        sets.add(key);
      }
      System.out.println("HD sets " + sets.size());
      // Every square that a painting covers must be in the package.
      int squares = 0;
      for (File f : new File("hd/maps").listFiles()) {
        if (!f.getName().endsWith(".png")) continue;
        int id = Integer.parseInt(f.getName().substring(0, 3));
        java.awt.image.BufferedImage kinds = javax.imageio.ImageIO.read(f);
        for (int y = 0; y < kinds.getHeight(); y += 1024) for (int x = 0; x < kinds.getWidth(); x += 1024) {
          boolean covered = false;
          int h = Math.min(1024, kinds.getHeight() - y), w = Math.min(1024, kinds.getWidth() - x);
          for (int v = 0; v < h; v += 64) for (int u = 0; u < w; u += 64)
            covered |= kinds.getRaster().getSample(x + u, y + v, 0) != 255;
          if (!covered) continue;
          String key = String.format("%08x", id << 16 | y / 1024 << 8 | x / 1024);
          size(load(apk, key + ".jpg"), 1024, h, key);
          size(load(apk, key + ".png"), 1024, h, key);
          squares++;
        }
      }
      System.out.println("Painting squares " + squares);
      ZipEntry game = apk.getEntry("assets/game.gba");
      if (game == null) return;
      java.nio.ByteBuffer rom = java.nio.ByteBuffer.allocate(1 << 24).order(java.nio.ByteOrder.LITTLE_ENDIAN);
      try (DataInputStream in = new DataInputStream(apk.getInputStream(game))) {
        in.readFully(rom.array());
      }
      int maps = 0;
      for (int i = 0; i < 383; i++) {
        int layout = rom.getInt(0x360cb4 + 4 * i);
        if (layout == 0 || rom.getInt((layout & 0xffffff) + 16) == 0) continue;
        maps++;
        for (int k = 16; k <= 20; k += 4) {
          String key = String.format("%08x", rom.getInt((layout & 0xffffff) + k) - 0x120b8);
          if (!sets.contains(key)) throw new AssertionError("Map " + i + " without " + key);
        }
      }
      if (maps != 364) throw new AssertionError("Layout table " + maps);
      System.out.println("Maps covered " + maps);
    }
  }
}
