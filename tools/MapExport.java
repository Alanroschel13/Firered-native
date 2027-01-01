package br.firered;

import java.awt.image.BufferedImage;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import javax.imageio.*;
import javax.imageio.stream.MemoryCacheImageOutputStream;

/** Render a complete background without sprites. Usage in BUILD.md. */
public final class MapExport {
    public static void main(String[] args) throws Exception {
        byte[] rom = Files.readAllBytes(Paths.get(args[0]));
        ByteBuffer data = ByteBuffer.wrap(rom).order(ByteOrder.LITTLE_ENDIAN);
        Maps.folder = args[1];
        if (!Campaign.boot(rom, new short[63*38400], null)) throw new IOException("boot");
        Campaign.fieldArt(Maps.art("materials",false),false);
        Campaign.fieldArt(Maps.art("pallet",true),true);
        Campaign.step(0,new short[38400],new short[8192],false);
        BufferedReader input = new BufferedReader(new InputStreamReader(System.in,"UTF-8"));
        for (String line; (line=input.readLine())!=null;) {
            String[] parts=line.split(" ",3);
            int id=Integer.parseInt(parts[0]), scale=Integer.parseInt(parts[1]);
            if (scale!=64 && scale!=32) throw new IOException("scale");
            int layout=Maps.layout(rom,id-1), addr=layout&0xffffff;
            if (layout==0 || Maps.UNUSED.contains(id)) throw new IOException("layout "+id);
            int w=data.getInt(addr), h=data.getInt(addr+4);
            BufferedImage map=new BufferedImage(w*scale,h*scale,BufferedImage.TYPE_INT_RGB);
            // Leave a one-block gutter for shadows and neighbours. Strides divisible
            // by four keep the world-space 256px textures in phase between views.
            for (int y=0;y<h;y+=8) for (int x=0;x<w;x+=12) {
                Maps.show(layout,x-1,y-1,0,0,0);
                Maps.clock(0);
                if (Maps.compose()<0 || Maps.stat(1)!=0 || Maps.stat(0)<38000)
                    throw new IOException("map "+id+" at "+x+","+y);
                for(int v=0;v<Math.min(8,h-y)*scale;v++)
                    for(int u=0;u<Math.min(12,w-x)*scale;u++){
                        int k=4*((64+v*64/scale)*960+64+u*64/scale);
                        int rgb=Maps.field.getInt(k)>>>8;
                        if(scale==32){
                            int b=Maps.field.getInt(k+4)>>>8,c=Maps.field.getInt(k+3840)>>>8,d=Maps.field.getInt(k+3844)>>>8;
                            int sum=0;
                            for(int s=0;s<=16;s+=8)
                                sum|=(((rgb>>s&255)+(b>>s&255)+(c>>s&255)+(d>>s&255)+2)/4)<<s;
                            rgb=sum;
                        }
                        map.setRGB(x*scale+u,y*scale+v,rgb);
                    }
            }
            ImageWriter writer=ImageIO.getImageWritersByFormatName("jpeg").next();
            try(MemoryCacheImageOutputStream out=new MemoryCacheImageOutputStream(new FileOutputStream(parts[2]))){
                writer.setOutput(out);
                ImageWriteParam options=writer.getDefaultWriteParam();
                options.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
                options.setCompressionQuality(.92f);
                writer.write(null,new IIOImage(map,null,null),options);
            } finally {writer.dispose();}
            System.out.println(id+" "+map.getWidth()+" "+map.getHeight());
        }
    }
}
