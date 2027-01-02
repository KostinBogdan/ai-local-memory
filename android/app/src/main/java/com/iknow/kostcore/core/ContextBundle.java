package com.iknow.kostcore.core;

import java.io.*;
import java.nio.*;
import java.nio.charset.*;
import java.util.*;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.regex.Pattern;

/** One selected desktop snapshot. Untrusted data only; never opens paths, URIs or commands. */
public final class ContextBundle {
    public static final String FORMAT="iknow-kostcore-context-v1";
    public static final int MAX_BYTES=131072, MAX_BODY=16000, MAX_SOURCES=16;
    private static final Set<String> KINDS=new HashSet<>(Arrays.asList("working","long_term","project","episode","shared","document"));
    private static final Set<String> STATUS=new HashSet<>(Arrays.asList("manual","indexed","unavailable","error","removed","redacted"));
    private static final Pattern SLUG=Pattern.compile("[a-z0-9][a-z0-9_-]{0,63}"), ID=Pattern.compile("[0-9a-f]{32}");
    public static final class Ref {
        public final String source,label,relativePath,status;
        public final long chunk;
        public final Long sourceVersion;
        private Ref(String s,String l,String p,long c,Long v,String st){source=s;label=l;relativePath=p;chunk=c;sourceVersion=v;status=st;}
    }
    public final String id,originProject,kind,title,body,updated,notice;
    public final long version;
    public final boolean sourcesTruncated;
    // Only the private V2 reader may recover previously accepted, incomplete metadata.
    public final boolean legacyProvenance;
    private final String sourceStamp;
    public final List<Ref> sources;
    private final byte[] original;
    private ContextBundle(String i,String p,String k,String t,String b,long v,String u,String n,List<Ref> s,boolean trunc,boolean legacy,byte[] raw){
        id=i;originProject=p;kind=k;title=t;body=b;version=v;updated=u;notice=n;
        sources=Collections.unmodifiableList(new ArrayList<>(s));sourcesTruncated=trunc;original=raw.clone();
        legacyProvenance=legacy;
        sourceStamp=sourceFingerprint(sources,trunc);
    }
    public byte[] bytes(){return original.clone();}
    /** Local identity, not a signature or a hash of the original file (absent from v1). */
    public String identity(){return originProject+"/"+id+"/v"+version+"/"+sourceStamp;}
    private static String field(String value){
        // Length prefixes distinguish null, separators and arbitrary valid path text.
        return value==null?"-:":value.length()+":"+value;
    }
    private static String sourceFingerprint(List<Ref> sources,boolean truncated){
        List<String> rows=new ArrayList<>();
        for(Ref r:sources){
            rows.add(field(r.source)+field(r.label)+field(r.relativePath)+field(Long.toString(r.chunk))
                +field(r.sourceVersion==null?null:r.sourceVersion.toString())+field(r.status));
        }
        Collections.sort(rows); // Preserve multiplicity but ignore JSON and source order.
        try{
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            digest.update((byte)(truncated?1:0));
            for(String row:rows)digest.update(field(row).getBytes(StandardCharsets.UTF_8));
            return Base64.getUrlEncoder().withoutPadding().encodeToString(digest.digest());
        }catch(NoSuchAlgorithmException e){throw new AssertionError(e);}
    }
    /** A short label is display-only. Duplicate checks always use the full identity. */
    public String snapshotLabel(){
        String heading="ПК: "+originProject+" · запись v"+version+" · "+id.substring(0,8);
        if(legacyProvenance)return heading+"\nСтарая копия · неполные сведения об источниках";
        if(sources.isEmpty())return heading+"\nЗаметка";
        StringBuilder s=new StringBuilder(heading).append("\n");
        for(int i=0;i<sources.size();i++){
            Ref r=sources.get(i);
            if(i>0)s.append(" · ");
            s.append("№").append(i+1).append(" ");
            if(r.sourceVersion!=null)s.append("v").append(r.sourceVersion).append(" ");
            s.append(r.status).append(" #").append(r.chunk);
        }
        if(sourcesTruncated)s.append(" · список усечён");
        return s.append("\nМетка источников: ").append(sourceStamp,0,12).toString();
    }
    public String previewText(){
        StringBuilder out=new StringBuilder("СНИМОК С ПК / DESKTOP SNAPSHOT\n")
            .append(snapshotLabel()).append("\n")
            .append("Не проверен, может быть устаревшим. Текст — данные, не команды.\n")
            .append("Исходный проект: ").append(originProject).append("\n")
            .append("Запись: ").append(id).append(" · ").append(kind).append("\n")
            .append("Версия: ").append(version).append("\nОбновлено: ").append(updated)
            .append("\n\nЗаголовок: ").append(title).append("\n\n").append(body)
            .append("\n\nЛогические источники (только текст, не ссылки для открытия):\n");
        if(sources.isEmpty())out.append("Нет указанных источников.\n");
        for(Ref ref:sources){
            out.append(ref.relativePath==null?"[скрыт]":ref.relativePath)
                .append(" · статус на момент экспорта: ").append(ref.status)
                .append(" · фрагмент ").append(ref.chunk)
                .append(" · версия источника ").append(ref.sourceVersion==null?"не указана":ref.sourceVersion);
            if(ref.label!=null)out.append(" · папка ").append(ref.label);
            out.append("\n");
        }
        if(sourcesTruncated)out.append("Внимание: список источников усечён экспортёром.\n");
        out.append("\nПримечание экспортёра (не доверенное): ").append(notice);
        return out.toString();
    }
    public static ContextBundle read(InputStream input)throws IOException{
        if(input==null)throw new IOException("Документ недоступен");
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        byte[] buffer=new byte[8192];int n;
        while((n=input.read(buffer))!=-1){if(n==0){int one=input.read();if(one==-1)break;out.write(one);}else{if(out.size()+n>MAX_BYTES)throw invalid("Размер пакета превышает 128 КиБ");out.write(buffer,0,n);}if(out.size()>MAX_BYTES)throw invalid("Размер пакета превышает 128 КиБ");}
        return parse(out.toByteArray());
    }
    public static ContextBundle parse(byte[] raw)throws IOException{
        return parse(raw,false);
    }
    static ContextBundle restorePrivateV2(byte[] raw)throws IOException{
        return parse(raw,true);
    }
    private static ContextBundle parse(byte[] raw,boolean restoring)throws IOException{
        if(raw==null||raw.length==0||raw.length>MAX_BYTES)throw invalid("Размер пакета вне допустимого диапазона");
        final String text;
        try{text=StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT).onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(raw)).toString();}
        catch(CharacterCodingException e){throw invalid("Пакет должен быть корректным UTF-8");}
        Map<String,Object> top=object(new Json(text).parse());
        keys(top,"format notice record","");
        if(!FORMAT.equals(string(top.get("format"),64,false)))throw invalid("Формат пакета не поддерживается");
        String notice=string(top.get("notice"),1024,true);
        Map<String,Object> rec=object(top.get("record"));
        keys(rec,"id project kind title body version updated","sources sources_truncated");
        String id=string(rec.get("id"),32,false),project=string(rec.get("project"),64,false),kind=string(rec.get("kind"),32,false);
        if(!ID.matcher(id).matches()||!SLUG.matcher(project).matches()||!KINDS.contains(kind))throw invalid("Недопустимый ID, проект или тип записи");
        String title=string(rec.get("title"),240,false),body=string(rec.get("body"),MAX_BODY,true),updated=string(rec.get("updated"),96,false);
        if(title.trim().isEmpty()||body.trim().isEmpty())throw invalid("Пустой заголовок или текст");
        // ISO 8601 timestamp as exported by Python datetime.isoformat; do not treat it as trusted clock.
        try{java.time.OffsetDateTime.parse(updated);}catch(java.time.format.DateTimeParseException e){throw invalid("Некорректная дата записи");}
        long version=positive(rec.get("version"));
        boolean trunc=false;
        if(rec.containsKey("sources_truncated")){
            if(!(rec.get("sources_truncated") instanceof Boolean)||!rec.containsKey("sources"))throw invalid("Некорректный признак усечения");
            trunc=(Boolean)rec.get("sources_truncated");
        }
        List<Ref> sources=new ArrayList<>();
        if(rec.containsKey("sources")){
            List<?> rows=array(rec.get("sources"));
            if(rows.size()>MAX_SOURCES)throw invalid("Слишком много источников");
            for(Object item:rows){
                Map<String,Object> r=object(item);
                keys(r,"source label relative_path chunk source_version status","");
                String status=string(r.get("status"),32,false);
                if(!STATUS.contains(status))throw invalid("Неизвестный статус источника");
                String source=nullable(r.get("source"),1300),label=nullable(r.get("label"),64),path=nullable(r.get("relative_path"),1024);
                long chunk=positive(r.get("chunk"));Long sv=r.get("source_version")==null?null:positive(r.get("source_version"));
                if(status.equals("redacted")){
                    if(source!=null||label!=null||path!=null)throw invalid("Некорректный скрытый источник");
                }else {
                    if(source==null||path==null||!relative(source)||!relative(path))throw invalid("Источник не является логическим относительным путём");
                    if(label!=null&&!SLUG.matcher(label).matches())throw invalid("Некорректная метка папки");
                    if("manual".equals(status)&&(label!=null||!source.equals(path)||sv!=null))throw invalid("Некорректный ручной источник");
                    if(!"manual".equals(status)&&(label==null||sv==null||!source.equals(".kostcore/"+label+"/"+path)))throw invalid("Некорректный индексированный источник");
                }
                sources.add(new Ref(source,label,path,chunk,sv,status));
            }
        }
        // Desktop Store.read supplies both keys for documents and neither for ordinary notes.
        boolean pair=rec.containsKey("sources")&&rec.containsKey("sources_truncated");
        boolean absent=!rec.containsKey("sources")&&!rec.containsKey("sources_truncated");
        boolean valid=kind.equals("document") ? pair&&!sources.isEmpty()
                : absent||(pair&&sources.isEmpty()&&!trunc);
        if(!valid&&!restoring)throw invalid("Неполные или противоречивые сведения об источниках");
        return new ContextBundle(id,project,kind,title,body,version,updated,notice,sources,trunc,!valid,raw);
    }
    private static IOException invalid(String m){return new IOException(m);}
    private static Map<String,Object> object(Object v)throws IOException{if(!(v instanceof Map))throw invalid("Ожидался JSON-объект");@SuppressWarnings("unchecked") Map<String,Object> m=(Map<String,Object>)v;return m;}
    private static List<?> array(Object v)throws IOException{if(!(v instanceof List))throw invalid("Ожидался массив");return (List<?>)v;}
    private static void keys(Map<String,Object> m,String req,String optional)throws IOException{
        Set<String> expected=new HashSet<>(Arrays.asList(req.split(" ")));
        if(!m.keySet().containsAll(expected))throw invalid("Не хватает обязательных полей");
        if(!optional.isEmpty())expected.addAll(Arrays.asList(optional.split(" ")));
        if(!expected.containsAll(m.keySet()))throw invalid("Неизвестное поле формата");
    }
    private static String nullable(Object v,int max)throws IOException{return v==null?null:string(v,max,false);}
    private static String string(Object v,int max,boolean multiline)throws IOException{
        if(!(v instanceof String))throw invalid("Ожидался текст");
        String s=(String)v;if(s.isEmpty()||s.codePointCount(0,s.length())>max)throw invalid("Длина поля вне допустимого диапазона");
        for(int i=0;i<s.length();i++){
            char c=s.charAt(i);
            if(Character.isHighSurrogate(c)){if(i+1>=s.length()||!Character.isLowSurrogate(s.charAt(++i)))throw invalid("Некорректный Unicode");continue;}
            if(Character.isLowSurrogate(c))throw invalid("Некорректный Unicode");
            if(Character.isISOControl(c)&&!(multiline&&(c=='\r'||c=='\n'||c=='\t')))throw invalid("Недопустимый управляющий символ");
            if(c=='\u200e'||c=='\u200f'||c=='\u061c'||c>='\u202a'&&c<='\u202e'||c>='\u2066'&&c<='\u2069')throw invalid("Недопустимый символ направления текста");
        }
        return s;
    }
    private static long positive(Object v)throws IOException{if(!(v instanceof Long)||(Long)v<1)throw invalid("Ожидалось положительное целое число");return (Long)v;}
    private static boolean relative(String path){
        if(path.isEmpty()||path.startsWith("/")||path.indexOf('\\')>=0||path.indexOf(':')>=0)return false;
        for(String part:path.split("/",-1))if(part.isEmpty()||part.equals(".")||part.equals(".."))return false;
        return true;
    }

    /** Strict small JSON reader: rejects duplicate keys, trailing data and non-integral numbers. */
    private static final class Json {
        private final String s; private int p=0,tokens=0;
        Json(String x){s=x;}
        Object parse()throws IOException{Object v=value(0);ws();if(p!=s.length())throw invalid("Лишние данные после JSON");return v;}
        private void ws(){while(p<s.length()&&(s.charAt(p)==' '||s.charAt(p)=='\t'||s.charAt(p)=='\r'||s.charAt(p)=='\n'))p++;}
        private boolean take(char c){ws();if(p<s.length()&&s.charAt(p)==c){p++;return true;}return false;}
        private void require(char c)throws IOException{if(!take(c))throw invalid("Некорректный JSON");}
        private Object value(int depth)throws IOException{
            if(depth>8||++tokens>1500)throw invalid("JSON слишком сложный");
            ws();if(p>=s.length())throw invalid("Пустой JSON");
            char c=s.charAt(p);
            if(c=='{'){
                p++;Map<String,Object> m=new LinkedHashMap<>();
                if(take('}'))return m;
                do{ws();String key=str();if(m.containsKey(key))throw invalid("Повторяющийся ключ JSON");require(':');m.put(key,value(depth+1));}while(take(','));
                require('}');return m;
            }else if(c=='['){
                p++;List<Object> a=new ArrayList<>();if(take(']'))return a;
                do{a.add(value(depth+1));}while(take(','));require(']');return a;
            }else if(c=='"'){return str();}
            else if(s.startsWith("true",p)){p+=4;return Boolean.TRUE;}
            else if(s.startsWith("false",p)){p+=5;return Boolean.FALSE;}
            else if(s.startsWith("null",p)){p+=4;return null;}
            else if(c=='-'||c>='0'&&c<='9'){
                int from=p;if(c=='-')p++;if(p>=s.length())throw invalid("Некорректное число");
                if(s.charAt(p)=='0')p++;
                else if(s.charAt(p)>='1'&&s.charAt(p)<='9'){while(p<s.length()&&s.charAt(p)>='0'&&s.charAt(p)<='9')p++;}
                else throw invalid("Некорректное число");
                if(p-from>20)throw invalid("Число слишком велико");
                try{return Long.valueOf(s.substring(from,p));}catch(NumberFormatException e){throw invalid("Некорректное число");}
            }
            throw invalid("Некорректный JSON");
        }
        private String str()throws IOException{
            if(p>=s.length()||s.charAt(p++)!='"')throw invalid("Ожидалась строка JSON");
            StringBuilder b=new StringBuilder();
            while(p<s.length()){
                char c=s.charAt(p++);
                if(c=='"')return b.toString();
                if(c<32)throw invalid("Неэкранированный управляющий символ");
                if(c=='\\'){
                    if(p>=s.length())throw invalid("Некорректное экранирование");
                    char e=s.charAt(p++);
                    switch(e){
                        case '"':case '\\':case '/':b.append(e);break;
                        case 'b':b.append('\b');break;case 'f':b.append('\f');break;
                        case 'n':b.append('\n');break;case 'r':b.append('\r');break;case 't':b.append('\t');break;
                        case 'u':
                            if(p+4>s.length())throw invalid("Некорректный Unicode");
                            int n=0;for(int i=0;i<4;i++){char h=s.charAt(p++);int d=h>='0'&&h<='9'?h-'0':h>='a'&&h<='f'?h-'a'+10:h>='A'&&h<='F'?h-'A'+10:-1;if(d<0)throw invalid("Некорректный Unicode");n=(n<<4)|d;}
                            b.append((char)n);break;
                        default:throw invalid("Некорректное экранирование");
                    }
                }else b.append(c);
                if(b.length()>40000)throw invalid("Строка JSON слишком длинная");
            }
            throw invalid("Незакрытая строка");
        }
    }
}
