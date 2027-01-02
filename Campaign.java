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
  static native boolean boot(byte[] rom, short[] art, byte[] save);
  static native int fieldBitmap(Bitmap target);
  static native void fieldArt(int[] data);
  static native int fieldNeeds();
  static native int fieldWants();
  static native void fieldDrop();
  static native String fieldCast();
  static native boolean fieldSheet(String name, int[] pixels, int width);
  static native boolean fieldPrepare(int[] data, java.nio.ByteBuffer buffer);
  static native boolean fieldInstall(int address, java.nio.ByteBuffer buffer);
  static native int step(int keys, short[] pixels, short[] pcm, boolean fancy);
  static native void backup(byte[] save);
  static native void setCheats(int mask);
  static native int tradeNotice();
  static native boolean replaceSave(byte[] save);
  static native byte[] capture();
  static native boolean restore(byte[] data);
  static native void advance(int keys, int extra, boolean fancy);
  static boolean ready;
  private static final java.util.concurrent.ExecutorService ART_LOADER =
      java.util.concurrent.Executors.newSingleThreadExecutor(r -> new Thread(() -> {
        android.os.Process.setThreadPriority(android.os.Process.THREAD_PRIORITY_BACKGROUND);
        r.run();
      }, "FieldArt"));
  Pad pad;
  AtomicFile file;
  byte[] saved = new byte[131072], next = new byte[131072];
  boolean fancy;
  short[] art() throws IOException {
    short[] result = new short[63 * 38400];
    byte[] block = new byte[38400 * 2];
    try (DataInputStream in = new DataInputStream(getAssets().open("battle.rgb565"))) {
      ShortBuffer colors =
          java.nio.ByteBuffer.wrap(block).order(java.nio.ByteOrder.LITTLE_ENDIAN).asShortBuffer();
      for (int i = 0; i < 63; i++) {
        in.readFully(block);
        colors.position(0);
        colors.get(result, i * 38400, 38400);
      }
      if (in.read() != -1)
        throw new IOException("Arquivo de cenários inválido");
    }
    return result;
  }
  public void onCreate(Bundle b) {
    super.onCreate(b);
    android.widget.TextView loading = new android.widget.TextView(this);
    loading.setBackgroundColor(Deck.BACK);
    loading.setTextColor(Deck.LIGHT);
    loading.setGravity(Gravity.CENTER);
    loading.setText("FireRed  •  Carregando…");
    setContentView(loading);
    loading.post(() -> {
      if (isFinishing() || isDestroyed())
        return;
      if (Rom.present(this))
        openGame(loading);
      else
        askRom(loading, "Escolha a sua ROM FireRed PT-BR v1.1 (.gba)");
      deliverPending();
    });
  }
  private static final int ROM = 42, IMPORT = 43;
  private android.widget.TextView romView;
  // Variante sem ROM: o arquivo é lido no aparelho e fica no espaço privado do app.
  private void askRom(android.widget.TextView view, String message) {
    romView = view;
    view.setText(message + "\n\nToque aqui para selecionar o arquivo.");
    view.setOnClickListener(v -> pick(ROM));
  }
  private void pick(int request) {
    try {
      startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT)
                                 .addCategory(Intent.CATEGORY_OPENABLE)
                                 .setType("*/*"),
          request);
    } catch (android.content.ActivityNotFoundException e) {
      toast("Seletor de arquivos indisponível.");
    }
  }
  private void receiveRom(android.net.Uri source) {
    android.widget.TextView view = romView;
    view.setOnClickListener(null);
    view.setText("Conferindo a ROM…");
    new Thread(() -> {
      boolean ok = false;
      try {
        ok = Rom.install(this, source);
      } catch (IOException | SecurityException e) {
        android.util.Log.e("FireRed", "ROM", e);
      }
      final boolean done = ok;
      runOnUiThread(() -> {
        if (isFinishing() || isDestroyed())
          return;
        if (done)
          openGame(view);
        else
          askRom(view, "Este arquivo não é a FireRed PT-BR v1.1 esperada.");
      });
    }).start();
  }
  // Resultado do seletor que chegou antes de o jogo estar pronto (Activity recriada).
  private int pendingRequest;
  private android.net.Uri pendingUri;
  private void deliver(int request, android.net.Uri source) {
    if (request == ROM && !ready && romView != null) {
      pendingUri = null;
      receiveRom(source);
    } else if (request == IMPORT && ready && pad != null) {
      pendingUri = null;
      receiveSave(source);
    } else {
      pendingRequest = request;
      pendingUri = source;
    }
  }
  private void deliverPending() {
    if (pendingUri != null)
      deliver(pendingRequest, pendingUri);
  }
  private File previousSave() {
    return new File(getFilesDir(), "campanha.anterior.sav");
  }
  private void importMenu() {
    if (!previousSave().exists()) {
      pick(IMPORT);
      return;
    }
    pauseGame();
    dialog(new AlertDialog.Builder(this)
               .setTitle("Importar save")
               .setItems(new String[] {"Escolher arquivo .sav", "Restaurar save anterior à importação"},
                   (d, i) -> {
                     if (i == 0)
                       pick(IMPORT);
                     else
                       receiveSave(android.net.Uri.fromFile(previousSave()));
                   }));
  }
  private void receiveSave(android.net.Uri source) {
    new Thread(() -> {
      byte[] data = null;
      try (InputStream raw = getContentResolver().openInputStream(source)) {
        if (raw != null)
          data = SaveFile.read(raw);
      } catch (IOException | SecurityException e) {
        android.util.Log.w("FireRed", "Save", e);
      }
      final byte[] found = data;
      runOnUiThread(() -> {
        if (isFinishing() || isDestroyed() || pad == null)
          return;
        if (found == null)
          toast("Este arquivo não é um save da FireRed. Nada foi alterado.");
        else
          confirmSave(found);
      });
    }).start();
  }
  private void confirmSave(byte[] data) {
    if (current != null)
      current.dismiss();
    pauseGame();
    dialog(new AlertDialog.Builder(this)
               .setTitle("Importar save?")
               .setMessage("O save atual do app será substituído e o jogo voltará à tela inicial. "
                   + "Os espaços de estado não mudam. Dá para desfazer em Importar save.")
               .setPositiveButton("Importar",
                   (d, i) -> {
                     // Só um save verdadeiro substitui a cópia guardada.
                     if (SaveFile.valid(saved)) {
                       AtomicFile copy = new AtomicFile(previousSave());
                       FileOutputStream out = null;
                       try {
                         out = copy.startWrite();
                         out.write(saved);
                         copy.finishWrite(out);
                       } catch (IOException e) {
                         copy.failWrite(out);
                         toast("Sem espaço para guardar o save atual. Nada foi alterado.");
                         return;
                       }
                     }
                     if (replaceSave(data)) {
                       persist();
                       toast("Save importado.");
                     }
                   })
               .setNegativeButton("Cancelar", null));
  }
  private void openGame(android.widget.TextView loading) {
    stick = getPreferences(0).getBoolean("stick", false);
    large = getPreferences(0).getBoolean("large", false);
    swap = getPreferences(0).getBoolean("swap", false);
    haptics = getPreferences(0).getBoolean("haptic", true);
    file = new AtomicFile(new File(getFilesDir(), "campanha.sav"));
    fancy = getPreferences(0).getBoolean("art", true);
    String stage = "núcleo ARM64";
    try {
      System.loadLibrary("mgba_libretro");
      stage = "save";
      Arrays.fill(saved, (byte) 255);
      if (file.getBaseFile().exists() || new File(file.getBaseFile() + ".bak").exists()) {
        saved = file.readFully();
        if (saved.length != 131072)
          throw new IOException();
      }
      if (!ready) {
        stage = "ROM";
        byte[] rom = new byte[1 << 24];
        try (DataInputStream in = new DataInputStream(Rom.open(this))) {
          in.readFully(rom);
        }
        stage = "cenários";
        short[] scenes = art();
        stage = "inicialização do núcleo";
        ready = boot(rom, scenes, saved);
        if (!ready)
          throw new IOException();
      }
      stage = "controles";
      pad = new Pad();
      setContentView(pad);
      getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
      if (foreground)
        pad.start();
      if (hasWindowFocus())
        immersive();
    } catch (IOException | RuntimeException | LinkageError ex) {
      if (pad != null)
        pad.stop();
      pad = null;
      android.util.Log.e("FireRed", stage, ex);
      loading.setText("Falha ao abrir • " + stage + "\n" + ex.getClass().getSimpleName()
          + "\nMantenha o aplicativo instalado para preservar os saves.");
      setContentView(loading);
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
    if (result == RESULT_OK && data != null && data.getData() != null) {
      if (request == ROM || request == IMPORT) {
        deliver(request, data.getData());
        return;
      }
    }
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
    if (pad == null || !pad.isAttachedToWindow() || !hasWindowFocus())
      return;
    pad.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
        | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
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
               .setItems(
                   new String[] {"Continuar", "Cheats  •  " + Integer.bitCount(cheats) + " ativos",
                       "Controles", "Mapa e batalhas • " + (fancy ? "HD" : "GBA"),
                       "Exportar save (.sav)", "Importar save (.sav)", "Explorar Pallet HD • prévia",
                       "Sair do jogo"},
                   (d, i) -> {
                     if (i == 1)
                       cheatsMenu();
                     if (i == 2)
                       controls();
                     if (i == 3) {
                       fancy = !fancy;
                       getPreferences(0).edit().putBoolean("art", fancy).apply();
                     }
                     if (i == 4)
                       exportSave();
                     if (i == 5)
                       importMenu();
                     if (i == 6)
                       startActivity(new Intent(this, Main.class));
                     if (i == 7)
                       dialog(new AlertDialog.Builder(this)
                                  .setTitle("Sair da campanha?")
                                  .setMessage("O progresso que você não salvou pode ser perdido.")
                                  .setPositiveButton("Sair", (v, j) -> finish())
                                  .setNegativeButton("Voltar", null));
                   }));
  }
  // Session only: a fresh app process always starts with cheats off.
  static int cheats;
  int dp(int n) {
    return Math.round(n * getResources().getDisplayMetrics().density);
  }
  void cheatsMenu() {
    String[] names = {"Sem encontros aleatórios", "Turbo A", "Ataque máximo", "Defesa máxima",
        "Velocidade máxima", "Precisão elevada", "Evasão elevada", "Dano extremo",
        "EXP para toda a equipe", "EXP em dobro", "Captura 100%",
        "Evoluir Pokémon de troca (L+R)"};
    String[] details = {"Evita lutas ao caminhar e surfar. Treinadores continuam ativos.",
        "Segure A para repetir. Também confirma escolhas.",
        "Eleva o ataque físico e especial em batalha.",
        "Eleva a defesa física e especial em batalha.",
        "Aumenta a velocidade do Pokémon. Golpes prioritários ainda valem.",
        "Aumenta a chance de acertar golpes.", "Aumenta a chance de desviar de golpes.",
        "Aumenta muito o dano. Desligue antes de tentar capturar.",
        "Quem ficou no banco também recebe EXP. Exclui ovos, desmaiados e nível 100.",
        "Dobra a EXP recebida. Funciona junto com a EXP para toda a equipe.",
        "Garante a captura com qualquer bola em encontros que permitem capturar.",
        "No mapa, aperte L e R juntos. Evolui o primeiro da equipe que evolui por troca, como "
            + "Kadabra. Alguns precisam segurar o item da troca. B cancela quando não gasta item."};
    android.widget.ScrollView scroll = new android.widget.ScrollView(this);
    android.widget.LinearLayout list = new android.widget.LinearLayout(this);
    list.setOrientation(android.widget.LinearLayout.VERTICAL);
    list.setPadding(dp(18), dp(6), dp(18), dp(8));
    scroll.addView(list);
    android.widget.TextView info = new android.widget.TextView(this);
    info.setText(
        "Só nesta sessão. Salve um estado antes de usar. Desligar não desfaz ações realizadas.");
    info.setTextColor(Deck.GOLD);
    info.setTextSize(13);
    info.setPadding(dp(6), dp(6), dp(6), dp(10));
    list.addView(info, -1, -2);
    android.widget.Switch[] toggles = new android.widget.Switch[names.length];
    for (int i = 0; i < names.length; i++) {
      final int bit = 1 << i;
      android.widget.Switch toggle = new android.widget.Switch(this);
      toggles[i] = toggle;
      toggle.setChecked((cheats & bit) != 0);
      android.text.SpannableString text =
          new android.text.SpannableString(names[i] + "\n" + details[i]);
      text.setSpan(new android.text.style.StyleSpan(Typeface.BOLD), 0, names[i].length(), 0);
      text.setSpan(
          new android.text.style.RelativeSizeSpan(.82f), names[i].length(), text.length(), 0);
      text.setSpan(new android.text.style.ForegroundColorSpan(Deck.MUTED), names[i].length(),
          text.length(), 0);
      toggle.setText(text);
      toggle.setTextSize(16);
      toggle.setTextColor(Deck.LIGHT);
      toggle.setSwitchPadding(dp(14));
      toggle.setPadding(dp(6), dp(11), dp(6), dp(11));
      toggle.setMinHeight(dp(62));
      toggle.setThumbTintList(new android.content.res.ColorStateList(
          new int[][] {{android.R.attr.state_checked}, {}}, new int[] {Deck.GOLD, Deck.MUTED}));
      toggle.setOnCheckedChangeListener((v, on) -> {
        cheats = on ? cheats | bit : cheats & ~bit;
        setCheats(cheats);
      });
      list.addView(toggle, -1, -2);
    }
    dialog(new AlertDialog.Builder(this)
               .setTitle("Cheats da campanha")
               .setView(scroll)
               .setNeutralButton("Desligar todos", null)
               .setPositiveButton("Voltar ao jogo", null));
    current.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {
      for (android.widget.Switch toggle : toggles) toggle.setChecked(false);
    });
  }
  /** Results of L+R, in the order of native/trade.h. */
  void tradeMessage(int notice) {
    String[] messages = {"", "Ninguém na equipe evolui por troca.",
        "Falta segurar o item da troca. Onix, por exemplo, usa Revestimento Metálico.",
        "Essa evolução precisa da Pokédex Nacional.",
        "Evolução por troca indisponível nesta ROM. Código " + (notice >> 4) + "."};
    int kind = notice & 15;
    if (kind > 0 && kind < messages.length) Toast.makeText(this, messages[kind], Toast.LENGTH_LONG).show();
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
    if (pad == null)
      finish();
    else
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
  @Override
  public void onTrimMemory(int level) {
    super.onTrimMemory(level);
    if (pad == null || level < TRIM_MEMORY_RUNNING_LOW) return;
    fieldDrop();
    if (level < TRIM_MEMORY_UI_HIDDEN) pad.paintAfter = android.os.SystemClock.uptimeMillis() + 30000;
  }
  class Pad extends ConsoleView implements Choreographer.FrameCallback {
    Bitmap screen = Bitmap.createBitmap(240, 160, Bitmap.Config.RGB_565);
    short[] video = new short[38400], sound = new short[8192];
    ShortBuffer buf = ShortBuffer.wrap(video);
    AudioTrack audio;
    long deadline;
    int mask, tap, count;
    boolean active;

    Bitmap hdScreen;
    final Paint hdPaint = new Paint(Paint.FILTER_BITMAP_FLAG);
    int fieldCode = -1;
    Bitmap readField(String asset) throws IOException {
      BitmapFactory.Options plain = new BitmapFactory.Options();
      plain.inScaled = false;
      try (InputStream in = getAssets().open("hd/" + asset)) {
        Bitmap b = BitmapFactory.decodeStream(in, null, plain);
        if (b == null) throw new IOException(asset);
        return b;
      }
    }
    int[] readColors(String asset) throws IOException {
      Bitmap b = readField(asset);
      int w = b.getWidth(), h = b.getHeight();
      int[] colors = new int[w * h];
      b.getPixels(colors, 0, w, 0, 0, w, h);
      b.recycle();
      return colors;
    }
    // Colour from the .jpg, material number (times 32) from the .png.
    int[] readTiles(String name) throws IOException {
      int[] colors = readColors(name + ".jpg");
      Bitmap mask = readField(name + ".png");
      try {
        int w = mask.getWidth(), h = mask.getHeight();
        if (colors.length != w * h) throw new IOException(name);
        // A whole primary material mask would allocate another 10 MiB.
        int[] kinds = new int[w * 16];
        for (int y = 0; y < h; y += 16) {
          int rows = Math.min(16, h - y);
          mask.getPixels(kinds, 0, w, 0, y, w, rows);
          int start = y * w;
          for (int i = 0; i < w * rows; i++)
            colors[start + i] = colors[start + i] & 0xffffff | (kinds[i] >> 5 & 7 | kinds[i] >> 1 & 8 | (kinds[i] & 15) << 4) << 24;
        }
        return colors;
      } finally {
        mask.recycle();
      }
    }
    int missing, loading, starved;
    // Without memory the paintings wait and the atlases carry on.
    long paintAfter;
    // Atlases follow the tilesets of the current map. They are decoded in the
    // background and stay in a small native cache. Until one is ready the
    // original picture is shown.
    boolean loadTiles() {
      int need = fieldNeeds();
      boolean ready = need == 0;
      // Paintings of whole maps arrive square by square without holding the frame.
      final int key = !ready ? need
          : android.os.SystemClock.uptimeMillis() < paintAfter ? 0 : fieldWants();
      if (key == 0 || key == missing || loading != 0) return ready;
      loading = key;
      ART_LOADER.execute(() -> {
        java.nio.ByteBuffer tiles = null;
        boolean full = false;
        try {
          int[] source = readTiles(String.format(java.util.Locale.ROOT, "%08x", key));
          java.nio.ByteBuffer output = java.nio.ByteBuffer.allocateDirect(source.length * 4);
          if (fieldPrepare(source, output)) tiles = output;
        } catch (OutOfMemoryError ex) {
          full = true;
          android.util.Log.w("FireRed", "Sem memória para " + Integer.toHexString(key));
        } catch (IOException | RuntimeException ex) {
          // Squares that a painting does not cover are not in the package.
          if (key >>> 24 != 0) android.util.Log.e("FireRed", "Atlas " + Integer.toHexString(key), ex);
        }
        final java.nio.ByteBuffer result = tiles;
        final boolean noMemory = full;
        runOnUiThread(() -> {
          loading = 0;
          if (pad != this || isDestroyed()) return;
          if (noMemory) {
            fieldDrop();
            paintAfter = android.os.SystemClock.uptimeMillis() + 30000;
            if (key >>> 24 != 0 && ++starved >= 3) missing = key;
          } else if (key >>> 24 == 0) {
            if (result == null || !fieldInstall(key, result)) fieldInstall(key, null);
          } else if (result == null || !fieldInstall(key, result)) missing = key;
          else starved = 0;
        });
      });
      return ready;
    }
    boolean casting;
    // Character sheets, read when someone new shows up on the map.
    void loadCast() {
      if (casting) return;
      String name = fieldCast();
      if (name == null) return;
      casting = true;
      ART_LOADER.execute(() -> {
        int[] pixels = null;
        int width = 0;
        try {
          Bitmap b = readField("people/" + name + ".png");
          width = b.getWidth();
          pixels = new int[width * b.getHeight()];
          b.getPixels(pixels, 0, width, 0, 0, width, b.getHeight());
          b.recycle();
        } catch (IOException | RuntimeException | OutOfMemoryError ex) {
          android.util.Log.e("FireRed", "Personagem " + name, ex);
        }
        final int[] result = pixels;
        final int columns = width;
        runOnUiThread(() -> {
          casting = false;
          if (pad != this || isDestroyed()) return;
          // Without art the game's own drawing stays.
          if (result == null || !fieldSheet(name, result, columns)) fieldSheet(name, null, 0);
        });
      });
    }
    void loadField() throws IOException {
      fieldArt(readColors("materials.png"));
      hdScreen = Bitmap.createBitmap(960, 640, Bitmap.Config.ARGB_8888);
    }
    void present() {
      fieldCode = fancy && hdScreen != null && loadTiles() ? fieldBitmap(hdScreen) : -1;
      if (fieldCode >= 0) {
        loadCast();
      } else {
        buf.rewind();
        screen.copyPixelsFromBuffer(buf);
      }
    }
    Pad() {
      super(Campaign.this);
      fieldDrop();
      try {
        loadField();
      } catch (IOException | OutOfMemoryError ex) {
        hdScreen = null;
        Toast.makeText(Campaign.this, "Mapa clássico ativo. Arte HD indisponível.", Toast.LENGTH_LONG).show();
      }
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
      // Bound catch-up after a missed vsync. Leave time to compose the map.
      int budget = speed == 1 ? 2 : 1;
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
        if (System.nanoTime() - now > 8000000L) break;
      }
      if (now >= deadline)
        deadline += ((now - deadline) / 16742706 + 1) * 16742706;
      if (changed) {
        tradeMessage(tradeNotice());
        present();
        invalidate();
      }
      Choreographer.getInstance().postFrameCallback(this);
    }
    final RectF dst = new RectF();
    public void screen(float x, float y, float width, float height) {
      dst.set(x, y, x + width, y + height);
      if (fieldCode < 0) {
        canvas.drawBitmap(screen, null, dst, null);
        return;
      }
      canvas.drawBitmap(hdScreen, null, dst, hdPaint);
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
      if (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_CANCEL) deck.release();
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
        boolean start = (action == MotionEvent.ACTION_DOWN || action == MotionEvent.ACTION_POINTER_DOWN)
            && j == e.getActionIndex();
        int hit = deck.touch(e.getPointerId(j), x, y, start);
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
