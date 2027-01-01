package br.firered;
import android.app.Activity;
import android.os.Bundle;
import android.view.*;
import android.widget.*;
import android.graphics.drawable.GradientDrawable;
import java.io.*;

public class Main extends Activity {
    static {System.loadLibrary("firered");}
    private native String dialog(byte[] rom);
    int page;
    String[] pages;
    TextView body, status;
    Button next;
    int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    TextView label(LinearLayout box,int size,int color){
        TextView t=new TextView(this);
        t.setTextSize(size); t.setTextColor(color);
        t.setPadding(0,dp(18),0,dp(18));
        box.addView(t,-1,-2);
        return t;
    }
    void showPage(){
        body.setText(pages[page]);
        status.setText("DIÁLOGO   /   "+(page+1)+" DE "+pages.length);
        next.setText(page+1==pages.length?"Repetir":"Avançar   ▸");
    }
    protected void onSaveInstanceState(Bundle b){super.onSaveInstanceState(b);b.putInt("page",page);}
    public void onCreate(Bundle b){
        super.onCreate(b);
        page=b==null?0:b.getInt("page");
        ScrollView scroll=new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(0xff12223b);
        LinearLayout box=new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER_VERTICAL);
        box.setPadding(dp(24),dp(48),dp(24),dp(48));
        scroll.addView(box);
        label(box,28,0xffffd492).setText("FireRed   /   PT-BR");
        status=label(box,14,0xffaff0df);
        status.setText("Lendo ROM…");
        body=label(box,22,0xff152941);
        GradientDrawable card=new GradientDrawable();
        card.setColor(0xfffff9ec);card.setStroke(dp(4),0xff59c8b3);card.setCornerRadius(dp(14));
        body.setBackground(card);
        body.setPadding(dp(20),dp(24),dp(20),dp(24));
        body.setMinHeight(dp(132));
        next=new Button(this);
        next.setEnabled(false);
        next.setOnClickListener(v->{page=(page+1)%pages.length; showPage();});
        box.addView(next,-1,dp(64));
        setContentView(scroll);
        new Thread(()->{
            try(DataInputStream in=new DataInputStream(getAssets().open("game.gba"))){
                byte[] rom=new byte[16777216];
                in.readFully(rom);
                String text=dialog(rom);
                if(text==null || in.read()!=-1) throw new IOException();
                runOnUiThread(()->{pages=text.split("\f");showPage();next.setEnabled(true);});
            }catch(IOException e){runOnUiThread(()->status.setText("Erro ao ler o diálogo da ROM."));}
        }).start();
    }
}
