package br.firered;
import java.nio.*;
import java.nio.file.*;
import java.io.*;
import java.awt.image.BufferedImage;
import javax.imageio.ImageIO;
public class Paintings {
  public static void main(String[] args)throws Exception{
    byte[] rom=Files.readAllBytes(Paths.get(args[0]));
    Maps.folder=args[1];
    if(!Campaign.boot(rom,new short[63*38400],null))throw new IOException();
    Campaign.fieldArt(Maps.art("materials",false),false);
    Campaign.fieldArt(Maps.art("pallet",true),true);
    Campaign.step(0,new short[38400],new short[8192],false);
    for(int[] scene:new int[][]{{80,8,9},{79,19,18},{81,15,13},{89,4,14},{117,22,44},{81,9,20}}){
      int id=scene[0],layout=Maps.layout(rom,id-1);
      File path=new File(args[1],"paintings/"+id+".jpg");
      if(!path.exists())continue;
      Maps.show(layout,scene[1],scene[2],0,0,0);
      Maps.compose();
      BufferedImage im=ImageIO.read(path);
      int w=im.getWidth(),h=im.getHeight();
      ByteBuffer buffer=ByteBuffer.allocateDirect(w*h*4).order(ByteOrder.nativeOrder());
      buffer.asIntBuffer().put(im.getRGB(0,0,w,h,null,0,w));
      if(Campaign.paintingNeeded()!=id || Campaign.installPainting(id,ByteBuffer.allocateDirect(4))
          || !Campaign.installPainting(id,buffer))throw new AssertionError(id);
      if((Maps.compose()&256)==0)throw new AssertionError("missing "+id);
      if(args.length>2)Maps.save(args[2]+"/"+id+"-"+scene[1]+".png");
      int seen=0, fallback=0,wrong=0,exact=0;
      for(int y=-3;y<h/32-4;y+=3)for(int x=-6;x<w/32-6;x+=3){
        Maps.show(layout,x,y,3,7,0);
        int code=Maps.compose();
        if(code<0)throw new AssertionError("compose");
        if((code&256)==0){fallback++;continue;}
        seen++;
        int match=0;
        for(int j=3;j<=6;j++)for(int i=6;i<=8;i++){
          int u=(x+i)*32+6,v=(y+j)*32+14;
          if(u>=w||v>=h)continue;
          if((im.getRGB(u,v)&0xffffff)==(Maps.field.getInt((j*64*960+i*64)*4)>>>8))match++;
        }
        if(match>0)exact++;
        if(Maps.stat(-2)!=x || Maps.stat(-3)!=y){
          wrong++;System.out.println("wrong "+id+" "+x+" "+y+" -> "+Maps.stat(-2)+" "+Maps.stat(-3));
        }
      }
      System.out.println(id+" painted "+seen+" fallback "+fallback+" mismatch "+wrong);
      if(wrong>0||seen==0||exact<seen*9/10)throw new AssertionError(id);
    }
  }
}
