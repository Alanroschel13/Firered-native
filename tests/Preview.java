package br.firered;
import java.awt.*;
import java.awt.geom.*;
import java.awt.image.*;
import java.io.*;
import javax.imageio.ImageIO;
public class Preview implements Deck.Ink {
  Graphics2D g;
  BufferedImage frame;
  public void box(float x, float y, float w, float h, float r, int color) {
    g.setColor(new Color(color, true));
    g.fill(new RoundRectangle2D.Float(x, y, w, h, r * 2, r * 2));
  }
  public void line(float x, float y, float a, float b, float size, int color) {
    g.setColor(new Color(color, true));
    g.setStroke(new BasicStroke(size, 1, 1));
    g.draw(new Line2D.Float(x, y, a, b));
  }
  public void type(String s, float x, float y, float size, int color) {
    g.setColor(new Color(color, true));
    g.setFont(new Font("SansSerif", Font.BOLD, (int) size));
    FontMetrics fm = g.getFontMetrics();
    g.drawString(s, x - fm.stringWidth(s) / 2f, y + (fm.getAscent() - fm.getDescent()) / 2f);
  }
  public void screen(float x, float y, float w, float h) {
    g.drawImage(frame, (int) x, (int) y, Math.round(w), Math.round(h), null);
  }
  public static void main(String[] args) throws Exception {
    Preview preview = new Preview();
    preview.frame = ImageIO.read(new File(args[0]));
    Deck d = new Deck();
    for (int width : new int[] {600, 640, 780, 800, 920, 1080}) {
      for (int i = 0; i < 8; i++) {
        boolean swap = (i & 4) != 0;
        d.layout(width, (i & 1) != 0, (i & 2) != 0, swap);
        float left = swap ? width - d.cx : d.cx, right = width - left;
        assert d.hit(left, d.cy - 45) == 16 && d.hit(left - 45, d.cy) == 64;
        assert d.hit(left, d.cy + 45) == 32 && d.hit(left + 45, d.cy) == 128;
        assert d.hit(right + 35, d.cy - 24) == 256 && d.hit(right - 35, d.cy + 24) == 1;
        assert d.hit(d.cx, 27) == Deck.SPEED && d.hit(width - d.cx, 27) == Deck.MENU;
        assert d.hit(d.cx, 332) == Deck.SAVE && d.hit(width - d.cx, 332) == Deck.LOAD;
        assert d.hit(d.cx, 82) == 1024 && d.hit(width - d.cx, 82) == 2048;
        assert d.hit(right-32,280)==4 && d.hit(right+32,280)==8;
        assert d.hit(left,282)==32;
        assert d.touch(3,left,d.cy,true)==0;
        for(int y=203;y<=350;y++) assert d.touch(3,left,y,false)==32;
        assert d.touch(6,right-35,d.cy+24,true)==1;
        assert d.touch(6,right-32,280,false)==0;
        assert d.touch(3,left,260,false)==32;
        assert d.touch(7,right-32,280,true)==4;
        assert d.touch(7,right+32,280,false)==0;
        d.release();
        assert d.touch(3,left,260,false)==0;
        assert d.hit(width / 2, 180) == 0;
      }
      d.layout(width, width == 640, width == 640, false);
      BufferedImage shot = new BufferedImage(width * 2, 720, BufferedImage.TYPE_INT_RGB);
      preview.g = shot.createGraphics();
      preview.g.scale(2, 2);
      preview.g.setRenderingHint(
          RenderingHints.KEY_ANTIALIASING, RenderingHints.VALUE_ANTIALIAS_ON);
      d.draw(preview, 0, width == 640 ? 3 : 1);
      preview.g.dispose();
      ImageIO.write(shot, "png", new File(args[1] + width + ".png"));
    }
  }
}
