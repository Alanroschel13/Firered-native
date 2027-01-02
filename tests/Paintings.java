package br.firered;
import java.io.*;
import java.nio.file.*;

/** Move between paintings, including the optional backgrounds of Maps 1.zip. */
public class Paintings {
  public static void main(String[] args)throws Exception{
    byte[] rom=Files.readAllBytes(Paths.get(args[0]));
    Maps.folder=args[1];
    if(!Campaign.boot(rom,new short[63*38400],null))throw new IOException();
    Campaign.fieldArt(Maps.art("materials",false));
    Campaign.step(0,new short[38400],new short[8192],false);
    for(int[] scene:new int[][]{{80,8,9},{79,19,18},{81,15,13},{89,4,14},{117,22,44},{81,9,20}}){
      int id=scene[0],layout=Maps.layout(rom,id-1);
      if(!new File(args[1],String.format("%08x.jpg",id<<16)).exists() && (id==89||id==117))continue;
      Maps.show(layout,scene[1],scene[2],0,0,0);
      if((Maps.compose()&256)==0 || Maps.stat(1)!=0)throw new AssertionError("missing "+id);
      if(args.length>2)Maps.save(args[2]+"/"+id+"-"+scene[1]+".png");
      System.out.println("Painted "+id);
    }
  }
}
