package br.firered;

import java.io.IOException;
import java.nio.file.*;
import java.util.Arrays;
import java.util.zip.CRC32;

/** Replay scroll, direction changes, fades, and water. Excludes atlas decoding and emulator steps. */
public class FrameTime {
  public static void main(String[] args) throws Exception {
    byte[] rom = Files.readAllBytes(Paths.get(args[0]));
    Maps.folder = args[1];
    if (!Campaign.boot(rom, new short[63*38400], null)) throw new IOException();
    Campaign.fieldArt(Maps.art("materials",false));
    Campaign.step(0,new short[38400],new short[8192],false);
    // Addresses of the translation. The original keeps the same maps 0x120b8 earlier.
    int shift = 0x82ef5e8 - Maps.layout(rom, 77);
    for (int base : new int[]{0x82ef5e8,0x82f1430,0x82f2354,0x82e7790,0x82f76f4}) {
      int layout = base - shift;
      long[] times = new long[192];
      CRC32 hash = new CRC32();
      for (int n=-32;n<times.length;n++) {
        int x=(n+32)%48, y=((n+32)/48)%2;
        if(y==1)x=47-x;
        int cx=(base==0x82f2354?15:2)+x/16;
        Maps.show(layout,cx,3,x%16,Math.abs(n/4)%16,n>=160 && n<168 ? n-159:0);
        Maps.clock(n+32);
        if(n==-32) Maps.compose();
        long t=System.nanoTime();
        int code=Campaign.fieldFrame(Maps.field);
        long elapsed=System.nanoTime()-t;
        if(code<0 && n<160)throw new AssertionError("Frame "+n);
        if(n>=0){
          times[n]=elapsed;
          Maps.field.rewind();
          hash.update(Maps.field);
        }
      }
      Arrays.sort(times);
      System.out.printf("%x %08x median %.3f ms p95 %.3f ms%n",base,hash.getValue(),
          times[96]/1e6,times[182]/1e6);
    }
  }
}
