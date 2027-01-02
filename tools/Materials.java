package br.firered;

import java.awt.image.*;
import java.io.*;
import java.util.*;
import javax.imageio.*;
import javax.imageio.stream.ImageOutputStream;

/** Bake the Pallet material style into the game's 64px blocks at packaging time. */
public final class Materials {
    // Roof surfaces by atlas, row, first and last column. No collision data involved.
    static final Map<String,BitSet> roofs = new TreeMap<>();
    static void roof(String set, int... ranges) {
        BitSet ids = new BitSet();
        for (int i=0;i<ranges.length;i+=3) {
            int row = ranges[i]*16;
            ids.set(row+ranges[i+1],row+ranges[i+2]+1);
        }
        roofs.put("082d"+set,ids);
    }
    static {
        roof("4b04",2,8,11,3,0,3,4,8,11,5,0,3,24,9,15);
        roof("4b34",0,0,4,0,8,12,2,8,12,3,0,4);
        roof("4b4c",0,5,8,1,0,6);
        roof("4b64",2,0,5,3,0,4,4,8,14,5,0,4,5,8,12,8,0,3);
        roof("4b7c",0,8,12,1,0,4,7,0,5,8,0,2);
        roof("4b94",2,3,10,3,0,2,3,8,10,4,3,7,5,0,2,5,8,11);
        roof("4bac",1,9,12,2,0,2,5,8,12,6,0,4);
        roof("4bc4",1,0,4,2,8,10,3,4,7,3,12,15,4,0,3);
        roof("4bdc",0,8,10,1,3,6,2,3,6);
        roof("4bf4",3,10,15,4,0,3);
        roof("4c0c",0,8,10,1,0,4,1,5,7,1,13,15,3,0,2);
        roof("50bc",0,1,7,0,9,15,1,14,15,2,5,7,7,0,2,7,8,10,16,0,3);
        roof("50d4",0,9,13,1,0,5,2,0,6,2,8,14,4,11,13,5,3,5,9,0,7);
        roof("50ec",0,9,13,1,0,5,6,8,10,7,0,2);
    }
    static int lum(int p) {return (54*(p>>16&255)+183*(p>>8&255)+19*(p&255))>>8;}
    static int clamp(double n) {return Math.min(255,Math.max(0,(int)(n+.5)));}
    static double sat(double n) {return Math.min(1,Math.max(0,n));}
    static final double[] tile = new double[4096], grain = new double[4096];
    static void palette(BufferedImage town) {
        // Pallet's western house. Two whole courses repeated with staggered joints.
        for(int y=0;y<64;y++) for(int x=0;x<64;x++){
            int i=y*64+x;
            int p=town.getRGB(401+x*80/64,226+y);
            tile[i]=lum(p)-148;
            grain[i]=lum(town.getRGB(452+x,587+y/2))-185;
        }
        double avg=Arrays.stream(tile).average().getAsDouble();
        double mean=Arrays.stream(grain).average().getAsDouble();
        for(int i=0;i<4096;i++){tile[i]-=avg;grain[i]-=mean;}
    }
    // Pallet material samples in the same 64px world scale. Keep geometry and
    // the game's collision grid separate. The mask records which pixels cast shadows.
    static BufferedImage town;
    static int mix(int p,int q,double t){
        return clamp((p>>16&255)*(1-t)+(q>>16&255)*t)<<16 |
               clamp((p>>8&255)*(1-t)+(q>>8&255)*t)<<8 |
               clamp((p&255)*(1-t)+(q&255)*t);
    }
    static int light(int p,double d){
        return clamp((p>>16&255)+d)<<16 | clamp((p>>8&255)+d)<<8 | clamp((p&255)+d);
    }
    static int ground(int p,int m,int x,int y,Raster mask){
        int u=x&63,v=y&63;
        double border=0;
        int other=m==1?64:32;
        for(int n=2;n<=10;n+=2){
            if(mask.getSample(x-Math.min(n,u),y,0)==other ||
               mask.getSample(x+Math.min(n,63-u),y,0)==other ||
               mask.getSample(x,y-Math.min(n,v),0)==other ||
               mask.getSample(x,y+Math.min(n,63-v),0)==other){
                border=(12-n)*.1;
                break;
            }
        }
        if(border>0){
            double blade=Math.sin(.95*u+v*.31)+Math.cos(v*1.05-u*.32);
            if(m==1)return light(p,border*(10+blade*8));
            return light(p,border*(-26+blade*6));
        }
        return p;
    }
    static void landscape(BufferedImage atlas,WritableRaster mask,boolean viridian){
        for(int id:viridian?new int[]{5,6,7,13}:new int[]{2,3,4,5,223,231,244,245,246,252,253}){
            int ox=id%16*64,oy=id/16*64;
            for(int y=0;y<64;y++)for(int x=0;x<64;x++){
                int p=atlas.getRGB(ox+x,oy+y);
                int mat=mask.getSample(ox+x,oy+y,0);
                if(id==2 || id==3){
                    // Town noticeboard, with two stakes and shadow.
                    int q=town.getRGB(321+x,890+y);
                    boolean board=x>=6&&x<57&&y>=13&&y<49;
                    boolean post=(x>=11&&x<=17||x>=46&&x<=52)&&y>=48&&y<64;
                    p=board||post?q:0x94b758;
                    mat=board||post?0:32;
                }else if(viridian||id==5){
                    int q=town.getRGB(472+x,499+y);
                    double edge=sat((30-Math.hypot(Math.max(0,Math.abs(x-32)-6),
                            Math.max(0,Math.abs(y-32)-6))*1.26)*.25);
                    edge*=sat((y-6)*.6)*sat((59-y)*.6);
                    p=mix(0x94b758,q,edge);
                    mat=edge>.5?0:32;
                }else if(id>=223){
                    boolean side=id==244||id==245;
                    boolean sand=id==223;
                    int u=side?x-(id==245?32:0):x&31;
                    int v=side?(y&31)*45/32:y-9;
                    boolean picket=u>=8&&u<=23 && v>=Math.abs(u-15)-1 && v<=44;
                    boolean rail=!side&&(v>=15&&v<=21||v>=28&&v<=34);
                    if(picket||rail){
                        p=town.getRGB(355+u,712+v);
                        mat=0;
                    }else{
                        p=sand?0xcbb278:0x94b758;
                        mat=sand?64:32;
                    }
                }else if(id==4&&mat==0){
                    p=light(p,5);
                }
                atlas.setRGB(ox+x,oy+y,p);
                mask.setSample(ox+x,oy+y,0,mat);
            }
        }
    }
    // Cerulean embeds the fence in the top third of certain roof blocks.
    static void ceruleanFence(BufferedImage image,WritableRaster mask){
        for(int col=11;col<=13;col++)for(int x=0;x<64;x++){
            int at=64*col+x;
            int top=col==12?32:32+(col==11?Math.max(0,44-x):Math.max(0,x-20))*20/44;
            for(int y=0;y<top;y++){
                int u=x&31,v=y-9;
                boolean wood=(u>=8&&u<=23&&v>=Math.abs(u-15)-1)||(v>=15&&v<=21);
                image.setRGB(at,y+128,wood?town.getRGB(355+u,712+v):0x94b758);
                mask.setSample(at,y+128,0,wood?0:32);
            }
        }
        for(int y=9;y<64;y++)for(int x=30;x<64;x++){
            int u=x-32,v=y-9;
            boolean wood=u>=8&&u<=23&&v>=Math.abs(u-15)-1;
            boolean rail=u>15&&(v>=15&&v<=21||v>=28&&v<=34);
            image.setRGB(320+x,y,wood||rail?town.getRGB(355+u,712+Math.min(44,v)):0x94b758);
            mask.setSample(320+x,y,0,wood||rail?0:32);
        }
    }
    static int bake(BufferedImage image, Raster mask, BitSet ids) {
        int w=image.getWidth(), h=image.getHeight(), changed=0;
        if(w!=1024 || h%64!=0 || w!=mask.getWidth() || h!=mask.getHeight())
            throw new IllegalArgumentException("Invalid atlas");
        int[] pix=image.getRGB(0,0,w,h,null,0,w);
        int[] source=pix.clone();
        boolean cerulean=ids==roofs.get("082d4b64");
        Random noise=new Random(18);
        for(int y=0;y<h;y++)for(int x=0;x<w;x++){
            int i=y*w+x,m=mask.getSample(x,y,0)/32;
            if(m==1 || m==2){pix[i]=ground(pix[i],m,x,y,mask);continue;}
            if(m==3 || m==4 || m==5)continue;
            int p=pix[i], l=lum(p);
            if(l<10)continue;
            int u=x&63,v=y&63,k=64*v+u;
            int r=p>>16&255,g=p>>8&255,b=p&255;
            int hi=Math.max(r,Math.max(g,b)),lo=Math.min(r,Math.min(g,b));
            // Sample inside the same block. Do not cast shadows across unrelated atlas cells.
            int up=lum(source[i-w*Math.min(3,v)]),left=lum(source[i-Math.min(3,u)]);
            int down=lum(source[i+w*Math.min(3,63-v)]),right=lum(source[i+Math.min(3,63-u)]);
            double bevel=Math.max(-14,Math.min(14,(down-up+right-left)*.13));
            double flat=sat(1-(Math.abs(up-down)+Math.abs(left-right))/120.);
            double d=bevel+(noise.nextDouble()-.5)*(m==6?17:7);
            double mix=0, warmth=0;
            if(m==0 && ids!=null){
                // Cast a narrow shadow below trim. Keep signs, dark outlines and logos legible.
                d-=sat((l-up-25)/90.)*10;
                if(cerulean && y>=64 && y<320 && b>r+15 && g>r+12 && b-g<32 && l>45){
                    d+=tile[k]*1.4; mix=.12;
                }else if(ids.get((y>>6)*16+(x>>6)) && !(b>r+36 && b>g+26 && l>100) && hi-lo>29 && l>55 && l<234){
                    d+=tile[k]*(.55+.55*flat);
                    mix=.14;
                }else if(b>r+30 && b-g>28 && g>r+16 && b>148){
                    // Blue glazing. A cool upper pane and a soft diagonal sky reflection.
                    int a=(u+v)&63;
                    d+=flat*((a<8?18:a<12?7:0)-13);
                    mix=.36;
                }else if(l>128 && hi-lo<57){
                    int seam=v%16;
                    d+=flat*(seam==0?-23:seam==1?13:4-seam*.55);
                    mix=.09;
                }else if(r>b+30 && g>b+10 && r>g){
                    d+=flat*(3*Math.sin(.81*u+Math.sin(.15*v))+2*Math.cos(u*.31));
                    warmth=4;
                }
            }else if(m==6){
                d+=flat*grain[k]*.35;
            }
            double fade=sat((l-12)/42.);
            d*=fade;
            pix[i]=clamp(r+d+(l-r)*mix+warmth)<<16 | clamp(g+d+(l-g)*mix)<<8 |
                   clamp(b+d+(l-b)*mix-warmth);
            changed++;
        }
        image.setRGB(0,0,w,h,pix,0,w);
        return changed;
    }
    // Details live in world-space materials rather than in every 64px cell.
    // This avoids rows of identical stones and keeps the grass still while scrolling.
    static void patch(BufferedImage dst,int cx,int cy,int sx,int sy,int radius,double opacity){
        for(int y=-radius;y<=radius;y++)for(int x=-radius;x<=radius;x++){
            double alpha=sat((radius-Math.hypot(x,y))*.16)*opacity;
            int old=dst.getRGB(cx+x,cy+y);
            dst.setRGB(cx+x,cy+y,mix(old,town.getRGB(sx+x,sy+y),alpha));
        }
    }
    static void meadow(File dst)throws IOException{
        BufferedImage sheet=ImageIO.read(new File("hd/materials.png"));
        patch(sheet,48,93,290,871,20,.93);
        patch(sheet,198,174,658,937,24,.8);
        patch(sheet,104,206,414,686,19,.86);
        patch(sheet,346,159,572,627,14,.85);
        patch(sheet,465,53,222,625,13,.75);
        ImageIO.write(sheet,"png",new File(dst,"materials.png"));
    }
    static int[] mean(BufferedImage sheet,int x0,int y0){
        long[] sum=new long[3];
        for(int p:sheet.getRGB(x0,y0,256,256,null,0,256))for(int k=0;k<3;k++)sum[k]+=p>>16-8*k&255;
        return new int[]{(int)(sum[0]>>16),(int)(sum[1]>>16),(int)(sum[2]>>16)};
    }
    // Ground pixels hold one plain colour per material. Move it to the painted ground.
    static void repave(BufferedImage image,WritableRaster mask,int[][] step,int[] paving){
        int w=image.getWidth(),h=image.getHeight();
        int[] pix=image.getRGB(0,0,w,h,null,0,w);
        for(int i=0;i<pix.length;i++){
            int m=mask.getSample(i%w,i/w,0);
            int p=pix[i];
            // Town paving around buildings was filed under rock floor.
            if(m==192&&Math.abs((p>>16&255)-paving[0])<22&&Math.abs((p>>8&255)-paving[1])<22&&Math.abs((p&255)-paving[2])<22)
                {mask.setSample(i%w,i/w,0,m=160);p=paving[0]<<16|paving[1]<<8|paving[2];}
            if(m%32!=0||step[m/32]==null)continue;
            int[] d=step[m/32];
            pix[i]=clamp((p>>16&255)+d[0])<<16|clamp((p>>8&255)+d[1])<<8|clamp((p&255)+d[2]);
        }
        image.setRGB(0,0,w,h,pix,0,w);
    }
    // Blocks cut from the paintings by tools/harvest.py. Mask 255 keeps the atlas.
    static int blocks(String name,BufferedImage image,WritableRaster mask,List<String> list,BufferedImage art,Raster kinds){
        int count=0;
        for(int n=0;n<list.size();n++){
            String[] at=list.get(n).split(" ");
            if(!at[0].equals(name))continue;
            int id=Integer.parseInt(at[1]);count++;
            for(int y=0;y<64;y++)for(int x=0;x<64;x++){
                int k=kinds.getSample(n%16*64+x,n/16*64+y,0);
                if(k==255)continue;
                image.setRGB(id%16*64+x,id/16*64+y,art.getRGB(n%16*64+x,n/16*64+y));
                mask.setSample(id%16*64+x,id/16*64+y,0,k);
            }
        }
        return count;
    }
    static void save(BufferedImage img, File dst) throws IOException {
        ImageWriter writer=ImageIO.getImageWritersByFormatName("jpeg").next();
        try(FileOutputStream file=new FileOutputStream(dst);
            ImageOutputStream out=ImageIO.createImageOutputStream(file)){
            writer.setOutput(out);
            ImageWriteParam settings=writer.getDefaultWriteParam();
            settings.setCompressionMode(ImageWriteParam.MODE_EXPLICIT);
            settings.setCompressionQuality(.94f);
            // Preserve coloured edges on windows, shingles and signs (JPEG 4:4:4).
            javax.imageio.metadata.IIOMetadata meta=writer.getDefaultImageMetadata(
                    ImageTypeSpecifier.createFromRenderedImage(img),settings);
            String format=meta.getNativeMetadataFormatName();
            javax.imageio.metadata.IIOMetadataNode root=
                    (javax.imageio.metadata.IIOMetadataNode)meta.getAsTree(format);
            org.w3c.dom.NodeList channels=root.getElementsByTagName("componentSpec");
            for(int i=0;i<channels.getLength();i++){
                org.w3c.dom.Element node=(org.w3c.dom.Element)channels.item(i);
                node.setAttribute("HsamplingFactor","1");
                node.setAttribute("VsamplingFactor","1");
            }
            meta.setFromTree(format,root);
            writer.write(null,new IIOImage(img,null,meta),settings);
        }finally{writer.dispose();}
    }
    public static void main(String[] args) throws IOException {
        File src=new File(args[0]), dst=new File(args[1]);
        if(src.getCanonicalFile().equals(dst.getCanonicalFile()))throw new IOException("Use separate output");
        town=ImageIO.read(new File("hd/maps/078.jpg")); palette(town);
        BufferedImage old=ImageIO.read(new File("hd/materials.png")),ground=ImageIO.read(new File("hd/ground.png"));
        ImageIO.write(ground,"png",new File(dst,"materials.png"));
        int[][] step=new int[8][];
        int[][] before={null,mean(old,0,0),mean(old,256,0),null,null,{214,209,194}},after={null,mean(ground,0,0),mean(ground,256,0),null,null,mean(ground,0,512)};
        for(int m:new int[]{1,2,5}){step[m]=new int[3];for(int k=0;k<3;k++)step[m][k]=after[m][k]-before[m][k];}
        List<String> list=java.nio.file.Files.readAllLines(java.nio.file.Paths.get("hd/blocks.txt"));
        BufferedImage art=ImageIO.read(new File("hd/blocks.jpg"));
        Raster artKinds=ImageIO.read(new File("hd/blocks.png")).getRaster();
        int reused=0;
        int count=0;
        for(File f:src.listFiles()){
            if(!f.getName().matches("08[0-9a-f]{6}\\.jpg"))continue;
            String name=f.getName().substring(0,8);
            BufferedImage img=ImageIO.read(f);
            BufferedImage kinds=ImageIO.read(new File(src,name+".png"));
            WritableRaster mask=kinds.getRaster();
            bake(img,mask,roofs.get(name));
            if(name.equals("082d4b64"))ceruleanFence(img,mask);
            if(name.equals("082d4b04")||name.equals("082d4b34"))landscape(img,mask,name.equals("082d4b34"));
            repave(img,mask,step,before[5]);
            reused+=blocks(name,img,mask,list,art,artKinds);
            ImageIO.write(kinds,"png",new File(dst,name+".png"));
            save(img,new File(dst,f.getName()));
            count++;
        }
        if(reused!=list.size())throw new IOException("Blocks without an atlas");
        System.out.println("Material atlases "+count+", painted blocks "+reused);
    }
}
