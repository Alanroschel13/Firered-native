package br.firered;
import android.app.Activity;
import android.os.*;
import android.graphics.*;
import android.view.*;
import java.io.*;

public class Main extends Activity {
 static {System.loadLibrary("firered");}
 static native void load(byte[] bytes);
 static native void drawMap(int id,int[] pixels,int[] hero,int[] walls);
 Game game;
 public void onCreate(Bundle b){
  super.onCreate(b);
  try(DataInputStream in=new DataInputStream(getAssets().open("game.gba"))){
   byte[] bytes=new byte[16777216];
   in.readFully(bytes);
   load(bytes);
  }catch(IOException ex){throw new IllegalStateException(ex);}
  game=new Game(); setContentView(game);
 }
 protected void onPause(){
  super.onPause();
  game.pending=game.dir=-1;
  getPreferences(0).edit().putInt("id",game.id).putInt("x",game.x).putInt("y",game.y).apply();
 }
 class Game extends View {
  final String[] names={"Cidade de Pallet","Casa • Térreo","Meu quarto","Laboratório do Prof. Carvalho","Casa do rival"};
  final int[] widths={24,13,12,13,13},heights={20,10,9,14,10};
  final int[] dx={0,0,-1,1},dy={1,-1,0,0};
  final int[] walls=new int[480];
  Bitmap map,hero;
  Paint pen=new Paint(Paint.ANTI_ALIAS_FLAG);
  int pending=-1; int id,x,y,dir=-1,face=0,steps;
  float unit,cy;
  long start=-500;
  int lastX,lastY;
  Game(){
   super(Main.this);
   android.content.SharedPreferences prefs=getPreferences(0);
   enter(prefs.getInt("id",0),prefs.getInt("x",6),prefs.getInt("y",8),0);
  }
  void enter(int level,int px,int py,int facing){
   id=level;x=lastX=px;y=lastY=py;face=facing;pending=dir=-1;
   int[] p=new int[384*320],s=new int[512*9];
   drawMap(id,p,s,walls);
   map=Bitmap.createBitmap(p,384,320,Bitmap.Config.ARGB_8888);
   hero=Bitmap.createBitmap(s,16,288,Bitmap.Config.ARGB_8888);
   start=SystemClock.uptimeMillis();
  }
  void move(int d){
   face=d;
   int a=x+dx[d],b=y+dy[d];
   if(id==0&&d==1){
    if(a==6&&b==7){enter(1,4,7,1);return;}
    if(a==15&&b==7){enter(4,4,7,1);return;}
    if(a==16&&b==13){enter(3,6,11,1);return;}
   }
   if(d==0){
    if((id==1||id==4)&&b==8&&a>=4&&a<=5){enter(0,id==1?6:15,8,0);return;}
    if(id==3&&b==12&&a>=5&&a<=7){enter(0,16,14,0);return;}
   }
   if((id==1||id==2)&&a==10&&b==2){enter(3-id,10,3,0);return;}
   if(a<0||a>=widths[id]||b<0||b>=heights[id]||walls[b*24+a]!=0)return;
   lastX=x;lastY=y;x=a;y=b;steps++;start=SystemClock.uptimeMillis();
  }
  void label(Canvas c,String text,float x,float y,float size,int color){
   pen.setColor(color);pen.setTextSize(size);pen.setTextAlign(Paint.Align.CENTER);
   c.drawText(text,x,y+size*.34f,pen);
  }
  protected void onDraw(Canvas c){
   long now=SystemClock.uptimeMillis();
   if((dir>=0||pending>=0)&&now-start>=155){int d=pending>=0?pending:dir;pending=-1;move(d);}
   float t=Math.min(1,(SystemClock.uptimeMillis()-start)/155f);
   float px=16*(lastX+(x-lastX)*t),py=16*(lastY+(y-lastY)*t);
   int W=getWidth(),H=getHeight();
   unit=Math.min(W/360f,H/540f);
   cy=H/unit-135;
   c.drawColor(0xff101c2d);
   c.scale(unit,unit);
   c.translate((W/unit-360)/2,0);
   float top=(cy-240)/2;
   pen.setTypeface(Typeface.DEFAULT_BOLD);
   label(c,names[id],180,top-25,18,0xfffaf1d5);
   c.save();
   c.clipRect(0,top,360,top+240);
   c.drawColor(0xff07101c);
   c.translate(0,top); c.scale(1.5f,1.5f);
   c.translate(Math.round(112-px),Math.round(72-py));
   c.drawBitmap(map,null,new Rect(0,0,384,320),null);
   c.translate(Math.round(px),Math.round(py)-16);
   if(face==3){c.translate(16,0);c.scale(-1,1);}
   int f=Math.min(face,2);
   if(t<.75f&&lastX+lastY!=x+y)f=3+2*f+(steps%2);
   c.drawBitmap(hero,new Rect(0,f*32,16,f*32+32),new Rect(0,0,16,32),null);
   c.restore();
   for(int i=0;i<4;i++){
    float a=115+dx[i]*57,b=cy+dy[i]*57;
    pen.setColor(dir==i?0xff79dfbc:0xff354963);
    c.drawRoundRect(a-27,b-27,a+27,b+27,11,11,pen);
    label(c,"▼▲◀▶".substring(i,i+1),a,b,21,0xfff7f5e8);
   }
   pen.setColor(0xfff16b55);c.drawCircle(278,cy,37,pen);
   label(c,"A",278,cy,24,Color.WHITE);
   label(c,"Seguir",278,cy+56,13,0xffc7d8e8);
   if(t<1||dir>=0||pending>=0)postInvalidateOnAnimation();
  }
  public boolean onTouchEvent(MotionEvent e){
   dir=-1;
   for(int i=0;i<e.getPointerCount();i++){
    int action=e.getActionMasked();
    if(action==MotionEvent.ACTION_CANCEL||action==MotionEvent.ACTION_UP||
      (action==MotionEvent.ACTION_POINTER_UP&&i==e.getActionIndex()))continue;
    float a=(e.getX(i)-getWidth()/2f)/unit+65,b=e.getY(i)/unit-cy;
    if(a>110&&Math.abs(b)<75){dir=face;continue;}
    if(Math.abs(a)<100&&Math.abs(b)<100&&Math.max(Math.abs(a),Math.abs(b))>15)
     dir=Math.abs(a)>Math.abs(b)?(a<0?2:3):(b<0?1:0);
   }
   if(e.getActionMasked()==MotionEvent.ACTION_DOWN)pending=dir;
   invalidate();return true;
  }
 }
}
