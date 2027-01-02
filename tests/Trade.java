package br.firered;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;

/** Trade evolutions with L+R. Args: ROM, battery save made outdoors with a team, party address in EWRAM (hex)[, HD folder, PNG folder]. */
public class Trade {
  static final int WORK = 0x21000;
  static final short[] video = new short[38400], sound = new short[8192];
  static int party, shots;
  static boolean draw;
  static String out;
  static void step(int keys) throws IOException {
    Campaign.step(keys, video, sound, true);
    if (draw && shots++ % 40 == 0) {
      String name = out + String.format("/trade%05d.png", shots);
      if (Maps.compose() >= 0) { Maps.save(name); return; }
      java.awt.image.BufferedImage b = new java.awt.image.BufferedImage(240, 160, java.awt.image.BufferedImage.TYPE_USHORT_565_RGB);
      b.getRaster().setDataElements(0, 0, 240, 160, video);
      javax.imageio.ImageIO.write(b, "png", new File(name));
    }
  }
  static ByteBuffer state() { return ByteBuffer.wrap(Campaign.capture()).order(ByteOrder.LITTLE_ENDIAN); }
  /** With personality and trainer 0 the data is in plain form and in the usual order. */
  static void mon(ByteBuffer s, int slot, int species, int item, String name, boolean egg) {
    int p = WORK + party + 100 * slot;
    for (int i = 0; i < 100; i++) s.put(p + i, (byte) 0);
    if (species == 0) return;
    for (int i = 0; i < 10; i++) s.put(p + 8 + i, (byte) (i < name.length() ? 0xbb + name.charAt(i) - 'A' : 255));
    s.put(p + 18, (byte) 2);
    s.put(p + 19, (byte) (egg ? 6 : 2));
    for (int i = 0; i < 7; i++) s.put(p + 20 + i, (byte) (i < 3 ? 0xbb + i : 255));
    s.putShort(p + 32, (short) species);
    s.putShort(p + 34, (short) item);
    s.putInt(p + 36, 30 * 30 * 30);
    s.put(p + 41, (byte) 70);
    s.putShort(p + 44, (short) 33);      // Tackle
    s.put(p + 52, (byte) 35);
    if (egg) s.putInt(p + 72, 1 << 30);
    int sum = 0;
    for (int i = 32; i < 80; i += 2) sum += s.getShort(p + i);
    s.putShort(p + 28, (short) sum);
    s.put(p + 84, (byte) 30);
    for (int i = 86; i < 100; i += 2) s.putShort(p + i, (short) 60);
  }
  static int species(ByteBuffer s, int slot) { return s.getShort(WORK + party + 100 * slot + 32); }
  static int item(ByteBuffer s, int slot) { return s.getShort(WORK + party + 100 * slot + 34); }

  /** Presses L+R and plays on. Returns the notice. */
  static int press(ByteBuffer from, int keys, int after, int frames) throws IOException {
    if (!Campaign.restore(from.array())) throw new AssertionError("restore");
    Campaign.tradeNotice();
    for (int i = 0; i < 10; i++) step(keys);
    int notice = 0;
    for (int i = 0; i < frames; i++) {
      // A can start a new dialogue after evolution. Close it before testing movement.
      if (after == 256 && i >= frames-300) { step(i%30<5 ? 1 : 0); continue; }
      step((after == 256 || after == 1 && i > 1000) && i % 12 >= 5 ? 0 : after);
      int n = Campaign.tradeNotice();
      if (n != 0) notice = n;
    }
    return notice;
  }
  static void check(boolean ok, String what) {
    if (!ok) throw new AssertionError(what);
    System.out.println("ok " + what);
  }
  /** The player can walk again, in the same place. */
  static void walks(String what) throws IOException {
    byte[] point = Campaign.capture();
    int moved = 0;
    for (int key : new int[] {16, 32, 64, 128}) {
      Campaign.restore(point);
      int a = place();
      for (int i = 0; i < 60; i++) step(key);
      if (place() != a) moved++;
    }
    Campaign.restore(point);
    check(moved > 0, what + ": walks");
  }
  /** Position of the player in SaveBlock1, through the object list next to the party. */
  static int place() { ByteBuffer s = state(); return s.getInt(WORK + objects + 16); }
  static int objects;

