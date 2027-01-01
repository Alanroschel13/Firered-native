package br.firered;
import android.app.Activity;
import android.graphics.*;
import android.os.*;
import android.view.*;
import java.io.*;

public class Main extends Activity {
  static {
    System.loadLibrary("firered");
  }
  static native void load(byte[] bytes);
  static native void drawMap(int id, int[] pixels, int[] hero, int[] walls);
  Game game;
  public void onCreate(Bundle b) {
    super.onCreate(b);
    try (DataInputStream in = new DataInputStream(getAssets().open("game.gba"))) {
      byte[] bytes = new byte[16777216];
      in.readFully(bytes);
      load(bytes);
    } catch (IOException ex) {
      throw new IllegalStateException(ex);
    }
    game = new Game();
    setContentView(game);
  }
  protected void onPause() {
    super.onPause();
    game.pending = game.dir = -1;
    getPreferences(0).edit().putInt("id", game.id).putInt("x", game.x).putInt("y", game.y).apply();
  }
  class Game extends ConsoleView {
    final String[] names = {"Cidade de Pallet", "Casa • Térreo", "Meu quarto",
        "Laboratório do Prof. Carvalho", "Casa do rival"};
    final int[] widths = {24, 13, 12, 13, 13}, heights = {20, 10, 9, 14, 10};
    final int[] dx = {0, 0, -1, 1}, dy = {1, -1, 0, 0};
    final int[] walls = new int[480];
    Bitmap map, hero;
    final Paint detail = new Paint(Paint.ANTI_ALIAS_FLAG | Paint.FILTER_BITMAP_FLAG);
    final RectF area = new RectF();
    Bitmap trainer;
    final Rect[] poses = new Rect[9];
    final Rect pathTile = new Rect(621, 340, 701, 440);
    Bitmap town;
    boolean hd;
    Bitmap readArt(String name) throws IOException {
      try (InputStream in = getAssets().open("hd/" + name + ".png")) {
        Bitmap asset = BitmapFactory.decodeStream(in);
        if (asset == null) throw new IOException(name);
        return asset;
      }
    }
    void loadTown() {
      try {
        trainer = readArt("trainer");
        int[] cells = {0, 3, 6, 1, 2, 4, 5, 7, 8};
        for (int i = 0; i < cells.length; i++) {
          int column = cells[i] % 3, row = cells[i] / 3;
          int center = 220 + 405 * column - (row == 2 ? 5 : 0);
          int bottom = 346 + row * 418 + (column == 0 ? 0 : 8);
          poses[i] = new Rect(center - 120, bottom - 306, center + 120, bottom + 8);
        }
        town = readArt("pallet");
        hd = getPreferences(0).getBoolean("hd", true);
      } catch (IOException missing) {
        hd = false;
        town = null;
      }
    }
    void landscape(Canvas c) {
      // World units match the original map. Keep fractional camera positions.
      c.translate(-Math.max(0, Math.min(144, px - 112)), -Math.max(0, Math.min(160, py - 72)));
      area.set(0, 0, 384, 320);
      c.drawBitmap(town, null, area, detail);
      // Cover the concept's stationary trainer with the adjacent mint path.
      area.set(621 * 384f / 1374, 450 * 320f / 1145, 701 * 384f / 1374, 550 * 320f / 1145);
      c.drawBitmap(town, pathTile, area, detail);
      double phase = SystemClock.uptimeMillis() % 6000 * Math.PI / 3000;
      detail.setStrokeWidth(.54f);
      detail.setStrokeCap(Paint.Cap.ROUND);
      detail.setColor(0xa8ffffff);
      for (int i = 0; i < 18; i++) {
        float u = 116 + i * 17 % 50 + 2 * (float)Math.sin(phase + i);
        float v = 275 + i * 11 % 44 + (float)Math.cos(phase * 2 + i);
        c.drawLine(u, v, u + 3 + i % 5, v, detail);
      }
      for (int i = 0; i < 80; i++) {
        float u = 50 + i * 71 % 255, v = 274 + i * 29 % 46;
        if (u > 108 && u < 180) continue;
        float sway = (float)Math.sin(phase * 2 + u * .13 + v) * .75f;
        detail.setColor(0xb2379347);
        c.drawLine(u, v, u - .8f + sway, v - 2.3f, detail);
        detail.setColor(0xd5daff71);
        c.drawLine(u, v, u + .9f + sway, v - 3, detail);
      }
      c.translate(px + 8, py + 13);
      detail.setColor(0x55302431);
      c.drawOval(-8, -2.8f, 9, 3, detail);
      if (face == 3) c.scale(-1, 1);
      int pose = Math.min(face, 2);
      float lift = 0;
      if (lastX != x || lastY != y) {
        lift = (float)Math.sin(t * Math.PI);
        if (t > .12f && t < .88f) pose = 3 + pose * 2 + steps % 2;
      }
      area.set(-10, -25.5f - lift, 10, .67f - lift);
      detail.setColor(Color.WHITE);
      c.drawBitmap(trainer, poses[pose], area, detail);
    }
    Paint pen = new Paint(Paint.ANTI_ALIAS_FLAG);
    int pending = -1;
    int id, x, y, dir = -1, face = 0, steps;
    float px, py, t;
    int speed = 1;
    boolean stick, swap, large;
    long start = -500;
    int lastX, lastY;
    Game() {
      super(Main.this);
      loadTown();
      android.content.SharedPreferences prefs = getPreferences(0);
      android.content.SharedPreferences options = getSharedPreferences("Campaign", 0);
      stick = options.getBoolean("stick", false);
      swap = options.getBoolean("swap", false);
      large = options.getBoolean("large", false);
      enter(prefs.getInt("id", 0), prefs.getInt("x", 6), prefs.getInt("y", 8), 0);
    }
    void enter(int level, int px, int py, int facing) {
      id = level;
      x = lastX = px;
      y = lastY = py;
      face = facing;
      pending = dir = -1;
      int[] p = new int[384 * 320], s = new int[512 * 9];
      drawMap(id, p, s, walls);
      map = Bitmap.createBitmap(p, 384, 320, Bitmap.Config.ARGB_8888);
      hero = Bitmap.createBitmap(s, 16, 288, Bitmap.Config.ARGB_8888);
      start = SystemClock.uptimeMillis();
    }
    void move(int d) {
      face = d;
      int a = x + dx[d], b = y + dy[d];
      if (id == 0 && d == 1) {
        if (a == 6 && b == 7) {
          enter(1, 4, 7, 1);
          return;
        }
        if (a == 15 && b == 7) {
          enter(4, 4, 7, 1);
          return;
        }
        if (a == 16 && b == 13) {
          enter(3, 6, 11, 1);
          return;
        }
      }
      if (d == 0) {
        if ((id == 1 || id == 4) && b == 8 && a >= 4 && a <= 5) {
          enter(0, id == 1 ? 6 : 15, 8, 0);
          return;
        }
        if (id == 3 && b == 12 && a >= 5 && a <= 7) {
          enter(0, 16, 14, 0);
          return;
        }
      }
      if ((id == 1 || id == 2) && a == 10 && b == 2) {
        enter(3 - id, 10, 3, 0);
        return;
      }
      if (a < 0 || a >= widths[id] || b < 0 || b >= heights[id] || walls[b * 24 + a] != 0)
        return;
      lastX = x;
      lastY = y;
      x = a;
      y = b;
      steps++;
      start = SystemClock.uptimeMillis();
    }
    protected void onDraw(Canvas c) {
      long now = SystemClock.uptimeMillis();
      if ((dir >= 0 || pending >= 0) && now - start >= 155 / speed) {
        int d = pending >= 0 ? pending : dir;
        pending = -1;
        move(d);
      }
      t = Math.min(1, (SystemClock.uptimeMillis() - start) * speed / 155f);
      px = 16 * (lastX + (x - lastX) * t);
      py = 16 * (lastY + (y - lastY) * t);
      scale = Math.min(getHeight() / 360f, getWidth() / 600f);
      if (scale <= 0)
        return;
      vertical = (getHeight() - scale * 360) / 2;
      c.drawColor(Deck.BACK);
      c.translate(0, vertical);
      c.scale(scale, scale);
      deck.layout(getWidth() / scale, large, stick, swap);
      canvas = c;
      float width = deck.w - 2 * deck.side, h = width / 1.5f;
      screen(deck.side, 180 - h / 2, width, h);
      deck.controls(this, dir < 0 ? 0 : (dir == 0 ? 32 : dir == 1 ? 16 : dir == 2 ? 64 : 128));
      deck.pill(this, deck.cx, 44, speed + "×", false);
      deck.pill(this, deck.w - deck.cx, 44, "VOLTAR", false);
      type("A  •  Andar", deck.w - deck.cx, 289, 12, Deck.LIGHT);
      type("B  •  Voltar", deck.w - deck.cx, 311, 12, Deck.MUTED);
      if (town != null && id == 0) {
        deck.pill(this, deck.cx, 300, hd ? "HD" : "CLÁSSICO", hd);
        type("Trocar visual", deck.cx, 332, 10, Deck.MUTED);
      } else type("CLÁSSICO", deck.cx, 300, 11, Deck.MUTED);
      canvas = null;
      if (t < 1 || dir >= 0 || pending >= 0 || (hd && id == 0 && py > 184))
        postInvalidateOnAnimation();
    }
    public void screen(float left, float top, float width, float height) {
      Canvas c = canvas;
      c.save();
      c.clipRect(left, top, left + width, top + height);
      c.drawColor(0xff07101c);
      c.translate(left, top);
      c.scale(width / 240f, height / 160f);
      if (hd && id == 0) {
        landscape(c);
        c.restore();
        return;
      }
      c.translate(Math.round(112 - px), Math.round(72 - py));
      c.drawBitmap(map, null, new Rect(0, 0, 384, 320), null);
      c.translate(Math.round(px), Math.round(py) - 16);
      if (face == 3) {
        c.translate(16, 0);
        c.scale(-1, 1);
      }
      int f = Math.min(face, 2);
      if (t < .75f && lastX + lastY != x + y)
        f = 3 + 2 * f + (steps % 2);
      c.drawBitmap(hero, new Rect(0, f * 32, 16, f * 32 + 32), new Rect(0, 0, 16, 32), null);
      c.restore();
    }
    public boolean onTouchEvent(MotionEvent e) {
      if (scale <= 0)
        return true;
      dir = -1;
      int action = e.getActionMasked();
      if (action == MotionEvent.ACTION_DOWN && id == 0 && town != null
          && Math.abs(e.getX() / scale - deck.cx) < 54
          && Math.abs((e.getY() - vertical) / scale - 300) < 24) {
        hd = !hd;
        getPreferences(0).edit().putBoolean("hd", hd).apply();
        pending = -1;
      } else if (action == MotionEvent.ACTION_DOWN && (e.getY() - vertical) / scale < 75) {
        if (e.getX() < getWidth() / 2)
          speed = speed % 4 + 1;
        else
          finish();
      } else
        for (int i = 0; i < e.getPointerCount(); i++) {
          if (action == MotionEvent.ACTION_CANCEL || action == MotionEvent.ACTION_UP
              || (action == MotionEvent.ACTION_POINTER_UP && i == e.getActionIndex()))
            continue;
          int hit = deck.hit(e.getX(i) / scale, (e.getY(i) - vertical) / scale);
          if (hit == 1 && action == MotionEvent.ACTION_DOWN)
            finish();
          if (hit == 256 && dir < 0)
            dir = face;
          if (hit == 16 || hit == 32 || hit == 64 || hit == 128)
            dir = hit == 32 ? 0 : hit == 16 ? 1 : hit == 64 ? 2 : 3;
        }
      if (action == MotionEvent.ACTION_DOWN)
        pending = dir;
      invalidate();
      return true;
    }
  }
}
