package br.firered;

// All distances use a 360-unit landscape height. Screen and touch geometry are shared.
final class Deck {
  interface Ink {
    void box(float x, float y, float w, float h, float radius, int color);
    void line(float a, float b, float x, float y, float width, int color);
    void type(String s, float x, float y, float size, int color);
    void screen(float x, float y, float width, float height);
  }
  static final int SPEED = -1, MENU = -2, SAVE = -3, LOAD = -4;
  static final int BACK = 0xff100e22, PANEL = 0xff201d38, RIM = 0xff3a3556, LIGHT = 0xfffaf2e5,
                   GOLD = 0xffffbc50, RED = 0xffff5b4d, SHADOW = 0xff090819, MUTED = 0xffc4bfda;
  float w, side, cx, cy, zoom;
  boolean stick, swap;
  void layout(float width, boolean large, boolean joystick, boolean invert) {
    w = width;
    stick = joystick;
    swap = invert;
    side = Math.min(
        width * .26f, Math.max((width - 501) / 2, Math.min(large ? 181 : 163, width * .215f)));
    side = Math.max(side, (width - 501) / 2);
    cx = Math.max(70, Math.min(side / 2, 128));
    cy = 181;
    zoom = Math.min(large ? 1.12f : 1f, (side - 10) / 140f);
  }
  // Keep each finger in its original control group until pointer-up.
  private final int[] captured = new int[32];
  void release() { java.util.Arrays.fill(captured, 0); }
  int touch(int id, float x, float y, boolean start) {
    if (id < 0 || id >= captured.length) return 0;
    if (start) {
      int key = hit(x, y);
      boolean onPad = (x < w/2) != swap && Math.abs(x - (swap ? w-cx : cx)) <= 75*zoom
          && Math.abs(y-cy) <= 78*zoom;
      captured[id] = onPad || (key > 0 && (key & 240) != 0) ? 240 : key;
      return key;
    }
    int first = captured[id];
    if (first == 240) return direction(x, y);
    int now = hit(x, y);
    if (first == 1 || first == 256) return now == 1 || now == 256 ? now : 0;
    return first > 0 && now == first ? first : 0;
  }
  private int direction(float x,float y) {
    float dx = x - (swap ? w-cx : cx), dy = y-cy;
    if (dx*dx + dy*dy < 121*zoom*zoom || Math.abs(dx) > 115*zoom) return 0;
    return Math.abs(dx)>Math.abs(dy) ? dx>0 ? 128 : 64 : dy>0 ? 32 : 16;
  }
  int hit(float x, float y) {
    boolean left = x < w/2;
    float off = x - (left ? cx : w-cx);
    if (Math.abs(off) <= 59 && y >= 11 && y <= 49) return left ? SPEED : MENU;
    if (Math.abs(off) <= 59 && y >= 312 && y <= 348) return left ? SAVE : LOAD;
    if (Math.abs(off) <= 46 && y >= 59 && y <= 93) return left ? 1024 : 2048;
    if (left != swap) {
      if (Math.abs(off) <= 76*zoom && y >= 102 && y <= 294) return direction(x,y);
      return 0;
    }
    if (y >= 262 && y <= 298) {
      if (Math.abs(off + 32) <= 29) return 4;
      if (Math.abs(off - 32) <= 29) return 8;
      return 0;
    }
    float dx=off/zoom, dy=(y-cy)/zoom;
    if (Math.abs(dx)>76 || dy < -72 || dy>70) return 0;
    return dx*35-dy*24>=0 ? 256 : 1;
  }
  void circle(Ink p, float x, float y, float r, int tint) {
    p.box(x - r, y - r, 2 * r, 2 * r, r, tint);
  }
  void button(
      Ink p, float x, float y, float radius, String label, int tint, int base, boolean down) {
    circle(p, x, y, radius + 4, SHADOW);
    circle(p, x, y, radius + 2, RIM);
    circle(p, x, y + 1, radius, base);
    float d = down ? 1 : -3;
    circle(p, x, y + d, radius - 1, down ? LIGHT : tint);
    p.type(label, x, y + d, 22, down || tint == GOLD ? BACK : LIGHT);
  }
  void pill(Ink p, float x, float y, String label, boolean down) {
    p.box(x - 47, y - 17, 94, 35, 13, SHADOW);
    p.box(x - 46, y - 18, 92, 33, 12, RIM);
    p.box(x - 45, y - 17, 90, 30, 11, down ? GOLD : PANEL);
    p.type(label, x, y - 2, 12, down ? BACK : LIGHT);
  }
  void draw(Ink p, int mask, int speed) {
    p.box(0, 0, w, 360, 0, BACK);
    float width = w - 2 * side, h = width / 1.5f, top = 180 - h / 2;
    p.box(side - 6, top - 6, width + 12, h + 12, 8, RIM);
    p.box(side - 5, top - 5, width + 10, h + 10, 7, SHADOW);
    p.screen(side, top, width, h);
    for (int i = 0; i < 2; i++) {
      float x = i == 0 ? cx : w - cx;
      pill(p, x, 77, i == 0 ? "L  ·  FLASH" : "R", (mask & (1024 << i)) != 0);
      float keyX = (swap ? cx : w-cx) + (i==0 ? -32 : 32);
      boolean held = (mask & (4 << i)) != 0;
      p.box(keyX-29,262,58,36,11,RIM);
      p.box(keyX-28,263,56,33,10,held ? GOLD : PANEL);
      p.type(i==0 ? "SELECT" : "START",keyX,280,10,held ? BACK : LIGHT);
      p.box(x - 59, 11, 118, 38, 14, i == 0 && speed > 1 ? 0xff512b36 : PANEL);
      p.box(x - 59, 312, 118, 36, 13, PANEL);
      float u = x - 41;
      if (i == 0) {
        for (int j = 0; j < 2; j++) {
          p.line(u + 8 * j, 25, u + 5 + 8 * j, 30, 2.5f, GOLD);
          p.line(u + 5 + 8 * j, 30, u + 8 * j, 35, 2.5f, GOLD);
        }
        p.type(speed + "×", x - 3, 30, 17, GOLD);
        for (int j = 0; j < 4; j++)
          p.box(x + 17 + 6 * j, 35 - 3 * j, 4, 4 + 3 * j, 1, j < speed ? GOLD : RIM);
      } else {
        for (int j = -1; j <= 1; j++) p.line(x - 34, 30 + j * 5, x - 20, 30 + j * 5, 2, LIGHT);
        p.type("MENU", x + 12, 30, 13, LIGHT);
      }
      float sign = i == 0 ? 1 : -1, yy = 329 + sign * 4;
      p.line(u + 4, 329 - sign * 6, u + 4, yy, 2, GOLD);
      p.line(u, yy - sign * 4, u + 4, yy, 2, GOLD);
      p.line(u + 8, yy - sign * 4, u + 4, yy, 2, GOLD);
      p.line(u - 2, 337, u + 10, 337, 2, GOLD);
      p.type(i == 0 ? "SALVAR" : "CARREGAR", x + 10, 330, 11.5f, LIGHT);
    }
    controls(p, mask);
  }
  void controls(Ink p, int mask) {
    float left = swap ? w - cx : cx, right = w - left, z = zoom;
    circle(p, left, cy, 68 * z, SHADOW);
    circle(p, left, cy, 65 * z, RIM);
    circle(p, left, cy, 64 * z, PANEL);
    float xx = ((mask & 128) != 0    ? 1
                  : (mask & 64) != 0 ? -1
                                     : 0),
          yy = ((mask & 32) != 0     ? 1
                  : (mask & 16) != 0 ? -1
                                     : 0);
    if (stick) {
      circle(p, left, cy, 53 * z, SHADOW);
      float sx = left + xx * 24 * z, sy = cy + yy * 24 * z;
      circle(p, sx, sy, 34 * z, GOLD);
      circle(p, sx, sy, 32 * z, RIM);
      circle(p, sx, sy, 27 * z, PANEL);
    } else {
      for (int j = 0; j < 2; j++) {
        int shade = j == 0 ? SHADOW : 0xff484360;
        float base = cy + (j == 0 ? 4 : -1);
        p.box(left - 60 * z, base - 21 * z, 120 * z, 42 * z, 8 * z, shade);
        p.box(left - 21 * z, base - 60 * z, 42 * z, 120 * z, 8 * z, shade);
      }
      circle(p, left, cy - 1, 12 * z, PANEL);
      for (int j = 0; j < 4; j++) {
        int dx = j == 2 ? -1 : j == 3 ? 1 : 0, dy = j == 0 ? -1 : j == 1 ? 1 : 0;
        boolean on = (mask & (16 << j)) != 0;
        if (on)
          circle(p, left + dx * 41 * z, cy + dy * 41 * z, 17 * z, RED);
        for (int k = -1; k < 2; k += 2)
          p.line(left + dx * 47 * z, cy + dy * 47 * z, left + (dx * 39 + dy * k * 7) * z,
              cy + (dy * 39 + dx * k * 7) * z, 3 * z, on ? LIGHT : MUTED);
      }
    }
    button(p, right - 35 * z, cy + 24 * z, 32 * z, "B", GOLD, 0xffa15a24, (mask & 1) != 0);
    button(p, right + 35 * z, cy - 24 * z, 32 * z, "A", RED, 0xffa52a36, (mask & 256) != 0);
  }
}
