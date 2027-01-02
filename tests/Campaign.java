package br.firered;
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
  static native int fieldFrame(java.nio.ByteBuffer buffer);
  static native void fieldArt(int[] data);
  static native int fieldWants();
  static native int fieldNeeds();
  static native String fieldCast();
  static native boolean fieldSheet(String name, int[] pixels, int width);
  static native boolean fieldPrepare(int[] data, java.nio.ByteBuffer buffer);
  static native boolean fieldInstall(int address, java.nio.ByteBuffer buffer);
  static boolean fieldTiles(int address, int[] data) {
    java.nio.ByteBuffer buffer = java.nio.ByteBuffer.allocateDirect(data.length * 4);
    return fieldPrepare(data, buffer) && fieldInstall(address, buffer);
  }
  static native void setCheats(int mask);
  static native int tradeNotice();
  static native boolean replaceSave(byte[] save);
  static native byte[] capture();
  static native boolean restore(byte[] data);
  static native void advance(int keys, int extra, boolean fancy);
  public static void main(String[] args) throws Exception {
    byte[] rom = Files.readAllBytes(Paths.get(args[0])), save = new byte[131072];
    Arrays.fill(save, (byte) 255);
    short[] art = new short[63 * 38400];
    java.nio.ByteBuffer.wrap(Files.readAllBytes(Paths.get(args[1] + ".rgb565")))
        .order(java.nio.ByteOrder.LITTLE_ENDIAN)
        .asShortBuffer()
        .get(art);
    if (rom.length != 16777216 || !boot(rom, art, save))
      throw new IOException();
    String seq = new String(Files.readAllBytes(Paths.get("replay.c")), "UTF-8")
                     .split("seq=\"")[1]
                     .split("\"")[0];
    BufferedImage dst = new BufferedImage(240, 160, BufferedImage.TYPE_USHORT_565_RGB);
    short[] frame = ((DataBufferUShort) dst.getRaster().getDataBuffer()).getData(),
            audio = new short[8192];
    int frames = 0;
    if (args.length == 3) {
      step(0, frame, audio, false);
      if (!restore(Files.readAllBytes(Paths.get(args[1] + ".state"))))
        throw new AssertionError("Cold load");
      for (int n = 0; n < 240; n++) step(n < 12 ? 256 : 0, frame, audio, false);
      ImageIO.write(dst, "png", new File(args[1] + ".cold.png"));
      if (!Arrays.equals(Files.readAllBytes(Paths.get(args[1] + ".cold.png")),
              Files.readAllBytes(Paths.get(args[1] + ".reference.png"))))
        throw new AssertionError("Cold load mismatch");
      System.out.println("State restored across processes");
      return;
    }
    java.nio.ByteBuffer field = Maps.field;
    Maps.folder = System.getProperty("hd", "build/hd");
    fieldArt(Maps.art("materials", false));
    int houses=0, town=0, lab=0, hero=0;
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
        if (frames % 20 == 0) {
          int code = Maps.compose();
          if (code >= 0) {
            int map = java.nio.ByteBuffer.wrap(capture()).order(java.nio.ByteOrder.LITTLE_ENDIAN)
                .getInt(0x21000 + 0x36e18);
            if (map == 0x82e7328 || map == 0x82e7424) houses++;
            if (map == 0x82ef5e8 && (code & 256) != 0) town++;
            if (map == 0x82e7790) lab++;
            if ((code & 255) != 0) hero++;
          }
        }
        frames++;
        samples += len;
      }
    }
    System.out.println("HD houses / Pallet / lab / Red " + houses+" "+town+" "+lab+" "+hero);
    if (houses==0 || town==0 || lab==0 || hero==0 || Maps.compose()!=-1)
      throw new AssertionError("Field coverage or lab battle");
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
    if (System.getProperty("natureState") != null) {
      Files.write(Paths.get(System.getProperty("natureState")), capture());
      return;
    }
    ImageIO.write(dst, "png", new File(args[1] + ".end.png"));
    String walk =
        "d90 w100 l10 w15 d40 w120 l80 w20 u110 w25 u170 w22 r16 w24 u170 w75 d12 w18 r29 w24 u165 "
        + "w84 a520 w100 b10 w30 b10 w30 u210 w155 r92 w60 u70 w320 a42 w250";
    byte[] beforeWalk = capture();
    for (int trial = 0; trial < 2; trial++) {
      if (!restore(beforeWalk))
        throw new AssertionError("Field restore");
      setCheats(trial == 0 ? 1 : 0);
      for (String s : walk.split(" ")) {
        int n = Integer.parseInt(s.substring(1));
        char key = s.charAt(0);
        int pad = key == 'd' ? 32
            : key == 'u'     ? 16
            : key == 'r'     ? 128
            : key == 'l'     ? 64
            : key == 'b'     ? 1
                             : 0;
        for (int i = 0; i < n; i++) step(key == 'a' && i % 12 < 5 ? 256 : pad, frame, audio, true);
      }
      if (trial == 0) {
        int code = Maps.compose();
        if (code < 0 || (code & 15)==0) throw new AssertionError("Route field or Red");
        // JPEG atlases no longer contain the old procedural highlight colour.
        int grass = Maps.stat(-1);
        if (grass < 16) throw new AssertionError("Missing visible tall grass: " + grass);
        System.out.println("HD grass samples " + grass);
        BufferedImage hd = new BufferedImage(960,640,BufferedImage.TYPE_INT_RGB);
        for (int i=0;i<960*640;i++) hd.setRGB(i%960,i/960,field.getInt(i*4)>>>8);
        ImageIO.write(hd,"png",new File(args[1]+".hd.png"));
        System.out.println("HD Route 1 " + code);
        int same = 0;
        for (int i = 0; i < 26880; i++)
          if (frame[i] == art[31 * 38400 + i])
            same++;
        System.out.println("Quiet grass background match " + same);
        ImageIO.write(dst, "png", new File(args[1] + ".field.png"));
        if (same > 1000)
          throw new AssertionError("Unexpected encounter");
      }
    }
    ImageIO.write(dst, "png", new File(args[1] + ".route.png"));
    if (Maps.compose()!=-1) throw new AssertionError("Field covered wild battle");
    short[] still = frame.clone();
    for (int i = 0; i < 20; i++) step(0, frame, audio, true);
    int ground = 0, wind = 0;
    for (int i = 0; i < 240 * 112; i++) {
      if (frame[i] == art[31 * 38400 + i])
        ground++;
      if (i / 240 > 55 && i % 240 < 36 && frame[i] != still[i])
        wind++;
    }
    System.out.println("Route pixels " + ground + " moving pixels at left edge " + wind);
    if (ground < 5000 || wind == 0)
      throw new AssertionError("Route scene or grass missing");
    byte[] point = capture();
    if (point == null || point.length < 1024)
      throw new AssertionError("Empty state");
    Files.write(Paths.get(args[1] + ".state"), point);
    int[] foeHP = new int[5];
    int nTrial = 0;
    for (int mask : new int[] {0, 4, 128, 2, 0}) {
      if (!restore(point))
        throw new AssertionError("Battle restore");
      setCheats(mask);
      for (int i = 0; i < 240; i++) step(mask == 2 || i % 12 < 5 ? 256 : 0, frame, audio, false);
      byte[] after = capture();
      // mGBA 0.10.5 state, 0x21000 bytes before EWRAM.
      int mon = 0x21000 + 0x23bfc;
      foeHP[nTrial++] = after[mon + 0x58 + 40] & 255;
      if (after[mon + 2] != point[mon + 2] || after[mon + 25] != point[mon + 25])
        throw new AssertionError("Temporary attributes leaked into state");
    }
    if (foeHP[0] != foeHP[4] || foeHP[1] >= foeHP[0] || foeHP[2] != 0 || foeHP[3] >= 17)
      throw new AssertionError("Cheat effect or reset");
    System.out.println("Opponent HP " + Arrays.toString(foeHP));
    // Only the test copy has a duplicate starter in slot two.
    final int ram = 0x21000, party = ram + 0x2429c;
    byte[] pair = point.clone();
    pair[ram + 0x24041] = 2;
    System.arraycopy(pair, party, pair, party + 100, 100);
    for (int mask : new int[]{0, 256, 512, 768}) {
      if (!restore(pair)) throw new AssertionError("Pair restore");
      setCheats(mask | 128);
      for (int i = 0; i < 1550; ++i) {
        step(i % 12 < 5 ? 256 : 0, frame, audio, false);
        if (i == 380 || (mask == 768 && i == 990)) {
          if (capture()[ram + 0x23d68] != ((mask & 512) == 0 ? 31 : 62))
            throw new AssertionError("EXP amount " + mask);
        }
      }
      byte[] result = capture();
      int bench = party + 100;
      boolean unchanged = Arrays.equals(Arrays.copyOfRange(pair, bench, bench + 80),
          Arrays.copyOfRange(result, bench, bench + 80));
      if (unchanged != ((mask & 256) == 0)) throw new AssertionError("EXP share " + mask);
    }
    if (!restore(pair)) throw new AssertionError("Throw restore");
    setCheats(0);
    for (int i = 0; i <= 20; i++) step(i % 12 < 5 ? 256 : 0, frame, audio, false);
    // Dispatch handleballthrow instead of the first attack. Bypasses the bag UI.
    byte[] turn = capture();
    java.nio.ByteBuffer buf = java.nio.ByteBuffer.wrap(turn).order(java.nio.ByteOrder.LITTLE_ENDIAN);
    buf.putInt(ram + 0x23d8c, 0x081deabf);
    buf.putShort(ram + 0x23d80, (short)4);
    int[] scripts = {0x081deb1f, 0x081deace, 0x081deb4d};
    for (int n = 0; n < scripts.length; n++) {
      if (n == 2) turn[ram + 0x22b64] |= 8;
      if (!restore(turn)) throw new AssertionError("Ball restore");
      setCheats(n == 0 ? 0 : 1024);
      step(0, frame, audio, false);
      int script = java.nio.ByteBuffer.wrap(capture()).order(java.nio.ByteOrder.LITTLE_ENDIAN)
          .getInt(ram + 0x23d8c);
      if (script != scripts[n]) throw new AssertionError("Ball outcome " + n);
    }
    setCheats(0);
    System.out.println("EXP, team EXP, wild catch and trainer block OK");
    short[] reference = null;
    for (int speed = 1; speed <= 4; speed++) {
      if (!restore(Files.readAllBytes(Paths.get(args[1] + ".state"))))
        throw new AssertionError("Load");
      for (int n = 0; n < 240; n += speed) {
        int key = n < 12 ? 256 : 0;
        if (speed > 1)
          advance(key, speed - 1, false);
        step(key, frame, audio, false);
      }
      if (speed == 1)
        reference = frame.clone();
      else if (!Arrays.equals(frame, reference))
        throw new AssertionError("Mismatch at " + speed);
      System.out.println("State " + point.length + " bytes, speed " + speed + " OK");
      ImageIO.write(dst, "png", new File(args[1] + ".reference.png"));
    }
  }
}
