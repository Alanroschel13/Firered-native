package br.firered;
import java.nio.file.*;
/** Importação de save: validação e troca da Flash no núcleo. Argumento: ROM. */
public class Save{
 static boolean reads(byte[] b){try{SaveFile.read(new java.io.ByteArrayInputStream(b));return true;}catch(java.io.IOException e){return false;}}
 public static void main(String[] a)throws Exception{
 byte[] rom=Files.readAllBytes(Paths.get(a[0])),blank=new byte[131072],other=new byte[131072],back=new byte[131072];java.util.Arrays.fill(blank,(byte)255);
 byte[] good=blank.clone();good[0x3ff8]=0x25;good[0x3ff9]=0x20;good[0x3ffa]=1;good[0x3ffb]=8;
 if(!reads(good)||!reads(java.util.Arrays.copyOf(good,131088))||reads(blank)||reads(rom)||reads(new byte[9])||reads(java.util.Arrays.copyOf(good,200000)))throw new AssertionError("validation");
 Campaign.boot(rom,new short[63*38400],blank);short[] v=new short[38400],s=new short[8192];
 for(int i=0;i<600;i++)Campaign.step(0,v,s,true);short[] first=v.clone();
 for(int i=0;i<900;i++)Campaign.step(i%12<5?256:0,v,s,true);
 new java.util.Random(5).nextBytes(other);if(!Campaign.replaceSave(other)||Campaign.replaceSave(new byte[9]))throw new AssertionError();
 Campaign.step(0,v,s,true);Campaign.backup(back);if(!java.util.Arrays.equals(other,back))throw new AssertionError("flash");
 Campaign.replaceSave(blank);for(int i=0;i<600;i++)Campaign.step(0,v,s,true);int d=0;for(int i=0;i<38400;i++)if(v[i]!=first[i])d++;
 if(d>0)throw new AssertionError("reset");System.out.println("replaceSave ok, diff after reset "+d);}}
