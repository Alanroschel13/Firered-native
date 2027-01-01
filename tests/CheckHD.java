import java.awt.image.BufferedImage;
import java.io.*;
import java.util.zip.*;
import javax.imageio.ImageIO;

public class CheckHD {
  static BufferedImage load(ZipFile apk, String name) throws IOException {
    try (InputStream in = apk.getInputStream(apk.getEntry("assets/hd/" + name + ".png"))) {
      return ImageIO.read(in);
    }
  }
  public static void main(String[] args) throws Exception {
    try (ZipFile apk = new ZipFile(args[0])) {
      java.nio.ByteBuffer rom = java.nio.ByteBuffer.allocate(1<<24)
          .order(java.nio.ByteOrder.LITTLE_ENDIAN);
      try (DataInputStream in = new DataInputStream(apk.getInputStream(apk.getEntry("assets/game.gba")))) {
        in.readFully(rom.array());
      }
      int general=0, building=0;
      for (int i=0; i<383; i++) {
        int layout = rom.getInt(0x360cb4 + 4*i);
        if (layout == 0 || layout == 0x82e8d5c) continue; // empty entries and Unused1
        if (layout < 0x82e0000 || layout >= 0x8370000) throw new AssertionError("Map " + i);
        int set = rom.getInt((layout & 0xffffff)+16);
        if (set==0x82e6bbc) general++;
        else if (set==0x82e6cdc) building++;
        else throw new AssertionError("Tileset " + i);
      }
      if (general!=181 || building!=183) throw new AssertionError("Layout table");
      System.out.println("ROM table: " + general + " general / " + building + " building layouts");
      BufferedImage materials = load(apk,"materials");
      if (materials.getWidth()!=1254 || materials.getHeight()!=1254) throw new AssertionError("Materials");
      BufferedImage map = load(apk, "pallet"), sheet = load(apk, "trainer");
      if (map.getWidth()!=1374 || map.getHeight()!=1145 ||
          sheet.getWidth()!=1254 || sheet.getHeight()!=1254) throw new AssertionError("Size");
      for (int i=0; i<9; i++) {
        int x=i%3*418, y=i/3*418;
        if ((sheet.getRGB(x,y)>>>24)>10 || (sheet.getRGB(x+209,y+209)>>>24)<220)
          throw new AssertionError("Pose " + i);
      }
      System.out.println("HD map and 9 sprite cells OK");
    }
  }
}
