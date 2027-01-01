package br.firered;
import android.content.Context;
import android.net.Uri;
import java.io.*;
import java.security.*;

/** ROM do pacote ou, na variante sem ROM, a cópia escolhida pelo usuário. */
final class Rom {
  static final int SIZE = 1 << 24;
  static final String SHA1 = "51ab6d001412cdc3d6da16fb824ab8084123b1dd";
  private Rom() {}
  static File file(Context c) {
    return new File(c.getFilesDir(), "game.gba");
  }
  static InputStream open(Context c) throws IOException {
    try {
      return c.getAssets().open("game.gba");
    } catch (FileNotFoundException absent) {
      return new FileInputStream(file(c));
    }
  }
  static boolean present(Context c) {
    try (InputStream in = c.getAssets().open("game.gba")) {
      return true;
    } catch (IOException absent) {
      return file(c).length() == SIZE;
    }
  }
  /** Copia o documento e só o mantém se for a revisão esperada. */
  static boolean install(Context c, Uri source) throws IOException {
    File part = File.createTempFile("rom", ".part", c.getCacheDir());
    try {
      MessageDigest sum = MessageDigest.getInstance("SHA-1");
      long total = 0;
      try (InputStream in = c.getContentResolver().openInputStream(source);
           FileOutputStream out = new FileOutputStream(part)) {
        if (in == null) throw new IOException();
        byte[] block = new byte[65536];
        for (int n; total <= SIZE && (n = in.read(block)) > 0; total += n) {
          sum.update(block, 0, n);
          out.write(block, 0, n);
        }
        out.getFD().sync();
      }
      String hex = String.format("%040x", new java.math.BigInteger(1, sum.digest()));
      return total == SIZE && hex.equals(SHA1) && part.renameTo(file(c));
    } catch (NoSuchAlgorithmException impossible) {
      throw new IOException(impossible);
    } finally {
      part.delete();
    }
  }
}
