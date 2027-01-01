package br.firered;
import android.content.Context;
import android.graphics.*;
import android.view.View;
abstract class ConsoleView extends View implements Deck.Ink {
  ConsoleView(Context ctx) {
    super(ctx);
  }
  Paint p = new Paint(Paint.ANTI_ALIAS_FLAG);
  final Deck deck = new Deck();
  Canvas canvas;
  float scale, vertical;
  public void box(float x, float y, float w, float h, float r, int color) {
    p.setColor(color);
    canvas.drawRoundRect(x, y, x + w, y + h, r, r, p);
  }
  public void line(float a, float b, float x, float y, float stroke, int color) {
    p.setStrokeWidth(stroke);
    p.setStrokeCap(Paint.Cap.ROUND);
    p.setColor(color);
    canvas.drawLine(a, b, x, y, p);
  }
  public void type(String label, float x, float y, float size, int color) {
    p.setTextAlign(Paint.Align.CENTER);
    p.setColor(color);
    p.setTextSize(size);
    p.setTypeface(Typeface.DEFAULT_BOLD);
    canvas.drawText(label, x, y - (p.ascent() + p.descent()) * .5f, p);
  }
}
