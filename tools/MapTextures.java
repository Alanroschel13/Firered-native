package br.firered;

import java.awt.image.BufferedImage;
import java.io.*;
import javax.imageio.ImageIO;

/** Map-space texture coordinates for painted backgrounds. Source coordinates are
 * in preview units. A block is one collision cell and occupies 64 texels. */
public final class MapTextures {
    static final class Surface {
        final int id, width, height;
        final double[] x, y;
        final int[][] decals;
        Surface(int id, int w, int h, double[] x, double[] y, int[][] decals) {
            this.id=id; width=w; height=h; this.x=x; this.y=y; this.decals=decals;
        }
    }
    // Each pair anchors a map grid line (or the middle of a doorway) to a
    // texture coordinate. Decal bounds select nearby terrain UVs wherever
    // the reference contains a static actor. Live actors are drawn separately.
    static final Surface[] scenes={
        new Surface(89,24,40,
            new double[]{0,0,5,151,10,301,11,331,13,393,16,477,18,542,22,657,24,720},
            new double[]{0,0,5,161,6,210,8,243,11,393,14,446,16,530,18,600,20,654,21,692,23,742,24,776,29,928,31,987,32,1016,35,1102,36,1138,40,1280},
            new int[][]{{349,591,461,656,-147,7},{591,510,638,551,-69,0},
                {383,792,416,826,60,0},{480,831,527,869,-67,0}}),
        new Surface(117,54,69,
            new double[]{0,0,5.5,98,10,179,17,302,25,446,29.5,523,33,590,40,710,48,852,54,960},
            new double[]{0,0,9.5,177,13,232,22,402,33,607,43,798,53,995,59,1096,62.5,1180,69,1280},
            new int[][]{{391,437,444,481,79,0},{292,581,347,630,463,-492},
                {515,911,544,954,0,-55},{496,950,526,980,8,39},
                {262,725,293,757,-50,0},{783,362,805,385,0,-42}})
    };
    static double coord(double[] anchors,double v) {
        int j=2;
        while (j+2<anchors.length && anchors[j]<v) j+=2;
        return anchors[j-1]+(anchors[j+1]-anchors[j-1])*(v-anchors[j-2])/(anchors[j]-anchors[j-2]);
    }
    static int blend(int a,int b,double t) {
        int c=0;
        for(int i=0;i<=16;i+=8)c|=(int)((a>>i&255)*(1-t)+(b>>i&255)*t+.5)<<i;
        return c;
    }
    static int sample(BufferedImage src,double x,double y) {
        x=Math.max(0,Math.min(src.getWidth()-1.001,x-.5));
        y=Math.max(0,Math.min(src.getHeight()-1.001,y-.5));
        int i=(int)x,j=(int)y;
        return blend(blend(src.getRGB(i,j),src.getRGB(i+1,j),x-i),
                     blend(src.getRGB(i,j+1),src.getRGB(i+1,j+1),x-i),y-j);
    }
    public static void main(String[] args)throws IOException {
        File root=new File(args[0]),out=new File(args[1]);
        out.mkdirs();
        for(Surface s:scenes) {
            String name=String.format(java.util.Locale.ROOT,"%03d",s.id);
            File file=new File(root,name+".jpg");
            if(!file.exists())continue;
            BufferedImage src=ImageIO.read(file);
            double sx=src.getWidth()/s.x[s.x.length-1],sy=src.getHeight()/s.y[s.y.length-1];
            if(Math.abs(sx/sy-1)>.01)throw new IOException("Unexpected aspect ratio "+file);
            BufferedImage dst=new BufferedImage(s.width*64,s.height*64,BufferedImage.TYPE_INT_RGB);
            for(int j=0;j<dst.getHeight();j++){
                double v=coord(s.y,(j+.5)/64);
                for(int i=0;i<dst.getWidth();i++){
                    double u=coord(s.x,(i+.5)/64);
                    int rgb=sample(src,u*sx,v*sy);
                    for(int[] patch:s.decals){
                        double edge=Math.min(Math.min(u-patch[0],patch[2]-u),Math.min(v-patch[1],patch[3]-v));
                        if(edge>=-3)rgb=blend(rgb,sample(src,(u+patch[4])*sx,(patch.length>6 ? 444+(v-patch[1])*.32 : v+patch[5])*sy),
                            Math.min(1,(edge+3)/4));
                    }
                    dst.setRGB(i,j,rgb);
                }
            }
            Materials.save(dst,new File(out,name+".jpg"));
            ImageIO.write(new BufferedImage(dst.getWidth(),dst.getHeight(),BufferedImage.TYPE_BYTE_GRAY),
                    "png",new File(out,name+".png"));
            System.out.println("Painting "+s.id+" "+dst.getWidth()+"x"+dst.getHeight());
        }
    }
}
