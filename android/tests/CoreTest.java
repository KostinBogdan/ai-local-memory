package com.iknow.kostcore.core;
import java.io.IOException;
import java.util.*;

public final class CoreTest{
    interface Action{void run()throws Exception;}
    static int passes;
    static void yes(boolean condition,String name){if(!condition)throw new AssertionError(name);passes++;System.out.println("PASS "+name);}
    static void rejects(Class<? extends Throwable> type,Action a,String name){try{a.run();throw new AssertionError("accepted: "+name);}catch(Throwable e){if(!type.isInstance(e))throw new AssertionError(name,e);passes++;System.out.println("PASS "+name);}}
    public static void main(String[] args)throws Exception{
        LocalWorkspace w=new LocalWorkspace();
        rejects(IllegalStateException.class,w::preview,"empty packet denied");
        w.setText("Проверить обновление в режиме полёта");
        w.toggleSource("maps",true);
        LocalWorkspace.Attachment a=w.add("a\nforged.txt","text/plain",50,LocalWorkspace.Origin.PICKER);
        yes(!a.name.contains("\n")&&a.name.contains("a forged"),"filename control characters sanitized");
        LocalWorkspace.Packet preview=w.preview();
        yes(preview.text.contains("Проверить")&&preview.sources.size()==1&&preview.exportText().contains("aimem://mayak/r/2/v/3"),"review exact selected text, source, version");
        yes(!preview.exportText().contains("content://")&&!preview.exportText().contains("file://"),"review/export has no document URI");
        w.setLinksOnly(true);
        rejects(IllegalStateException.class,()->w.confirm(preview),"stale confirmation denied after selection change");
        LocalWorkspace.Packet links=w.preview();
        yes(links.sources.get(0).excerpt.isEmpty()&&!links.exportText().contains("Храним тайлы"),"link-only packet removes excerpt");
        w.selectProject(LocalWorkspace.Project.ATLAS);
        yes(w.current().text().isEmpty()&&w.current().attachments().isEmpty()&&w.current().selected().isEmpty()&&w.queue().isEmpty(),"empty Atlas independent project");
        rejects(SecurityException.class,()->w.toggleSource("maps",true),"cross-project source denied");
        rejects(IllegalStateException.class,()->w.confirm(links),"cross-project confirmation denied");
        yes(w.find("карта").isEmpty(),"search scoped to empty project");
        w.selectProject(LocalWorkspace.Project.MAYAK);
        yes(w.current().attachments().size()==1&&w.current().text().contains("Проверить"),"return to isolated draft");
        LocalWorkspace.Packet p=w.confirm(links);
        yes(w.current().text().isEmpty()&&w.queue().size()==1&&p.attachments.size()==1,"explicit confirm queues once and clears draft");
        rejects(IllegalStateException.class,()->w.confirm(links),"duplicate confirmation rejected");
        w.setText("Офлайн заметка после сохранения");
        byte[] bytes=w.encode();LocalWorkspace loaded=LocalWorkspace.decode(bytes);
        yes(loaded.current().text().equals(w.current().text())&&loaded.queue().get(0).exportText().equals(p.exportText()),"offline state roundtrip retains queue and draft");
        loaded.selectProject(LocalWorkspace.Project.ATLAS);
        yes(loaded.queue().isEmpty()&&loaded.current().text().isEmpty(),"roundtrip project isolation");
        byte[] bad=bytes.clone();bad[0]=0;
        rejects(IOException.class,()->LocalWorkspace.decode(bad),"corrupted version fails closed");
        rejects(IOException.class,()->LocalWorkspace.decode(Arrays.copyOf(bytes,12)),"truncated file fails closed");
        byte[] tail=Arrays.copyOf(bytes,bytes.length+1);
        rejects(IOException.class,()->LocalWorkspace.decode(tail),"unexpected trailing data denied");
        for(int i=0;i<LocalWorkspace.MAX_ATTACH;i++)loaded.add("sample-"+i+".jpg","image/jpeg",100,LocalWorkspace.Origin.PICKER);
        rejects(IllegalStateException.class,()->loaded.add("overflow","text/plain",1,LocalWorkspace.Origin.PICKER),"attachment count cap");
        rejects(IllegalArgumentException.class,()->loaded.setText("x".repeat(LocalWorkspace.MAX_TEXT+1)),"message length cap");
        yes(loaded.remove(loaded.current().attachments().get(0).id)&&loaded.current().attachments().size()==4,"remove attachment");
        loaded.clearProject();yes(loaded.current().attachments().isEmpty()&&loaded.queue().isEmpty(),"clear current project only");
        loaded.selectProject(LocalWorkspace.Project.MAYAK);yes(loaded.queue().size()==1,"other project queue survives");
        LocalWorkspace cap=new LocalWorkspace();for(int i=0;i<LocalWorkspace.MAX_QUEUE;i++){cap.setText("sample "+i);cap.confirm(cap.preview());}
        cap.setText("next");rejects(IllegalStateException.class,()->cap.confirm(cap.preview()),"queue full does not silently delete");
        yes(cap.current().text().equals("next")&&cap.queue().size()==LocalWorkspace.MAX_QUEUE,"queue full preserves draft");
        yes(cap.removeQueue(0)&&cap.queue().size()==LocalWorkspace.MAX_QUEUE-1,"explicit queue deletion");
        WearableAdapter simulator=WearableAdapter.simulation();yes(simulator.supports(WearableAdapter.Capability.SYNTHETIC_PHOTO)&&!simulator.supports(WearableAdapter.Capability.WEARABLE_CAMERA),"simulator capabilities do not imply real camera");
        LocalWorkspace.Attachment synthetic=simulator.syntheticPhoto(cap);
        yes(synthetic.origin==LocalWorkspace.Origin.SIMULATOR&&synthetic.bytes==0,"sim capture returns metadata only");
        yes(WearableAdapter.metaPending().capabilities().isEmpty()&&WearableAdapter.xrPending().capabilities().isEmpty(),"unconfigured SDKs expose no capabilities");
        rejects(UnsupportedOperationException.class,()->WearableAdapter.metaPending().syntheticPhoto(cap),"Meta cannot capture before SDK permission");
        yes(!WearableAdapter.phone(false).supports(WearableAdapter.Capability.PHONE_CAMERA_INTENT)&&WearableAdapter.phone(true).supports(WearableAdapter.Capability.PHONE_CAMERA_INTENT),"camera only when Activity exists");
        yes(LocalCommands.parse("  НАЙДИ   тайлы ").kind==LocalCommands.Kind.FIND&&LocalCommands.parse("find tiles").query.equals("tiles"),"bilingual find command");
        yes(LocalCommands.parse("прочитать кратко").kind==LocalCommands.Kind.BRIEF,"brief command");
        yes(LocalCommands.parse("сделать снимок").kind==LocalCommands.Kind.CAPTURE&&LocalCommands.parse("capture").kind==LocalCommands.Kind.CAPTURE,"capture command maps only to capability check");
        yes(LocalCommands.parse("остановить").kind==LocalCommands.Kind.STOP&&LocalCommands.parse("repeat").kind==LocalCommands.Kind.REPEAT,"stop and repeat");
        yes(LocalCommands.parse("выполни powershell").kind==LocalCommands.Kind.UNKNOWN,"arbitrary shell command denied");
        yes(w.find("тайлы").size()==1,"local scoped search finds synthetic source");
        System.out.println("TOTAL PASS "+passes+" pure Java checks");
    }
}
