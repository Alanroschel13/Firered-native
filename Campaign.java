package br.firered;
import android.app.*;
import android.content.Intent;
import android.graphics.*;
import android.media.*;
import android.os.*;
import android.util.AtomicFile;
import android.view.*;
import android.widget.Toast;
import java.io.*;
import java.nio.ShortBuffer;
import java.util.Arrays;

public class Campaign extends Activity {
  static {
    System.loadLibrary("mgba_libretro");
  }
  static native boolean boot(byte[] rom, short[] art, byte[] save);
  static native int step(int keys, short[] pixels, short[] pcm, boolean fancy);
  static native void backup(byte[] save);
  static boolean ready;
  Pad pad;
  AtomicFile file;
  byte[] saved = new byte[131072], next = new byte[131072];
  boolean fancy;
  short[] art() throws IOException {
    short[] result = new short[39 * 38400];
    Bitmap tile = Bitmap.createBitmap(240, 160, Bitmap.Config.RGB_565);
    Canvas canvas = new Canvas(tile);
    ShortBuffer out = ShortBuffer.allocate(38400);
    String[] sheets = {
        "scenes.png", "places.png", "gyms.png", "league.png", "journey.png", "routes.png"};
    for (int fileId = 0; fileId < sheets.length; fileId++) {
      try (InputStream in = getAssets().open(sheets[fileId])) {
        Bitmap src = BitmapFactory.decodeStream(in);
        for (int i = 0; i < (fileId == 0 ? 6 : fileId == 1 ? 2 : 8); i++) {
          int index = fileId == 0 ? i : i == 0 ? 6 : 0;
          int left = fileId == 0 ? 512 * (i % 3) : 0, top = fileId == 0 ? 512 * (i / 3) : 627 * i;
          int w = fileId == 0 ? 512 : 1254, h = fileId == 0 ? 352 : 627;
          if (fileId >= 2) {
            index = 7 + (fileId - 2) * 8 + i;
            w = src.getWidth() / 2;
            h = src.getHeight() / 4;
            left = w * (i % 2);
            top = src.getHeight() * (i / 2) / 4;
          }
          Paint filter = new Paint(Paint.FILTER_BITMAP_FLAG);
          int horizon = top + h * 47 / 100;
          canvas.drawBitmap(src, new Rect(left + 3, top + 3, left + w - 3, horizon),
              new Rect(0, 0, 240, 48), filter);
          canvas.drawBitmap(src, new Rect(left + 3, horizon, left + w - 3, top + h - 3),
              new Rect(0, 48, 240, 125), filter);
          canvas.drawBitmap(src, new Rect(left + 3, top + h - 28, left + w - 3, top + h - 3),
              new Rect(0, 125, 240, 160), filter);
          out.rewind();
          tile.copyPixelsToBuffer(out);
          System.arraycopy(out.array(), 0, result, index * 38400, 38400);
        }
        src.recycle();
      }
    }
    return result;
  }
  public void onCreate(Bundle b) {
    super.onCreate(b);
    file = new AtomicFile(new File(getFilesDir(), "campanha.sav"));
    fancy = getPreferences(0).getBoolean("art", true);
    try {
      Arrays.fill(saved, (byte) 255);
      if (file.getBaseFile().exists() || new File(file.getBaseFile() + ".bak").exists()) {
        saved = file.readFully();
        if (saved.length != 131072)
          throw new IOException();
      }
      if (!ready) {
        byte[] rom = new byte[1 << 24];
        try (DataInputStream in = new DataInputStream(getAssets().open("game.gba"))) {
          in.readFully(rom);
        }
        ready = boot(rom, art(), saved);
        if (!ready)
          throw new IOException();
      }
      pad = new Pad();
      setContentView(pad);
      getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    } catch (IOException ex) {
      Toast.makeText(this, "Falha ao abrir o jogo ou save.", Toast.LENGTH_LONG).show();
      finish();
    }
  }
  void persist() {
    backup(next);
    if (Arrays.equals(next, saved))
      return;
    FileOutputStream out = null;
    try {
      out = file.startWrite();
      out.write(next);
      file.finishWrite(out);
      System.arraycopy(next, 0, saved, 0, next.length);
    } catch (IOException e) {
      file.failWrite(out);
      Toast.makeText(this, "Erro ao gravar save.", Toast.LENGTH_LONG).show();
    }
  }
  private boolean menuOpen;
  private boolean foreground;
  private static final int EXPORT = 41;
  void exportSave() {
    persist();
    boolean empty = true;
    for (byte b : next)
      if (b != (byte) 255) {
        empty = false;
        break;
      }
    if (empty) {
      Toast.makeText(this, "Primeiro use START e SALVAR dentro do jogo.", Toast.LENGTH_LONG).show();
      return;
    }
    Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT)
                        .addCategory(Intent.CATEGORY_OPENABLE)
                        .setType("application/octet-stream")
                        .putExtra(Intent.EXTRA_TITLE, "FireRed-PTBR.sav");
    try {
      startActivityForResult(intent, EXPORT);
    } catch (android.content.ActivityNotFoundException e) {
      Toast.makeText(this, "Seletor de arquivos indisponível.", Toast.LENGTH_LONG).show();
    }
  }
  @Override
  protected void onActivityResult(int request, int result, Intent data) {
    super.onActivityResult(request, result, data);
    if (request != EXPORT || result != RESULT_OK || data == null || data.getData() == null
        || !ready)
      return;
    byte[] copy = new byte[131072];
    backup(copy);
    new Thread(() -> {
      try {
        try (OutputStream out = getContentResolver().openOutputStream(data.getData(), "wt")) {
          if (out == null)
            throw new IOException();
          out.write(copy);
        }
        runOnUiThread(() -> Toast.makeText(this, "Save exportado.", Toast.LENGTH_SHORT).show());
      } catch (IOException | SecurityException e) {
        runOnUiThread(
            ()
                -> Toast.makeText(this, "Não foi possível exportar o save.", Toast.LENGTH_LONG)
                       .show());
      }
    }).start();
  }
  void menu() {
    if (menuOpen || pad == null)
      return;
    menuOpen = true;
    pad.stop();
    persist();
    String[] items = {
        "Continuar", "Exportar save (.sav)", "Explorar Pallet nativa", "Sair do jogo"};
    AlertDialog dialog =
        new AlertDialog.Builder(this)
            .setTitle("Jogo pausado")
            .setItems(items,
                (d, i) -> {
                  if (i == 1)
                    exportSave();
                  if (i == 2)
                    startActivity(new Intent(this, Main.class));
                  if (i == 3) {
                    dialogPending = true;
                    new AlertDialog.Builder(this)
                        .setTitle("Sair da campanha?")
                        .setMessage("O progresso desde o último SALVAR no jogo pode ser perdido.")
                        .setPositiveButton("Sair", (v, j) -> finish())
                        .setNegativeButton("Continuar", null)
                        .setOnDismissListener(v -> resumeFromMenu())
                        .show();
                  }
                })
            .create();
    dialog.setOnDismissListener(d -> {
      if (!dialogPending)
        resumeFromMenu();
    });
    dialog.show();
  }
  boolean dialogPending;
  void resumeFromMenu() {
    dialogPending = false;
    menuOpen = false;
    if (foreground && !isFinishing() && pad != null)
      pad.start();
  }
  @Override
  public void onBackPressed() {
    menu();
  }
  protected void onResume() {
    super.onResume();
    foreground = true;
    if (pad != null && !menuOpen)
      pad.start();
  }
  protected void onPause() {
    foreground = false;
    if (pad != null) {
      pad.stop();
      persist();
    }
    super.onPause();
  }
  class Pad extends View implements Choreographer.FrameCallback {
    Bitmap screen = Bitmap.createBitmap(240, 160, Bitmap.Config.RGB_565);
    short[] video = new short[38400], sound = new short[8192];
    ShortBuffer buf = ShortBuffer.wrap(video);
    AudioTrack audio;
    long deadline;
    int mask, tap, count;
    boolean active;
    Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
    float scale, offset, base;
    final int[] ids = {4, 5, 6, 7, 0, 8, 2, 3, 10, 11};
    final float[] xs = {90, 90, 36, 144, 224, 306, 132, 228, 38, 322};
    final float[] ys = {-53, 53, 0, 0, 21, -21, 107, 107, -114, -114};
    final String[] labels = {"▲", "▼", "◀", "▶", "B", "A", "SELECT", "START", "L", "R"};
    Pad() {
      super(Campaign.this);
    }
    void start() {
      if (active)
        return;
      active = true;
      deadline = 0;
      try {
        audio = new AudioTrack.Builder()
                    .setAudioAttributes(new AudioAttributes.Builder()
                                            .setUsage(AudioAttributes.USAGE_GAME)
                                            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
                                            .build())
                    .setAudioFormat(new AudioFormat.Builder()
                                        .setSampleRate(32768)
                                        .setChannelMask(AudioFormat.CHANNEL_OUT_STEREO)
                                        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
                                        .build())
                    .setBufferSizeInBytes(Math.max(16384,
                        AudioTrack.getMinBufferSize(
                            32768, AudioFormat.CHANNEL_OUT_STEREO, AudioFormat.ENCODING_PCM_16BIT)))
                    .build();
        audio.play();
      } catch (Exception ignored) {
        if (audio != null)
          audio.release();
        audio = null;
      }
      Choreographer.getInstance().postFrameCallback(this);
    }
    void stop() {
      active = false;
      mask = tap = 0;
      Choreographer.getInstance().removeFrameCallback(this);
      if (audio != null) {
        audio.release();
        audio = null;
      }
    }
    public void doFrame(long now) {
      if (!active)
        return;
      if (now - deadline > 70000000)
        deadline = now;
      boolean changed = false;
      while (now >= deadline) {
        int n = step(mask | tap, video, sound, fancy);
        tap = 0;
        if (audio != null && n > 0)
          audio.write(sound, 0, n, AudioTrack.WRITE_NON_BLOCKING);
        deadline += 16742706;
        changed = true;
        if (++count % 180 == 0)
          persist();
      }
      if (changed) {
        buf.rewind();
        screen.copyPixelsFromBuffer(buf);
        invalidate();
      }
      Choreographer.getInstance().postFrameCallback(this);
    }
    void text(Canvas c, String s, float x, float y, int size, int color) {
      p.setTextAlign(Paint.Align.CENTER);
      p.setTextSize(size);
      p.setColor(color);
      p.setTypeface(Typeface.DEFAULT_BOLD);
      c.drawText(s, x, y + size * .35f, p);
    }
    protected void onDraw(Canvas c) {
      c.drawColor(0xff101b2e);
      scale = Math.min(getWidth() / 360f, getHeight() / 632f);
      offset = (getWidth() - 360 * scale) / 2;
      c.translate(offset, 0);
      c.scale(scale, scale);
      base = getHeight() / scale - 169;
      float top = (base - 370) / 2 + 17;
      text(c, fancy ? "CENÁRIOS  •  NOVOS" : "CENÁRIOS  •  GBA", 90, top - 28, 12, 0xff86e3ca);
      text(c, "MENU   Ⅱ", 277, top - 28, 12, 0xffffcc91);
      c.drawBitmap(screen, null, new RectF(0, top, 360, top + 240), null);
      for (int i = 0; i < 10; i++) {
        float x = xs[i], y = base + ys[i];
        boolean ab = i == 4 || i == 5;
        p.setColor((mask & (1 << ids[i])) != 0 ? 0xff50b59f : ab ? 0xffed6255 : 0xff314864);
        if (ab)
          c.drawCircle(x, y, 35, p);
        else {
          int w = i < 4 ? 25 : 35, h = i < 4 ? 25 : 17;
          c.drawRoundRect(x - w, y - h, x + w, y + h, 12, 12, p);
        }
        text(c, labels[i], x, y, ab ? 25 : i < 4 ? 19 : 12, Color.WHITE);
      }
    }
    public boolean onTouchEvent(MotionEvent e) {
      if (scale == 0)
        return true;
      int action = e.getActionMasked(), keys = 0;
      float top = (base - 370) / 2 + 17;
      if (action == 0 && Math.abs(e.getY() / scale - top + 28) < 23) {
        if (e.getX() < getWidth() / 2) {
          fancy = !fancy;
          getPreferences(0).edit().putBoolean("art", fancy).apply();
        } else
          menu();
        return true;
      }
      for (int j = 0; j < e.getPointerCount(); j++) {
        if (action == 1 || action == 3 || (action == 6 && j == e.getActionIndex()))
          continue;
        float x = (e.getX(j) - offset) / scale, y = e.getY(j) / scale - base;
        if (x >= 0 && x < 176 && Math.abs(y) < 85) {
          float dx = x - 90;
          if (Math.max(Math.abs(y), Math.abs(dx)) > 12)
            keys |= 1 << (Math.abs(dx) > Math.abs(y) ? dx > 0 ? 7 : 6 : y > 0 ? 5 : 4);
        } else
          for (int i = 4; i < 10; i++)
            if (Math.abs(xs[i] - x) < 40 && Math.abs(ys[i] - y) < (i < 6 ? 42 : 24))
              keys |= 1 << ids[i];
      }
      tap |= keys & ~mask;
      mask = keys;
      return true;
    }
  }
}
