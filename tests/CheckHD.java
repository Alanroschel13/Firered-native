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
