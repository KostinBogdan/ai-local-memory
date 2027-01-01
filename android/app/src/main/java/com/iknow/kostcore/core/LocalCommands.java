package com.iknow.kostcore.core;
import java.util.Locale;
/** Strict, offline text command parser. No microphone, speech recognition or shell. */
public final class LocalCommands {
    public enum Kind { FIND, BRIEF, CAPTURE, STOP, REPEAT, UNKNOWN }
    public static final class Parsed {
        public final Kind kind;public final String query;Parsed(Kind k,String q){kind=k;query=q;}
    }
    public static Parsed parse(String value){
        String s=value==null?"":value.trim().toLowerCase(Locale.ROOT).replaceAll("\\s+"," ");
        if(s.startsWith("найти ")||s.startsWith("найди ")||s.startsWith("find ")){
            String q=s.substring(s.indexOf(' ')+1).trim();
            return new Parsed(q.isEmpty()?Kind.UNKNOWN:Kind.FIND,q);
        }
        if(s.equals("прочитать кратко")||s.equals("кратко")||s.equals("read briefly"))return new Parsed(Kind.BRIEF,"");
        if(s.equals("сделать снимок")||s.equals("снимок")||s.equals("capture"))return new Parsed(Kind.CAPTURE,"");
        if(s.equals("остановить")||s.equals("стоп")||s.equals("stop"))return new Parsed(Kind.STOP,"");
        if(s.equals("повторить")||s.equals("repeat"))return new Parsed(Kind.REPEAT,"");
        return new Parsed(Kind.UNKNOWN,"");
    }
}