  public static void main(String[] a) throws Exception {
    byte[] rom = Files.readAllBytes(Paths.get(a[0]));
    party = Integer.parseInt(a[2], 16);
    objects = party == 0x24284 ? 0x36e38 : 0x36e38 + 0x1c;
    if (!Campaign.boot(rom, new short[63 * 38400], Files.readAllBytes(Paths.get(a[1])))) throw new IOException("boot");
    if (a.length > 4) { Maps.folder = a[3]; Campaign.fieldArt(Maps.art("materials", false)); out = a[4]; }
    // Title, continue and the recap of the adventure.
    for (int i = 0; i < 2400; i++) step(i % 40 < 5 && i < 1500 ? 256 : i >= 1500 && i % 40 < 5 ? 1 : 0);
    ByteBuffer base = state();
    walks("loaded");

    ByteBuffer s = ByteBuffer.wrap(base.array().clone()).order(ByteOrder.LITTLE_ENDIAN);
    for (int i = 0; i < 6; i++) mon(s, i, 0, 0, "", false);
    s.put(WORK + party - 0x25b, (byte) 5);
    mon(s, 0, 25, 0, "PIKA", false);
    mon(s, 1, 64, 0, "EGG", true);
    mon(s, 2, 64, EVERSTONE, "STONE", false);
    mon(s, 3, 64, 0, "KADABRA", false);
    mon(s, 4, 67, 0, "MACHOKE", false);
    Campaign.setCheats(0);
    check(press(s, 3072, 0, 300) == 0 && species(state(), 3) == 64, "off: nothing changes");
    Campaign.setCheats(2048);
    check(press(s, 1024, 0, 60) == 0 && press(s, 2048, 0, 60) == 0 && species(state(), 3) == 64, "one button: nothing");
    draw = out != null;
    int n = press(s, 3072, 256, 2400);
    draw = false;
    ByteBuffer r = state();
    check(n == 5 && species(r, 3) == 65, "Kadabra becomes Alakazam");
    check(species(r, 0) == 25 && species(r, 1) == 64 && species(r, 2) == 64 && species(r, 4) == 67, "the others stay");
    check(r.getShort(WORK + party + 300 + 96) != 60, "new attributes");
    walks("after");
    ByteBuffer again = state();
    check(press(again, 3072, 256, 2400) == 5 && species(state(), 4) == 68, "again: Machoke becomes Machamp");
    walks("after two");
    check(press(s, 3072, 1, 1800) == 5 && species(state(), 3) == 64, "B cancels");
    walks("after B");

    for (int i = 0; i < 6; i++) mon(s, i, 0, 0, "", false);
    s.put(WORK + party - 0x25b, (byte) 1);
    mon(s, 0, 25, 0, "PIKA", false);
    check(press(s, 3072, 0, 80) == 1, "nobody");
    mon(s, 0, 95, 0, "ONIX", false);
    check(press(s, 3072, 0, 80) == 2, "item missing");
    mon(s, 0, 95, 199, "ONIX", false);
    check(press(s, 3072, 0, 80) == 3 && species(state(), 0) == 95 && item(state(), 0) == 199, "National Dex missing");
    // National Dex on: the mark in save block 2, the variable and the flag.
    int pointers = 0x19000 + (s.get(0x19000 + 0x500b) == 2 && s.get(0x19000 + 0x500f) == 2 ? 0x5008 : 0x5018);
    int one = WORK + (s.getInt(pointers) & 0x3ffff), two = WORK + (s.getInt(pointers + 4) & 0x3ffff);
    s.put(two + 27, (byte) 0xb9);
    s.putShort(one + 0x1000 + 2 * 0x4e, (short) 0x6258);
    s.put(one + 0xee0 + 0x840 / 8, (byte) (s.get(one + 0xee0 + 0x840 / 8) | 1));
    check(press(s, 3072, 256, 2400) == 5 && species(state(), 0) == 208 && item(state(), 0) == 0, "Onix with Metal Coat becomes Steelix");
    walks("after Steelix");

    // While a menu is open nothing happens.
    mon(s, 0, 64, 0, "KADABRA", false);
    Campaign.restore(s.array());
    for (int i = 0; i < 60; i++) step(i < 5 ? 8 : 0);
    ByteBuffer menu = state();
    check(press(menu, 3072, 0, 200) == 0 && species(state(), 0) == 64, "menu open: nothing");
    Campaign.restore(menu.array());
    for (int i = 0; i < 10; i++) step(3072);
    // The help screen opens as in the original. A passes its greeting, B closes it and the menu.
    for (int i = 0; i < 1400; i++) step(i % 40 < 5 ? i < 300 ? 256 : 1 : 0);
    walks("menu closed");
    check(species(state(), 0) == 64, "no late evolution");
    // In the middle of a step it waits for the end.
    for (int key : new int[] {16, 32, 64, 128}) {
      Campaign.restore(s.array());
      for (int i = 0; i < 7; i++) step(key);
      check(press(state(), 3072 | key, 256, 2000) == 5 && species(state(), 0) == 65, "walking " + key);
      walks("after walking " + key);
    }
    System.out.println("Trade OK");
  }
  static final int EVERSTONE = 195;
}
