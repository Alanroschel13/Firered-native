package br.firered;
import java.awt.image.*;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import javax.imageio.ImageIO;

/** Every frame of every character on a map. Args: ROM, HD folder, output folder[, part, parts]. */
public class People {
  /** Two people walk. The steps in between must also play after a state is loaded. */
  static void walk(byte[] rom) throws Exception {
    Maps.show(Maps.layout(rom, 8), 0, 0, 0, 0, 0);
    Map<Integer, Integer> index = new HashMap<>();
    for (int i = 0, id; (id = Maps.person(i, 0, 100, 60, 0, 2)) >= 0; i++) index.put(id, i);
    int[] order = {3, 0, 4, 0};
    Maps.clock(5000);
    for (int n = 0; n < 30; n++) {     // fills the list of recent positions
      Maps.clock(5000 + 20 * n);
      for (int slot = 0; slot < 15; slot++) Maps.person(index.get((n % 2 * 15 + slot + 16) << 8), slot, 8 + slot % 5 * 46, 8 + slot / 5 * 48, 0, 2);
      Maps.redraw();
      Maps.compose();
    }
    for (int round = 0; round < 2; round++) {
      Maps.show(Maps.layout(rom, 8), 0, 0, 0, 0, 0);
      Set<Integer> cells = new TreeSet<>(), other = new TreeSet<>();
      for (int t = 0; t < 64; t++) {
        Maps.clock((1 - round) * 6000 + t);   // the second round starts over, as restore() does
        int frame = order[t / 8 % 4];
        Maps.person(index.get(frame), 0, 60, 60, 0, 2);
        Maps.person(index.get(16 << 8 | frame), 1, 150, 60, 0, 2);
        Maps.redraw();
        if (Maps.compose() < 0 || Maps.stat(2) != 2) throw new AssertionError("Walk");
        cells.add(Maps.stat(3));
        other.add(Maps.stat(4));
      }
      System.out.println("Steps " + cells + " " + other);
      if (cells.size() < 12 || other.size() < 7) throw new AssertionError("Steps missing");
    }
  }
  public static void main(String[] args) throws Exception {
    byte[] rom = Files.readAllBytes(Paths.get(args[0]));
    Maps.folder = args[1];
    if (!Campaign.boot(rom, new short[63 * 38400], null)) throw new IOException("boot");
    Campaign.fieldArt(Maps.art("materials", false), false);
    Campaign.fieldArt(Maps.art("pallet", true), true);
    Campaign.step(0, new short[38400], new short[8192], false);
    if (args.length < 4 || args[3].equals("0")) walk(rom);
    Set<Integer> who = new TreeSet<>();
    int next = 0, frames = 0, missed = 0, page = 0;
    boolean more = true;
    int part = args.length > 3 ? Integer.parseInt(args[3]) : 0, parts = args.length > 3 ? Integer.parseInt(args[4]) : 1;
    next = page = part;
    next *= 15;
    while (more) {
      int layout = Maps.layout(rom, 8);
      Maps.show(layout, 0, 0, 0, 0, 0);
      int count = 0;
      for (int slot = 0; slot < 15; slot++) {
        int id = Maps.person(next, slot, 8 + slot % 5 * 46, 8 + slot / 5 * 48, next & 1, 2);
        if (id < 0) { more = false; break; }
        who.add(id >> 8);
        next++;
        count++;
      }
      Maps.redraw();
      if (count == 0) break;
      if (Maps.compose() < 0) throw new AssertionError("Compose");
      if (Maps.stat(2) != count) { missed++; System.out.println("Page " + page + ": " + Maps.stat(2) + " of " + count); }
      Maps.save(args[2] + "/people" + String.format("%02d", page) + ".png");
      page += parts;
      next += 15 * (parts - 1);
      frames += count;
    }
    System.out.println("Characters " + who.size() + ", frames " + frames + ", incomplete pages " + missed);
    if (missed > 0 || parts == 1 && who.size() < 140) throw new AssertionError("Characters");
  }
}
