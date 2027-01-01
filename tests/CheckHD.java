import java.awt.image.BufferedImage;
import java.io.*;
import java.util.*;
import java.util.zip.*;
import javax.imageio.ImageIO;

public class CheckHD {
  public static void main(String[] args) throws Exception {
    try (ZipFile apk = new ZipFile(args[0])) {
      Set<Integer> frames = new HashSet<>();
      for (int i = -1; i < 9; i++) {
        String name = i < 0 ? "pallet" : "walk" + i;
        ZipEntry entry = apk.getEntry("assets/hd/" + name + ".png");
        try (InputStream in = apk.getInputStream(entry)) {
          BufferedImage img = ImageIO.read(in);
          if (img.getWidth() != (i < 0 ? 1920 : 192) || img.getHeight() != (i < 0 ? 1600 : 192))
            throw new AssertionError(name);
          if (i < 0) continue;
          if ((img.getRGB(0, 0) >>> 24) != 0 || (img.getRGB(96, 96) >>> 24) < 240)
            throw new AssertionError("Transparency " + name);
          if (!frames.add(Arrays.hashCode(img.getRGB(0,0,192,192,null,0,192))))
            throw new AssertionError("Duplicate " + name);
        }
      }
      System.out.println("HD map and 9 unique transparent poses OK");
    }
  }
}
