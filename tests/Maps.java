package br.firered;
import java.awt.image.*;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import javax.imageio.ImageIO;

/** Draws every map of the ROM with the field compositor. Args: ROM, HD folder, output folder. */
public class Maps {
  static native int show(int layout, int cx, int cy, int px, int py, int fade);
  static native int stat(int i);
  static native int person(int frame, int slot, int x, int y, int flip, int priority);
  static native void redraw();
  static native void clock(int frame);
  static final ByteBuffer field = ByteBuffer.allocateDirect(960 * 640 * 4);
  static String folder;
  // Layouts left over from Ruby/Sapphire. They use blocks their tilesets lack and no map reaches them.
  static final java.util.List<Integer> UNUSED = java.util.Arrays.asList(4, 14, 46, 52, 53, 54);

  static int[] art(String name, boolean mask) throws IOException {
    File jpg = new File(folder, name + ".jpg"), png = new File(folder, name + ".png");
    if (!png.exists()) {
      jpg = new File("hd", name + ".jpg");
      png = new File("hd", name + ".png");
    }
    BufferedImage source = ImageIO.read(mask ? jpg : png);
    int w = source.getWidth(), h = source.getHeight();
    int[] colors = source.getRGB(0, 0, w, h, null, 0, w);
    if (mask) {
      Raster k = ImageIO.read(png).getRaster();
      int[] kind = k.getSamples(0, 0, w, h, 0, (int[]) null);
      for (int i = 0; i < colors.length; i++) colors[i] = colors[i] & 0xffffff | (kind[i] >> 5 | kind[i] >> 1 & 8 | (kind[i] & 15) << 4) << 24;
    }
    return colors;
  }
  static int compose() throws IOException {
    for (int need; (need = Campaign.fieldNeeds()) != 0;)
      if (!Campaign.fieldTiles(need, art(String.format("%08x", need), true)))
        throw new AssertionError("Atlas " + Integer.toHexString(need));
    int code = Campaign.fieldFrame(field);
    for (int key; code >= 0 && (key = Campaign.fieldWants()) != 0; code = Campaign.fieldFrame(field))
      // The package leaves out the squares that a painting does not cover. CheckHD verifies which.
      if (!new File(folder, String.format("%08x", key) + ".png").exists()) Campaign.fieldInstall(key, null);
      else if (!Campaign.fieldTiles(key, art(String.format("%08x", key), true)))
        throw new AssertionError("Painting " + Integer.toHexString(key));
    for (String name; code >= 0 && (name = Campaign.fieldCast()) != null;) {
      File f = new File(folder, "people/" + name + ".png");   // at the size of the app, see tools/Stature.java
      BufferedImage b = ImageIO.read(f);
      int w = b.getWidth(), h = b.getHeight();
      if (!Campaign.fieldSheet(name, b.getRGB(0, 0, w, h, null, 0, w), w)) throw new AssertionError(name);
      code = Campaign.fieldFrame(field);
    }
    return code;
  }
  static void save(String name) throws IOException {
    BufferedImage hd = new BufferedImage(960, 640, BufferedImage.TYPE_INT_RGB);
    for (int i = 0; i < 960 * 640; i++) hd.setRGB(i % 960, i / 960, field.getInt(i * 4) >>> 8);
    ImageIO.write(hd, "png", new File(name));
  }
  static int layout(byte[] rom, int i) {
    ByteBuffer data = ByteBuffer.wrap(rom).order(ByteOrder.LITTLE_ENDIAN);
    int first = data.getInt(0x360cb4), table = first >= 0x82d0000 && first < 0x8380000
        && data.getInt(first & 0xffffff) < 200 && data.getInt(first & 0xffffff) > 0 ? 0x360cb4 : 0x34ebfc;
    return data.getInt(table + 4 * i);
  }
  public static void main(String[] args) throws Exception {
    byte[] rom = Files.readAllBytes(Paths.get(args[0]));
    ByteBuffer data = ByteBuffer.wrap(rom).order(ByteOrder.LITTLE_ENDIAN);
    folder = args[1];
    if (!Campaign.boot(rom, new short[63 * 38400], null)) throw new IOException("boot");
    Campaign.fieldArt(art("materials", false));
    short[] video = new short[38400], sound = new short[8192];
    Campaign.step(0, video, sound, false);
    int layouts = 0, screens = 0, unknown = 0, low = 0;
    long time = 0;
    for (int i = 0; i < 383; i++) {
      int layout = layout(rom, i);
      if (layout == 0 || data.getInt((layout & 0xffffff) + 16) == 0) continue;
      int w = data.getInt(layout & 0xffffff), h = data.getInt((layout & 0xffffff) + 4);
      layouts++;
      for (int y = 0; y < h; y += 10) for (int x = 0; x < w; x += 15) {
        show(layout, x, y, 0, 0, 0);
        long t = System.nanoTime();
        int code = compose();
        time += System.nanoTime() - t;
        screens++;
        if (code < 0) throw new AssertionError("Map " + i + " at " + x + "," + y);
        if (UNUSED.contains(i + 1)) continue;
        if (stat(1) > 0) { unknown++; System.out.println("Unknown blocks " + i + " " + x + "," + y + " " + stat(1)); }
        if (stat(0) < 38000) { low++; System.out.println("Partial " + i + " " + x + "," + y + " " + stat(0)); }
        if (args.length > 2 && x == w / 30 * 15 && y == h / 20 * 10)
          save(args[2] + "/" + String.format("%03d", i + 1) + ".png");
      }
    }
    System.out.println("Layouts " + layouts + ", screens " + screens + ", unknown " + unknown + ", partial " + low
        + ", ms per frame " + time / 1000000 / screens);
    if (layouts != 364 || unknown + low > 0) throw new AssertionError("Coverage");
  }
}
