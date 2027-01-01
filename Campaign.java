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
  static native byte[] capture();
  static native boolean restore(byte[] data);
  static native void advance(int keys, int extra, boolean fancy);
  static boolean ready;
  Pad pad;
  AtomicFile file;
  byte[] saved = new byte[131072], next = new byte[131072];
  boolean fancy;
  short[] art() throws IOException {
    short[] result = new short[63 * 38400];
    Bitmap tile = Bitmap.createBitmap(240, 160, Bitmap.Config.RGB_565);
    Canvas canvas = new Canvas(tile);
    ShortBuffer out = ShortBuffer.allocate(38400);
    String[] sheets = {"scenes.png", "places.png", "gyms.png", "league.png", "journey.png",
        "routes.png", "islands.png", "summits.png", "harbors.png"};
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
    immersive();
    stick = getPreferences(0).getBoolean("stick", false);
    large = getPreferences(0).getBoolean("large", false);
    swap = getPreferences(0).getBoolean("swap", false);
    haptics = getPreferences(0).getBoolean("haptic", true);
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
  int speed = 1;
  boolean large, stick, swap, haptics;
  void toast(String message) {
    Toast.makeText(this, message, Toast.LENGTH_SHORT).show();
  }
  @SuppressWarnings("deprecation")
  void immersive() {
    if (Build.VERSION.SDK_INT >= 30) {
      WindowInsetsController bars = getWindow().getInsetsController();
      if (bars != null) {
        bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
        bars.hide(WindowInsets.Type.systemBars());
        return;
      }
    }
    getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
        | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
  }
  public void onWindowFocusChanged(boolean focus) {
    super.onWindowFocusChanged(focus);
    if (focus)
      immersive();
    else if (pad != null)
      pad.mask = pad.tap = 0;
  }
  void pauseGame() {
    menuOpen = true;
    pad.stop();
    persist();
  }
  void dialog(AlertDialog.Builder b) {
    AlertDialog d = b.create();
    d.setOnDismissListener(v -> {
      if (current == d) {
        current = null;
        resumeFromMenu();
      }
    });
    current = d;
    d.show();
  }
  AlertDialog current;
  void resumeFromMenu() {
    menuOpen = false;
    if (foreground && !isFinishing() && pad != null) {
      immersive();
      pad.start();
    }
  }
  void menu() {
    if (menuOpen || pad == null)
      return;
    pauseGame();
    dialog(new AlertDialog.Builder(this)
               .setTitle("FireRed  /  Pausa")
               .setItems(new String[] {"Continuar", "Controles",
                             "Cenários • " + (fancy ? "Redesenhados" : "GBA"),
                             "Exportar save (.sav)", "Explorar Pallet nativa", "Sair do jogo"},
                   (d, i) -> {
                     if (i == 1)
                       controls();
                     if (i == 2) {
                       fancy = !fancy;
                       getPreferences(0).edit().putBoolean("art", fancy).apply();
                     }
                     if (i == 3)
                       exportSave();
                     if (i == 4)
                       startActivity(new Intent(this, Main.class));
                     if (i == 5)
                       dialog(new AlertDialog.Builder(this)
                                  .setTitle("Sair da campanha?")
                                  .setMessage("O progresso que você não salvou pode ser perdido.")
                                  .setPositiveButton("Sair", (v, j) -> finish())
                                  .setNegativeButton("Voltar", null));
                   }));
  }
  void controls() {
    boolean[] values = {stick, large, swap, haptics};
    dialog(new AlertDialog.Builder(this)
               .setTitle("Controles")
               .setMultiChoiceItems(new String[] {"Alavanca virtual", "Botões maiores",
                                        "Direcional à direita", "Vibração ao tocar"},
                   values, (d, i, on) -> values[i] = on)
               .setPositiveButton("Aplicar",
                   (d, i) -> {
                     stick = values[0];
                     large = values[1];
                     swap = values[2];
                     haptics = values[3];
                     getPreferences(0)
                         .edit()
                         .putBoolean("stick", stick)
                         .putBoolean("large", large)
                         .putBoolean("swap", swap)
                         .putBoolean("haptic", haptics)
                         .apply();
                     pad.invalidate();
                   })
               .setNegativeButton("Cancelar", null));
  }
  AtomicFile slot(int i) {
    return new AtomicFile(new File(getFilesDir(), "fr04-" + i + ".state"));
  }
  void slots(boolean save) {
    pauseGame();
    String[] names = new String[3];
    for (int i = 0; i < names.length; i++) {
      long time = slot(i).getBaseFile().lastModified();
      names[i] = "Espaço " + (i + 1) + "    •    "
          + (time == 0 ? "Vazio"
                       : android.text.format.DateFormat.format("dd/MM/yyyy  HH:mm", time));
    }
    dialog(new AlertDialog.Builder(this)
               .setTitle(save ? "Salvar estado" : "Carregar estado")
               .setItems(names,
                   (d, i) -> {
                     boolean exists = slot(i).getBaseFile().exists();
                     if (!exists) {
                       if (save)
                         writeSlot(i);
                       else
                         toast("Este espaço está vazio.");
                       return;
                     }
                     dialog(new AlertDialog.Builder(this)
                                .setTitle(names[i])
                                .setMessage(save ? "Substituir o estado deste espaço?"
                                                 : "Voltar a este ponto? Você perderá o progresso "
                                                   + "atual que não salvou.")
                                .setPositiveButton(save ? "Substituir" : "Carregar",
                                    (v, j) -> {
                                      if (save)
                                        writeSlot(i);
                                      else
                                        readSlot(i);
                                    })
                                .setNegativeButton("Cancelar", null));
                   })
               .setNegativeButton("Voltar", null));
  }
  void writeSlot(int i) {
    byte[] data = capture();
    if (data == null) {
      toast("Não foi possível capturar o estado.");
      return;
    }
    AtomicFile f = slot(i);
    FileOutputStream raw = null;
    try {
      java.util.zip.CRC32 sum = new java.util.zip.CRC32();
      sum.update(data);
      raw = f.startWrite();
      DataOutputStream out = new DataOutputStream(raw);
      out.writeInt(0x46520501);
      out.writeLong(sum.getValue());
      out.write(data);
      out.flush();
      f.finishWrite(raw);
      toast("Estado salvo no espaço " + (i + 1));
    } catch (IOException ex) {
      f.failWrite(raw);
      toast("Falha ao gravar estado.");
    }
  }
  void readSlot(int i) {
    try {
      byte[] file = slot(i).readFully();
      if (file.length < 1036 || file.length > 8388620)
        throw new IOException();
      DataInputStream in = new DataInputStream(new ByteArrayInputStream(file));
      if (in.readInt() != 0x46520501)
        throw new IOException();
      long expected = in.readLong();
      byte[] data = Arrays.copyOfRange(file, 12, file.length);
      java.util.zip.CRC32 sum = new java.util.zip.CRC32();
      sum.update(data);
      if (sum.getValue() != expected || !restore(data))
        throw new IOException();
      speed = 1;
      toast("Estado carregado • 1×");
    } catch (IOException ex) {
      toast("Estado inválido ou incompatível.");
    }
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
  class Pad extends ConsoleView implements Choreographer.FrameCallback {
    Bitmap screen = Bitmap.createBitmap(240, 160, Bitmap.Config.RGB_565);
    short[] video = new short[38400], sound = new short[8192];
    ShortBuffer buf = ShortBuffer.wrap(video);
    AudioTrack audio;
    long deadline;
    int mask, tap, count;
    boolean active;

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
      int budget = speed == 1 ? 4 : 2;
      while (now >= deadline && budget-- > 0) {
        if (speed > 1)
          advance(mask | tap, speed - 1, fancy);
        int n = step(mask | tap, video, sound, fancy);
        tap = 0;
        if (speed == 1 && audio != null && n > 0)
          audio.write(sound, 0, n, AudioTrack.WRITE_NON_BLOCKING);
        deadline += 16742706;
        changed = true;
        if (++count % 180 == 0)
          persist();
      }
      if (now >= deadline)
        deadline = now + 16742706;
      if (changed) {
        buf.rewind();
        screen.copyPixelsFromBuffer(buf);
        invalidate();
      }
      Choreographer.getInstance().postFrameCallback(this);
    }
    final RectF dst = new RectF();
    public void screen(float x, float y, float width, float height) {
      dst.set(x, y, x + width, y + height);
      canvas.drawBitmap(screen, null, dst, null);
    }
    protected void onDraw(Canvas c) {
      c.drawColor(Deck.BACK);
      scale = Math.min(getHeight() / 360f, getWidth() / 600f);
      if (scale <= 0)
        return;
      vertical = (getHeight() - scale * 360) / 2;
      c.translate(0, vertical);
      c.scale(scale, scale);
      deck.layout(getWidth() / scale, large, stick, swap);
      canvas = c;
      deck.draw(this, mask, speed);
      canvas = null;
    }
    void feedback() {
      if (haptics)
        performHapticFeedback(HapticFeedbackConstants.VIRTUAL_KEY);
    }
    public boolean onTouchEvent(MotionEvent e) {
      if (scale <= 0 || !active)
        return true;
      int action = e.getActionMasked();
      if (action == MotionEvent.ACTION_CANCEL) {
        mask = tap = 0;
        invalidate();
        return true;
      }
      int keys = 0;
      for (int j = 0; j < e.getPointerCount(); j++) {
        if (action == MotionEvent.ACTION_UP
            || (action == MotionEvent.ACTION_POINTER_UP && j == e.getActionIndex()))
          continue;
        float x = e.getX(j) / scale, y = (e.getY(j) - vertical) / scale;
        if (y < 0 || y > 360)
          continue;
        int hit = deck.hit(x, y);
        if (hit < 0 && action == MotionEvent.ACTION_DOWN) {
          feedback();
          if (hit == Deck.SPEED) {
            speed = speed % 4 + 1;
            if (audio != null) {
              audio.pause();
              audio.flush();
              if (speed == 1)
                audio.play();
            }
            toast(speed == 1 ? "Velocidade normal" : "Velocidade " + speed + "× • sem áudio");
            invalidate();
          } else if (hit == Deck.MENU)
            menu();
          else
            slots(hit == Deck.SAVE);
          return true;
        }
        if (hit > 0)
          keys |= hit;
      }
      if ((keys & ~mask) != 0)
        feedback();
      tap |= keys & ~mask;
      mask = keys;
      invalidate();
      return true;
    }
  }
}
