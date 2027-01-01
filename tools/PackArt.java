package br.firered;
import java.awt.*;
import java.awt.image.*;
import java.io.*;
import javax.imageio.ImageIO;
public class PackArt {
  static short[] readArt() throws Exception {
    short[] images = new short[63 * 38400];
    String[] names = {"scenes.png", "places.png", "gyms.png", "league.png", "journey.png",
        "routes.png", "islands.png", "summits.png", "harbors.png"};
    for (int j = 0; j < names.length; j++) {
      BufferedImage src = ImageIO.read(new File(names[j]));
      int cols = j == 0 ? 3 : j == 1 ? 1 : 2, rows = j < 2 ? 2 : 4;
      int w = src.getWidth() / cols, h = j == 0 ? 352 : src.getHeight() / rows;
      for (int i = 0; i < rows * cols; i++) {
        int idx = j == 0 ? i : j == 1 ? (i == 0 ? 6 : 0) : 7 + (j - 2) * 8 + i;
        BufferedImage dst = new BufferedImage(240, 160, BufferedImage.TYPE_USHORT_565_RGB);
        Graphics2D g = dst.createGraphics();
        int left = w * (i % cols), top = src.getHeight() * (i / cols) / rows,
            cut = top + h * 47 / 100;
        g.setRenderingHint(
            RenderingHints.KEY_INTERPOLATION, RenderingHints.VALUE_INTERPOLATION_BILINEAR);
        g.drawImage(src, 0, 0, 240, 48, left + 3, top + 3, left + w - 3, cut, null);
        g.drawImage(src, 0, 48, 240, 125, left + 3, cut, left + w - 3, top + h - 3, null);
        g.drawImage(src, 0, 125, 240, 160, left + 3, top + h - 28, left + w - 3, top + h - 3, null);
        g.dispose();
        System.arraycopy(((DataBufferUShort) dst.getRaster().getDataBuffer()).getData(), 0, images,
            idx * 38400, 38400);
      }
    }
    return images;
  }
  public static void main(String[] args) throws Exception {
    try(OutputStream out=new BufferedOutputStream(new FileOutputStream(args[0]))){
      for(short color:readArt()){out.write(color);out.write(color>>>8);}
    }
  }
}
