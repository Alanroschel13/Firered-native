package br.firered;
import java.io.*;

/** Validação do save Flash de 128 KiB da FireRed. */
final class SaveFile {
  static final int SIZE = 131072;
  private SaveFile() {}
  /** Algum setor gravado pelo jogo tem a assinatura no rodapé. */
  static boolean valid(byte[] data) {
    if (data.length != SIZE) return false;
    for (int i = 0xff8; i < SIZE; i += 4096)
      if (data[i] == 0x25 && data[i + 1] == 0x20 && data[i + 2] == 1 && data[i + 3] == 8) return true;
    return false;
  }
  /** Aceita 128 KiB, com até 16 bytes de relógio no fim. Outro conteúdo gera IOException. */
  static byte[] read(InputStream raw) throws IOException {
    byte[] data = new byte[SIZE];
    new DataInputStream(raw).readFully(data);
    int extra = 0;
    while (raw.read() >= 0)
      if (++extra > 16) throw new IOException("Tamanho");
    if (!valid(data)) throw new IOException("Assinatura");
    return data;
  }
}
