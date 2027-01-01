package br.firered;
import java.awt.*;
import java.awt.image.*;
import java.io.*;
import java.nio.file.*;
import java.util.Arrays;
import javax.imageio.ImageIO;
public class Campaign {
  static {
    System.loadLibrary("mgba_libretro");
  }
  static native boolean boot(byte[] rom, short[] art, byte[] save);
  static native int step(int key, short[] vision, short[] audio, boolean fancy);
  static native void backup(byte[] save);
  static short[] readArt() throws Exception {
    short[] images = new short[39 * 38400];
    String[] names = {
        "scenes.png", "places.png", "gyms.png", "league.png", "journey.png", "routes.png"};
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
    byte[] rom = Files.readAllBytes(Paths.get(args[0])), save = new byte[131072];
    Arrays.fill(save, (byte) 255);
    short[] art = readArt();
    if (rom.length != 16777216 || !boot(rom, art, save))
      throw new IOException();
    String seq = new String(Files.readAllBytes(Paths.get("replay.c")), "UTF-8")
                     .split("seq=\"")[1]
                     .split("\"")[0];
    BufferedImage dst = new BufferedImage(240, 160, BufferedImage.TYPE_USHORT_565_RGB);
    short[] frame = ((DataBufferUShort) dst.getRaster().getDataBuffer()).getData(),
            audio = new short[8192];
    int frames = 0;
    long samples = 0;
    for (String s : seq.split(" ")) {
      int n = Integer.parseInt(s.substring(1));
      char key = s.charAt(0);
      int pad = key == 'd' ? 32
          : key == 'u'     ? 16
          : key == 'r'     ? 128
          : key == 'l'     ? 64
          : key == 'b'     ? 1
                           : 0;
      for (int i = 0; i < n; i++) {
        int len = step(key == 'a' && i % 12 < 5 ? 256 : pad, frame, audio, true);
        if (len < 0 || len > 8192 || (len & 1) != 0)
          throw new AssertionError();
        frames++;
        samples += len;
      }
    }
    backup(save);
    ImageIO.write(dst, "png", new File(args[1]));
    int match = 0;
    for (int i = 0; i < 240 * 112; i++)
      if (frame[i] == art[14 * 38400 + i])
        match++;
    System.out.println("Frames " + frames + " audio " + samples + " laboratory pixels " + match);
    if (match < 6000 || samples < frames * 800L)
      throw new AssertionError();
    for (int i = 0; i < 12; i++) step(0, frame, audio, false);
    int old = 0;
    for (int i = 0; i < 26880; i++)
      if (frame[i] == art[14 * 38400 + i])
        old++;
    if (old > 1000)
      throw new AssertionError("Background stayed active");
    for (int i = 0; i < 12; i++) step(0, frame, audio, true);
    int back = 0;
    for (int i = 0; i < 26880; i++)
      if (frame[i] == art[14 * 38400 + i])
        back++;
    if (back < 6000)
      throw new AssertionError("Background did not return");
    System.out.println("Switch pixels " + old + " -> " + back);
    for (int i = 0; i < 7100; i++) step(i % 12 < 5 ? 256 : 0, frame, audio, true);
    ImageIO.write(dst, "png", new File(args[1] + ".end.png"));
    String walk="d90 w100 l10 w15 d40 w120 l80 w20 u110 w25 u170 w22 r16 w24 u170 w75 d12 w18 r29 w24 u165 w84 a520 w100 b10 w30 b10 w30 u210 w155 r92 w60 u70 w320 a42 w250";
    for(String s:walk.split(" ")){
      int n=Integer.parseInt(s.substring(1));
      char key=s.charAt(0);
      int pad=key=='d'?32:key=='u'?16:key=='r'?128:key=='l'?64:key=='b'?1:0;
      for(int i=0;i<n;i++)step(key=='a'&&i%12<5?256:pad,frame,audio,true);
    }
    ImageIO.write(dst,"png",new File(args[1]+".route.png"));
    short[] still=frame.clone();
    for(int i=0;i<20;i++)step(0,frame,audio,true);
    int ground=0,wind=0;
    for(int i=0;i<240*112;i++){
      if(frame[i]==art[31*38400+i])ground++;
      if(i/240>55&&i%240<36&&frame[i]!=still[i])wind++;
    }
    System.out.println("Route pixels "+ground+" moving pixels at left edge "+wind);
    if(ground<5000||wind==0)throw new AssertionError("Route scene or grass missing");
  }
}
