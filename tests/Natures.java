package br.firered;
import java.nio.*;
import java.nio.file.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;

// PT-BR v1.1. Input: ROM and Campaign snapshot in Oak's lab after the rival battle.
public class Natures {
  static final short[] pixels = new short[38400], audio = new short[8192];
  static void advance(int key) {
    for (int i=0; i<95; i++) Campaign.step(i<5 ? key : 0,pixels,audio,true);
  }
  public static void main(String[] args) throws Exception {
    if (!Campaign.boot(Files.readAllBytes(Paths.get(args[0])),new short[63*38400],new byte[131072])
        || !Campaign.restore(Files.readAllBytes(Paths.get(args[1])))) throw new AssertionError();
    for (int key : new int[]{8,256,256,256,128}) advance(key);
    byte[] state = Campaign.capture();
    ByteBuffer buf = ByteBuffer.wrap(state).order(ByteOrder.LITTLE_ENDIAN);
    int summary = 0x21000 + buf.getInt(0x21000+0x3b15c) - 0x02000000;
    // Expected rows in screen order, indexed by Gen III Nature ID. '-' is neutral.
    String up   = "-00001-11144-44222-23333-";
    String down = "-14230-42301-23014-30142-";
    short[] base = null;
    for (int n=0;n<25;n++) {
      // Change only the cached summary copy inside a disposable snapshot.
      buf.putInt(summary+0x32ac, n);
      if (!Campaign.restore(state)) throw new AssertionError();
      advance(0);
      if (n==0) base=pixels.clone();
      int red=0,blue=0;
      for (int i=0;i<pixels.length;i++) {
        int y=i/240, x=i%240;
        int row=(y-39)/13;
        boolean label=x>=124 && x<=166 && y>=39 && y<=100 && (y-39)%13<10;
        int expected=base[i]&65535;
        if (label && (expected==0xffdf || expected==0x7c12)) {
          boolean text=expected==0xffdf;
          if(row==up.charAt(n)-'0'){expected=text?0xfaaa:0x3002; if(text)red++;}
          if(row==down.charAt(n)-'0'){expected=text?0x657f:0x08e7; if(text)blue++;}
        }
        if ((pixels[i]&65535)!=expected) throw new AssertionError(n+" @ "+x+","+y);
      }
      if(n%6!=0 && (red<50 || blue<50)) throw new AssertionError("Missing labels "+n);
      if(n==1 && args.length>2) {
        BufferedImage b=new BufferedImage(240,160,BufferedImage.TYPE_USHORT_565_RGB);
        b.getRaster().setDataElements(0,0,240,160,pixels);
        ImageIO.write(b,"png",Paths.get(args[2]).toFile());
      }
    }
    System.out.println("25 Natures OK");
  }
}
