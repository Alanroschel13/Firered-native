package br.firered;

import java.awt.image.BufferedImage;
import java.io.*;
import javax.imageio.ImageIO;

/** Brings the characters of hd/people to the size of the doors. The feet stay where they are. */
public final class Stature {
    /** 1 is the size drawn in hd/people. native/actors.h scales the contact shadow to match. */
    static final double SCALE = .8;

    static double lanczos(double x) {
        x = Math.abs(x);
        if (x < 1e-9) return 1;
        return x >= 3 ? 0 : 3 * Math.sin(Math.PI * x) * Math.sin(Math.PI * x / 3) / (Math.PI * Math.PI * x * x);
    }
    /** Weight of each source pixel for each output pixel, fixed at the anchor. */
    static double[][] weights(int n, double anchor) {
        double[][] all = new double[n][n];
        for (int i = 0; i < n; i++) {
            double at = (i + .5 - anchor) / SCALE + anchor - .5;
            for (int j = 0; j < n; j++) all[i][j] = lanczos((j - at) * SCALE);
            // Outside the cell there is nothing, so only the inner sums are 1.
            double full = 0;
            for (int j = (int) at - 8; j <= at + 8; j++) full += lanczos((j - at) * SCALE);
            for (int j = 0; j < n; j++) all[i][j] /= full;
        }
        return all;
    }
    static void cell(float[] in, float[] out, int w, int h, double[][] across, double[][] down) {
        float[] half = new float[w * h * 4];
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) for (int s = 0; s < w; s++) {
            float k = (float) across[x][s];
            if (k != 0) for (int c = 0; c < 4; c++) half[(y * w + x) * 4 + c] += k * in[(y * w + s) * 4 + c];
        }
        for (int y = 0; y < h; y++) for (int s = 0; s < h; s++) {
            float k = (float) down[y][s];
            if (k != 0) for (int x = 0; x < w * 4; x++) out[y * w * 4 + x] += k * half[s * w * 4 + x];
        }
    }
    static BufferedImage shrink(BufferedImage all, int w, int h) {
        int W = all.getWidth(), H = all.getHeight();
        double[][] across = weights(w, w / 2.), down = weights(h, h - (w == 192 ? 56 : 16));
        BufferedImage result = new BufferedImage(W, H, BufferedImage.TYPE_INT_ARGB);
        int[] px = new int[w * h];
        for (int top = 0; top < H; top += h) for (int left = 0; left < W; left += w) {
            all.getRGB(left, top, w, h, px, 0, w);
            float[] in = new float[w * h * 4], out = new float[w * h * 4];
            for (int i = 0; i < px.length; i++) {
                float a = px[i] >>> 24;
                in[i * 4 + 3] = a;
                for (int c = 0; c < 3; c++) in[i * 4 + c] = (px[i] >> 8 * c & 255) * a / 255;
            }
            cell(in, out, w, h, across, down);
            for (int i = 0; i < px.length; i++) {
                float a = Math.max(0, Math.min(255, out[i * 4 + 3]));
                px[i] = a < 2 ? 0 : Math.round(a) << 24;
                if (px[i] != 0) for (int c = 0; c < 3; c++)
                    px[i] |= Math.max(0, Math.min(255, Math.round(out[i * 4 + c] * 255 / a))) << 8 * c;
            }
            result.setRGB(left, top, w, h, px, 0, w);
        }
        return result;
    }
    public static void main(String[] args) throws IOException {
        int count = 0;
        new File(args[1]).mkdirs();
        for (File f : new File(args[0]).listFiles()) {
            String name = f.getName();
            if (!name.endsWith(".png")) continue;
            boolean wide = name.endsWith("Gear.png") || name.equals("Biker.png") || name.equals("OldManLyingDown.png");
            BufferedImage all = ImageIO.read(f);
            int w = wide ? 192 : 96, h = wide ? 192 : 144;
            if (all.getWidth() % w + all.getHeight() % h != 0) throw new IOException(name);
            ImageIO.write(shrink(all, w, h), "png", new File(args[1], name));
            count++;
        }
        System.out.println("Characters resized " + count);
    }
}
