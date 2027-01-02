package br.firered;
import java.nio.file.*;
public class Flash {
  static native int probe(int keys);
  public static void main(String[] args)throws Exception{
    byte[] rom=Files.readAllBytes(Paths.get(args[0]));
    if(!Campaign.boot(rom,new short[63*38400],null))throw new AssertionError();
    Campaign.step(0,new short[38400],new short[8192],false);
    Maps.show(0x832520c,5,4,0,0,0);
    int dark=probe(0);
    for(int first:new int[]{1024,2048}){
      probe(first);probe(3072);probe(first);
      if(probe(0)!=dark)throw new AssertionError("Flash during trade");
    }
    int lit=probe(1024|32),held=probe(0);
    Maps.show(0x8326130,3,5,0,0,0);
    int floor=probe(0);
    Maps.show(0x82ef5e8,1,1,0,0,0);
    int outside=probe(1024);
    Maps.show(0x832520c,5,4,0,0,0);
    int back=probe(0);
    System.out.println(dark+" -> "+held+" / "+floor+" -> "+back);
    if(dark>2400 || held<30000 || (lit>>>16)!=32 || (lit&65535)!=dark ||
       floor<30000 || (outside>>>16)!=1024 || back!=dark)throw new AssertionError();
  }
}
