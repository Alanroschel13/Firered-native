package br.firered;

import java.awt.image.BufferedImage;
import java.io.*;
import javax.imageio.ImageIO;

/** Cuts the paintings of hd/maps into the 1024px squares the app loads on demand. */
public final class Paintings {
    static BufferedImage square(BufferedImage all, int x, int y, int type) {
        // Always 1024 wide. Blocks outside the map are never read.
        int w = Math.min(1024, all.getWidth() - x), h = Math.min(1024, all.getHeight() - y);
        BufferedImage part = new BufferedImage(1024, h, type);
        part.getRaster().setRect(all.getRaster().createChild(x, y, w, h, 0, 0, null));
        return part;
    }
    /** A mask of 255 marks the blocks that the painting does not cover. */
    static boolean covers(BufferedImage kinds, int x, int y) {
        for (int v = y; v < Math.min(y + 1024, kinds.getHeight()); v += 64)
            for (int u = x; u < Math.min(x + 1024, kinds.getWidth()); u += 64)
                if (kinds.getRaster().getSample(u, v, 0) != 255) return true;
        return false;
    }
    public static void main(String[] args) throws IOException {
        int count = 0;
        for (File f : new File(args[0]).listFiles()) {
            if (!f.getName().matches("[0-9]{3}\\.jpg")) continue;
            int id = Integer.parseInt(f.getName().substring(0, 3));
            BufferedImage art = ImageIO.read(f);
            BufferedImage kinds = ImageIO.read(new File(args[0], f.getName().substring(0, 3) + ".png"));
            if (art.getWidth() != kinds.getWidth() || art.getHeight() != kinds.getHeight()
                || art.getWidth() % 64 + art.getHeight() % 64 != 0
                || kinds.getType() != BufferedImage.TYPE_BYTE_GRAY) throw new IOException(f.getName());
            for (int y = 0; y < art.getHeight(); y += 1024) for (int x = 0; x < art.getWidth(); x += 1024) {
                if (!covers(kinds, x, y)) continue;
                String key = String.format("%08x", id << 16 | y / 1024 << 8 | x / 1024);
                Materials.save(square(art, x, y, art.getType()), new File(args[1], key + ".jpg"));
                ImageIO.write(square(kinds, x, y, kinds.getType()), "png", new File(args[1], key + ".png"));
                count++;
            }
        }
        System.out.println("Painting squares " + count);
    }
}
