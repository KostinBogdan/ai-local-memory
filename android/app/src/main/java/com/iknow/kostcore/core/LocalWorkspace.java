package com.iknow.kostcore.core;

import java.io.*;
import java.util.*;

/** Portable, dependency-free state machine. Holds text, synthetic context and attachment metadata only. */
public final class LocalWorkspace {
    public static final int MAX_TEXT = 3000, MAX_ATTACH = 5, MAX_QUEUE = 20, MAX_IMPORTS = 5;
    private static final int MAGIC_V1 = 0x4B435231, MAGIC_V2 = 0x4B435232, MAX_STATE_BYTES = 2_000_000;
    public enum Project { MAYAK("Маяк"), ATLAS("Атлас"); public final String title; Project(String t){title=t;} }
    public enum Origin { PICKER, PHONE_THUMBNAIL, SIMULATOR }
    public static final class Attachment {
        public final long id, bytes;
        public final String name, mime;
        public final Origin origin;
        Attachment(long i,String n,String m,long b,Origin o) {id=i;name=n;mime=m;bytes=b;origin=o;}
        public String description() {return name+" · "+mime+" · "+(bytes<0?"размер неизвестен":bytes+" Б")+" · только метаданные";}
    }
    public static final class Source {
        public final String id,title,link,excerpt;
        Source(String i,String t,String l,String e){id=i;title=t;link=l;excerpt=e;}
    }
    public static final class Draft {
        private long revision=0;
        private String text="";
        private boolean linksOnly=false;
        private final ArrayList<Attachment> attachments=new ArrayList<>();
        private final LinkedHashSet<String> chosen=new LinkedHashSet<>();
        public long revision(){return revision;} public String text(){return text;} public boolean linksOnly(){return linksOnly;}
        public List<Attachment> attachments(){return Collections.unmodifiableList(new ArrayList<>(attachments));}
        public Set<String> selected(){return Collections.unmodifiableSet(new LinkedHashSet<>(chosen));}
    }
    public static final class Packet {
        public final Project project;
        public final long revision;
        public final String text;
        public final boolean linksOnly;
        public final List<Attachment> attachments;
        public final List<Source> sources;
        private Packet(Project p,long r,String t,boolean l,List<Attachment> a,List<Source> s) {
            project=p; revision=r; text=t; linksOnly=l;
            attachments=Collections.unmodifiableList(new ArrayList<>(a));sources=Collections.unmodifiableList(new ArrayList<>(s));
        }
        public String exportText(){
            StringBuilder b=new StringBuilder("IKNOW KOSTCORE · локальный пакет / local packet\n")
                .append("Проект / Project: ").append(project.title).append("\n")
                .append("Состояние / State: сохранение локально; не отправлено / saved locally, not sent\n")
                .append("Вложены только метаданные; URI и байты файлов отсутствуют / Metadata only, no URI or file bytes.\n\n")
                .append(text).append("\n\nИсточники / Sources:\n");
            for(Source s:sources){b.append(s.title).append("\n").append(s.link).append("\n");if(!linksOnly)b.append(s.excerpt).append("\n");}
            b.append("\nВложения / Attachments:\n");for(Attachment a:attachments)b.append(a.description()).append("\n");
            return b.toString();
        }
    }
    private final EnumMap<Project,Draft> drafts=new EnumMap<>(Project.class);
    private final EnumMap<Project,ArrayList<Packet>> queues=new EnumMap<>(Project.class);
    private final EnumMap<Project,ArrayList<ContextBundle>> imports=new EnumMap<>(Project.class);
    private Project active=Project.MAYAK;
    private long nextId=1;
    public LocalWorkspace(){for(Project p:Project.values()){drafts.put(p,new Draft());queues.put(p,new ArrayList<>());imports.put(p,new ArrayList<>());}}
    public Project active(){return active;} public Draft current(){return drafts.get(active);}
    public void selectProject(Project p){active=Objects.requireNonNull(p);}
    public List<Source> sources(Project p){
        if(p==Project.ATLAS)return Collections.emptyList();
        return Arrays.asList(
            new Source("maps","Формат офлайн-карт","aimem://mayak/r/2/v/3#c=1-98","Демо: храним тайлы в MBTiles; маршрут загружается до выхода на тропу."),
            new Source("requirements","Требования.md","aimem://mayak/r/3/v/2#c=1-95","Демо: пакет маршрута до 80 МБ; без сети доступна последняя проверенная карта."),
            new Source("session","Итоги сессии","aimem://mayak/r/1/v/1#c=1-88","Демо: проверить обновление без сети и сохранить резервный маршрут."));
    }
    public List<Source> find(String q){
        String query=q.trim().toLowerCase(Locale.ROOT);
        if(query.isEmpty())return Collections.emptyList();
        ArrayList<Source> result=new ArrayList<>();
        for(Source s:sources(active))if((s.title+" "+s.excerpt).toLowerCase(Locale.ROOT).contains(query))result.add(s);
        return result;
    }
    public void setText(String t){
        if(t==null||t.length()>MAX_TEXT)throw new IllegalArgumentException("Лимит текста: "+MAX_TEXT);
        Draft d=current();if(!d.text.equals(t)){d.text=t;d.revision++;}
    }
    public void setLinksOnly(boolean b){Draft d=current();if(d.linksOnly!=b){d.linksOnly=b;d.revision++;}}
    private static String metadata(String s,int max,String fallback){
        if(s==null)return fallback;
        // Never allow line breaks or unsafe control characters from the document provider.
        String clean=s.replaceAll("[\\p{Cc}\\p{Cf}]"," ").trim();
        if(clean.isEmpty())return fallback;
        return clean.length()<=max?clean:clean.substring(0,max);
    }
    public Attachment add(String name,String mime,long size,Origin origin){
        Draft d=current();
        if(d.attachments.size()>=MAX_ATTACH)throw new IllegalStateException("Максимум "+MAX_ATTACH+" вложений в черновике (лимит MVP)");
        if(size<-1)throw new IllegalArgumentException("Некорректный размер");
        Attachment a=new Attachment(nextId++,metadata(name,200,"Файл"),metadata(mime,100,"application/octet-stream"),size,Objects.requireNonNull(origin));
        d.attachments.add(a);d.revision++;return a;
    }
    public boolean remove(long id){Draft d=current();boolean changed=d.attachments.removeIf(a->a.id==id);if(changed)d.revision++;return changed;}
    public void toggleSource(String id,boolean include){
        boolean valid=sources(active).stream().anyMatch(s->s.id.equals(id));
        if(!valid)throw new SecurityException("Источник не принадлежит проекту");
        Draft d=current();boolean changed=include?d.chosen.add(id):d.chosen.remove(id);
        if(changed)d.revision++;
    }
    public Packet preview(){
        Draft d=current();
        if(d.text.trim().isEmpty()&&d.attachments.isEmpty()&&d.chosen.isEmpty())throw new IllegalStateException("Добавьте сообщение, файл или источник");
        ArrayList<Source> picked=new ArrayList<>();
        for(Source s:sources(active))if(d.chosen.contains(s.id))picked.add(s);
        if(picked.size()!=d.chosen.size())throw new SecurityException("Источник вне проекта");
        if(d.linksOnly) {ArrayList<Source> links=new ArrayList<>();for(Source x:picked)links.add(new Source(x.id,x.title,x.link,""));picked=links;}
        return new Packet(active,d.revision,d.text,d.linksOnly,d.attachments,picked);
    }
    public Packet confirm(Packet review){
        if(review==null||review.project!=active||review.revision!=current().revision)throw new IllegalStateException("Черновик изменился — откройте проверку заново");
        Packet now=preview();
        if(!now.exportText().equals(review.exportText()))throw new IllegalStateException("Состав изменился — подтвердите заново");
        ArrayList<Packet> q=queues.get(active);
        if(q.size()>=MAX_QUEUE)throw new IllegalStateException("Локальная очередь заполнена: удалите одну запись");
        q.add(now);Draft d=current();d.text="";d.chosen.clear();d.attachments.clear();d.revision++;
        return now;
    }
    public List<Packet> queue(){return Collections.unmodifiableList(new ArrayList<>(queues.get(active)));}
    public boolean removeQueue(int i){ArrayList<Packet> q=queues.get(active);if(i<0||i>=q.size())return false;q.remove(i);return true;}
    public List<ContextBundle> imported(){return Collections.unmodifiableList(new ArrayList<>(imports.get(active)));}
    /** Explicit destination, never inferred from untrusted originProject. Does not alter draft or send queue. */
    public void confirmImport(ContextBundle snapshot,Project chosenTarget){
        if(snapshot==null||chosenTarget==null)throw new IllegalArgumentException("Выберите пакет и локальный проект");
        if(snapshot.legacyProvenance)throw new IllegalArgumentException("Для нового импорта нужен полный снимок с ПК");
        ArrayList<ContextBundle> list=imports.get(chosenTarget);
        if(list.stream().anyMatch(x->x.identity().equals(snapshot.identity())))throw new IllegalStateException("Эта версия записи с теми же источниками уже сохранена. Копия не изменена");
        if(list.size()>=MAX_IMPORTS)throw new IllegalStateException("Локальная очередь снимков заполнена; удалите одну копию");
        list.add(snapshot);
        // Ensure the exact private store can be persisted; roll back this mutation if over its global limit.
        try{encode();}catch(IOException e){list.remove(list.size()-1);throw new IllegalStateException("Общий лимит локального хранилища; снимок не сохранён");}
    }
    public boolean removeImported(int i){ArrayList<ContextBundle> list=imports.get(active);if(i<0||i>=list.size())return false;list.remove(i);return true;}
    public void clearProject(){
        Draft d=current();d.text="";d.chosen.clear();d.attachments.clear();d.linksOnly=false;d.revision++;queues.get(active).clear();imports.get(active).clear();
    }
    private static void writeAttachment(DataOutputStream o,Attachment a)throws IOException{o.writeLong(a.id);o.writeUTF(a.name);o.writeUTF(a.mime);o.writeLong(a.bytes);o.writeInt(a.origin.ordinal());}
    private static Attachment readAttachment(DataInputStream i)throws IOException{
        long id=i.readLong();String n=i.readUTF(),m=i.readUTF();long b=i.readLong();int k=i.readInt();
        if(id<=0||n.length()>200||m.length()>100||b<-1||k<0||k>=Origin.values().length)throw new IOException("invalid attachment");
        return new Attachment(id,metadata(n,200,"Файл"),metadata(m,100,"application/octet-stream"),b,Origin.values()[k]);
    }
    private static int count(DataInputStream i,int max)throws IOException{int n=i.readInt();if(n<0||n>max)throw new IOException("invalid count");return n;}
    private static void writeAttachments(DataOutputStream o,List<Attachment> a)throws IOException{o.writeInt(a.size());for(Attachment v:a)writeAttachment(o,v);}
    private static List<Attachment> readAttachments(DataInputStream i)throws IOException{int n=count(i,MAX_ATTACH);ArrayList<Attachment> a=new ArrayList<>();for(int j=0;j<n;j++)a.add(readAttachment(i));return a;}
    private static void writePacket(DataOutputStream o,Packet p)throws IOException{
        o.writeLong(p.revision);o.writeUTF(p.text);o.writeBoolean(p.linksOnly);writeAttachments(o,p.attachments);o.writeInt(p.sources.size());
        for(Source s:p.sources){o.writeUTF(s.id);o.writeUTF(s.title);o.writeUTF(s.link);o.writeUTF(s.excerpt);}
    }
    private static String readText(DataInputStream i)throws IOException{String t=i.readUTF();if(t.length()>MAX_TEXT)throw new IOException("text too long");return t;}
    private Packet readPacket(DataInputStream i,Project p)throws IOException{
        long r=i.readLong();String t=readText(i);boolean l=i.readBoolean();List<Attachment> a=readAttachments(i);
        int n=count(i,sources(p).size());ArrayList<Source> hit=new ArrayList<>();HashSet<String> seen=new HashSet<>();
        for(int j=0;j<n;j++){
            final String id=i.readUTF(),title=i.readUTF(),link=i.readUTF(),excerpt=i.readUTF();
            Source v=sources(p).stream().filter(x->x.id.equals(id)).findFirst().orElseThrow(()->new IOException("source scope"));
            if(!seen.add(id)||!v.title.equals(title)||!v.link.equals(link)||!(l?excerpt.isEmpty():v.excerpt.equals(excerpt)))throw new IOException("source mismatch");
            hit.add(new Source(id,title,link,excerpt));
        }
        return new Packet(p,r,t,l,a,hit);
    }
    public byte[] encode()throws IOException{
        ByteArrayOutputStream b=new ByteArrayOutputStream();
        try(DataOutputStream o=new DataOutputStream(b)){
            o.writeInt(MAGIC_V2);o.writeInt(active.ordinal());o.writeLong(nextId);
            for(Project p:Project.values()){
                Draft d=drafts.get(p);o.writeLong(d.revision);o.writeUTF(d.text);o.writeBoolean(d.linksOnly);writeAttachments(o,d.attachments);
                o.writeInt(d.chosen.size());for(String s:d.chosen)o.writeUTF(s);
                List<Packet> q=queues.get(p);o.writeInt(q.size());for(Packet r:q)writePacket(o,r);
            }
            // Append imports without changing the prior per-project layout; V1 stores remain readable.
            for(Project p:Project.values()){
                List<ContextBundle> list=imports.get(p);o.writeInt(list.size());
                for(ContextBundle snapshot:list){byte[] raw=snapshot.bytes();o.writeInt(raw.length);o.write(raw);}
            }
        }
        if(b.size()>MAX_STATE_BYTES)throw new IOException("state too large");
        return b.toByteArray();
    }
    public static LocalWorkspace decode(byte[] bytes)throws IOException{
        if(bytes==null||bytes.length>MAX_STATE_BYTES)throw new IOException("invalid state size");
        LocalWorkspace w=new LocalWorkspace();
        try(DataInputStream i=new DataInputStream(new ByteArrayInputStream(bytes))){
            int magic=i.readInt();if(magic!=MAGIC_V1&&magic!=MAGIC_V2)throw new IOException("state version");
            int p=i.readInt();if(p<0||p>=Project.values().length)throw new IOException("project");
            w.active=Project.values()[p];w.nextId=i.readLong();if(w.nextId<=0)throw new IOException("invalid id");
            HashSet<Long> ids=new HashSet<>();long maxId=0;
            for(Project project:Project.values()){
                Draft d=w.drafts.get(project);d.revision=i.readLong();if(d.revision<0)throw new IOException("revision");d.text=readText(i);d.linksOnly=i.readBoolean();
                d.attachments.addAll(readAttachments(i));int n=count(i,w.sources(project).size());
                for(int j=0;j<n;j++){String id=i.readUTF();if(!w.sources(project).stream().anyMatch(s->s.id.equals(id))||!d.chosen.add(id))throw new IOException("source scope/duplicate");}
                int q=count(i,MAX_QUEUE);for(int j=0;j<q;j++)w.queues.get(project).add(w.readPacket(i,project));
                ArrayList<Attachment> all=new ArrayList<>(d.attachments);for(Packet item:w.queues.get(project))all.addAll(item.attachments);
                for(Attachment a:all){if(!ids.add(a.id))throw new IOException("duplicate id");maxId=Math.max(a.id,maxId);}
            }
            if(magic==MAGIC_V2)for(Project project:Project.values()){
                int n=count(i,MAX_IMPORTS);HashSet<String> seen=new HashSet<>();
                for(int j=0;j<n;j++){
                    int len=count(i,ContextBundle.MAX_BYTES);byte[] raw=new byte[len];i.readFully(raw);
                    ContextBundle bundle=ContextBundle.restorePrivateV2(raw);
                    if(!seen.add(bundle.identity()))throw new IOException("duplicate desktop snapshot");
                    w.imports.get(project).add(bundle);
                }
            }
            if(i.read()!=-1||w.nextId<=maxId)throw new IOException("invalid trailing data or next id");
        }
        return w;
    }
}
