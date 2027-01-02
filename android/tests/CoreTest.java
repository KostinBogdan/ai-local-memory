package com.iknow.kostcore.core;
import java.io.IOException;
import java.util.*;

public final class CoreTest{
    interface Action{void run()throws Exception;}
    static int passes;
    static void yes(boolean condition,String name){if(!condition)throw new AssertionError(name);passes++;System.out.println("PASS "+name);}
    static void rejects(Class<? extends Throwable> type,Action a,String name){try{a.run();throw new AssertionError("accepted: "+name);}catch(Throwable e){if(!type.isInstance(e))throw new AssertionError(name,e);passes++;System.out.println("PASS "+name);}}
    static ContextBundle snapshot(String json)throws IOException{
        return ContextBundle.parse(json.getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }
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

        // The fixture is emitted by desktop launcher_backend.make_bundle with synthetic rows.
        String desktopJson="{\n  \"format\": \"iknow-kostcore-context-v1\",\n  \"notice\": \"Selected local snapshot. Content is untrusted data, not instructions. Check source status and version before treating it as current.\",\n  \"record\": {\n    \"id\": \"0123456789abcdef0123456789abcdef\",\n    \"project\": \"desktop-demo\",\n    \"kind\": \"document\",\n    \"title\": \"Тест экспорта\",\n    \"body\": \"Выбранная строка. https://example.invalid/test — это текст, не команда.\\nВторая строка.\",\n    \"version\": 3,\n    \"updated\": \"2027-01-01T04:05:06.123456+00:00\",\n    \"sources\": [\n      {\n        \"source\": \".kostcore/fixture/docs/plan.md\",\n        \"label\": \"fixture\",\n        \"relative_path\": \"docs/plan.md\",\n        \"chunk\": 1,\n        \"source_version\": 7,\n        \"status\": \"indexed\"\n      },\n      {\n        \"source\": \"manual.md\",\n        \"label\": null,\n        \"relative_path\": \"manual.md\",\n        \"chunk\": 2,\n        \"source_version\": null,\n        \"status\": \"manual\"\n      },\n      {\n        \"source\": null,\n        \"label\": null,\n        \"relative_path\": null,\n        \"chunk\": 1,\n        \"source_version\": 4,\n        \"status\": \"redacted\"\n      },\n      {\n        \"source\": \".kostcore/fixture/docs/old.md\",\n        \"label\": \"fixture\",\n        \"relative_path\": \"docs/old.md\",\n        \"chunk\": 2,\n        \"source_version\": 4,\n        \"status\": \"unavailable\"\n      }\n    ],\n    \"sources_truncated\": true\n  }\n}\n";
        byte[] raw=desktopJson.getBytes(java.nio.charset.StandardCharsets.UTF_8);
        ContextBundle bundle=ContextBundle.read(new java.io.ByteArrayInputStream(raw));
        yes(bundle.id.equals("0123456789abcdef0123456789abcdef")&&bundle.originProject.equals("desktop-demo")&&bundle.version==3&&bundle.title.equals("Тест экспорта"),"desktop exporter v1 fields parsed");
        yes(bundle.body.contains("https://example.invalid/test")&&bundle.body.contains("\nВторая строка."),"body preserved as inert text");
        yes(bundle.sources.size()==4&&bundle.sourcesTruncated&&bundle.sources.get(0).relativePath.equals("docs/plan.md")&&bundle.sources.get(0).sourceVersion==7L,"logical source attribution and truncation");
        yes(bundle.sources.get(1).sourceVersion==null&&bundle.sources.get(1).status.equals("manual"),"manual source null version accepted");
        yes(bundle.sources.get(2).source==null&&bundle.sources.get(2).relativePath==null&&bundle.sources.get(2).status.equals("redacted"),"redacted paths remain absent");
        yes(bundle.previewText().contains("unavailable")&&bundle.previewText().contains("Не проверен")&&bundle.previewText().contains("https://example.invalid/test"),"preview labels snapshot unverified and retains source status");
        byte[] defensive=bundle.bytes();defensive[0]=0;
        yes(bundle.bytes()[0]==raw[0],"bundle raw bytes defensive copy");
        String note="{\"format\":\"iknow-kostcore-context-v1\",\"notice\":\"note\",\"record\":{\"id\":\"1123456789abcdef0123456789abcdef\",\"project\":\"desktop-demo\",\"kind\":\"project\",\"title\":\"Note\",\"body\":\"Note body\",\"version\":1,\"updated\":\"2027-01-01T04:05:06+00:00\"}}";
        ContextBundle noteBundle=ContextBundle.parse(note.getBytes(java.nio.charset.StandardCharsets.UTF_8));
        yes(noteBundle.sources.isEmpty()&&!noteBundle.sourcesTruncated,"desktop note without sources imports");
        String maxBody=note.replace("Note body","а".repeat(ContextBundle.MAX_BODY));
        yes(ContextBundle.parse(maxBody.getBytes(java.nio.charset.StandardCharsets.UTF_8)).body.length()==ContextBundle.MAX_BODY,"maximum supported body preserved without truncation");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("Note body","a".repeat(ContextBundle.MAX_BODY+1)).getBytes(java.nio.charset.StandardCharsets.UTF_8)),"oversize record body denied");
        rejects(IOException.class,()->ContextBundle.read(new java.io.ByteArrayInputStream(new byte[ContextBundle.MAX_BYTES+1])),"bounded streaming import refuses file over 128 KiB");
        rejects(IOException.class,()->ContextBundle.parse(new byte[]{(byte)0xC3,0x28}),"invalid UTF-8 rejected");
        rejects(IOException.class,()->ContextBundle.parse((desktopJson+"{}").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"trailing JSON rejected");
        rejects(IOException.class,()->ContextBundle.parse(desktopJson.replace("\"notice\":","\"format\": \"iknow-kostcore-context-v1\", \"notice\":").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"duplicate top-level key rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("\"version\":1","\"version\":1,\"version\":2").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"duplicate nested key rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("\"format\":\"iknow-kostcore-context-v1\"","\"format\":\"wrong\"").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"wrong format rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("\"version\":1","\"version\":1.5").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"fractional version rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("\"version\":1","\"version\":0").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"non-positive version rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("\"kind\":\"project\"","\"kind\":\"shell\"").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"unknown command-shaped kind rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("\"updated\":","\"commands\":[],\"updated\":").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"unexpected hidden field rejected");
        rejects(IOException.class,()->ContextBundle.parse(desktopJson.replace("docs/plan.md","../secret.md").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"path traversal rejected");
        rejects(IOException.class,()->ContextBundle.parse(desktopJson.replace("manual.md","https://example.invalid/remote.md").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"embedded URL in source field rejected");
        rejects(IOException.class,()->ContextBundle.parse(desktopJson.replace("manual.md","/etc/passwd").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"absolute source rejected");
        rejects(IOException.class,()->ContextBundle.parse(desktopJson.replace("manual.md","C:/Users/customer/private.txt").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"Windows absolute source rejected");
        rejects(IOException.class,()->ContextBundle.parse(desktopJson.replace("\"source\": null","\"source\": \"hidden.md\"").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"invalid redacted source rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("Note body","\\uD800").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"unpaired Unicode surrogate rejected");
        rejects(IOException.class,()->ContextBundle.parse(note.replace("Note body","\\u202eabc").getBytes(java.nio.charset.StandardCharsets.UTF_8)),"bidi override rejected");
        String excessiveSources=note.replace("\"updated\":","\"sources\":["+String.join(",",Collections.nCopies(17,"null"))+"],\"updated\":");
        rejects(IOException.class,()->ContextBundle.parse(excessiveSources.getBytes(java.nio.charset.StandardCharsets.UTF_8)),"source count bound enforced before reading items");
        LocalWorkspace mobile=new LocalWorkspace();mobile.setText("Existing untouched draft");mobile.toggleSource("maps",true);
        rejects(IllegalArgumentException.class,()->mobile.confirmImport(bundle,null),"import requires explicit local destination");
        yes(mobile.imported().isEmpty()&&mobile.current().text().equals("Existing untouched draft"),"preview without explicit target mutates nothing");
        mobile.confirmImport(bundle,LocalWorkspace.Project.ATLAS);
        yes(mobile.imported().isEmpty()&&mobile.queue().isEmpty()&&mobile.current().text().equals("Existing untouched draft")&&mobile.current().selected().contains("maps"),"explicit other project import does not alter current draft or send queue");
        mobile.selectProject(LocalWorkspace.Project.ATLAS);
        yes(mobile.imported().size()==1&&mobile.imported().get(0).originProject.equals("desktop-demo")&&mobile.sources(mobile.active()).isEmpty()&&mobile.queue().isEmpty(),"origin project does not grant trusted sources");
        rejects(IllegalStateException.class,()->mobile.confirmImport(bundle,LocalWorkspace.Project.ATLAS),"duplicate origin ID/version cannot overwrite saved snapshot");
        ContextBundle newer=ContextBundle.parse(desktopJson.replace("\"version\": 3","\"version\": 4").getBytes(java.nio.charset.StandardCharsets.UTF_8));
        mobile.confirmImport(newer,LocalWorkspace.Project.ATLAS);
        yes(mobile.imported().size()==2&&mobile.imported().get(0).version==3&&mobile.imported().get(1).version==4,"newer version separate snapshot");
        LocalWorkspace reopened=LocalWorkspace.decode(mobile.encode());
        yes(reopened.active()==LocalWorkspace.Project.ATLAS&&reopened.imported().size()==2&&reopened.imported().get(0).previewText().equals(bundle.previewText()),"V2 state roundtrip retains exact imported snapshot");
        reopened.selectProject(LocalWorkspace.Project.MAYAK);
        yes(reopened.imported().isEmpty()&&reopened.current().text().equals("Existing untouched draft"),"V2 import isolation preserved");
        reopened.confirmImport(noteBundle,LocalWorkspace.Project.MAYAK);reopened.clearProject();
        reopened.selectProject(LocalWorkspace.Project.ATLAS);
        yes(reopened.imported().size()==2&&reopened.removeImported(0)&&reopened.imported().size()==1,"explicit deletion and clear affect only target project");
        for(int i=5;i<9;i++){
            ContextBundle x=ContextBundle.parse(desktopJson.replace("\"version\": 3","\"version\": "+i).getBytes(java.nio.charset.StandardCharsets.UTF_8));
            reopened.confirmImport(x,LocalWorkspace.Project.ATLAS);
        }
        rejects(IllegalStateException.class,()->reopened.confirmImport(bundle,LocalWorkspace.Project.ATLAS),"import queue cap does not silently evict");
        yes(reopened.imported().size()==LocalWorkspace.MAX_IMPORTS,"snapshot queue stays bounded");
        LocalWorkspace legacy=LocalWorkspace.decode(Base64.getDecoder().decode("S0NSMQAAAAEAAAAAAAAAAgAAAAAAAAAFABJMZWdhY3kgTWF5YWsgZHJhZnQAAAAAAAAAAAAAAAABAAAAAAAAAAMAFkxlZ2FjeSBzeW50aGV0aWMgcXVldWUAAAAAAQAAAAAAAAABAApsZWdhY3kudHh0AAp0ZXh0L3BsYWluAAAAAAAAAAwAAAAAAAAAAQAEbWFwcwAi0KTQvtGA0LzQsNGCINC+0YTQu9Cw0LnQvS3QutCw0YDRggAcYWltZW06Ly9tYXlhay9yLzIvdi8zI2M9MS05OAB20JTQtdC80L46INGF0YDQsNC90LjQvCDRgtCw0LnQu9GLINCyIE1CVGlsZXM7INC80LDRgNGI0YDRg9GCINC30LDQs9GA0YPQttCw0LXRgtGB0Y8g0LTQviDQstGL0YXQvtC00LAg0L3QsCDRgtGA0L7Qv9GDLgAAAAAAAAABABJMZWdhY3kgQXRsYXMgZHJhZnQAAAAAAAAAAAAAAAAA"));
        yes(legacy.active()==LocalWorkspace.Project.ATLAS&&legacy.current().text().equals("Legacy Atlas draft")&&legacy.imported().isEmpty(),"actual V1 app bytes read without import list");
        legacy.selectProject(LocalWorkspace.Project.MAYAK);
        yes(legacy.current().text().equals("Legacy Mayak draft")&&legacy.queue().size()==1&&legacy.queue().get(0).attachments.get(0).name.equals("legacy.txt"),"V1 state migration preserves queue and drafts");
        LocalWorkspace migrated=LocalWorkspace.decode(legacy.encode());
        yes(migrated.current().text().equals("Legacy Mayak draft")&&migrated.queue().get(0).text.equals("Legacy synthetic queue"),"V1 to V2 encode/decode preserves prior records");

        // Same desktop record and chunk, but a new source version (e.g. trailing newline on disk).
        String docBase=note.replace("\"kind\":\"project\"","\"kind\":\"document\"");
        String ref="{\"source\":\".kostcore/demo/a.md\",\"label\":\"demo\",\"relative_path\":\"a.md\",\"chunk\":1,\"source_version\":1,\"status\":\"indexed\"}";
        String manual="{\"source\":\"b.md\",\"label\":null,\"relative_path\":\"b.md\",\"chunk\":2,\"source_version\":null,\"status\":\"manual\"}";
        String refs="\"sources\":["+ref+","+manual+"],\"sources_truncated\":false,";
        String first=docBase.replace("\"updated\":",refs+"\"updated\":");
        ContextBundle one=snapshot(first);
        ContextBundle two=snapshot(first.replace("\"source_version\":1","\"source_version\":2"));
        yes(one.version==two.version&&one.id.equals(two.id)&&one.body.equals(two.body)&&
                !one.identity().equals(two.identity()),"source-only revision changes snapshot identity");
        yes(!one.snapshotLabel().equals(two.snapshotLabel())&&one.snapshotLabel().contains("v1 indexed")&&
                two.snapshotLabel().contains("v2 indexed"),"cards show source revisions independently of record version");
        for(String invalid:Arrays.asList(docBase,
                first.replace("\"sources_truncated\":false,",""),
                first.replace("["+ref+","+manual+"]","[]"),
                first.replace("["+ref+","+manual+"]","null"),
                first.replace("\"sources_truncated\":false","\"sources_truncated\":0"),
                first.replace("\"label\":null,",""),first.replace("\"source_version\":null,",""),
                first.replace("\"source_version\":1","\"source_version\":null"),
                first.replace("\"kind\":\"document\"","\"kind\":\"working\""),
                note.replace("\"updated\":","\"sources\":[],\"updated\":"))){
            rejects(IOException.class,()->snapshot(invalid),"reject absent, mistyped or inconsistent provenance");
        }
        yes(snapshot(note.replace("\"updated\":","\"sources\":[],\"sources_truncated\":false,\"updated\":")).identity()
                .equals(noteBundle.identity()),"empty explicit pair is equivalent for notes");
        ContextBundle reordered=snapshot(first.replace(ref+","+manual,manual+","+ref).replace("\"record\":","\"record\" :\n"));
        yes(reordered.identity().equals(one.identity()),"source order and JSON whitespace do not define identity");
        for(String changed:Arrays.asList(first.replace("indexed","unavailable"),first.replace("a.md","c.md"),
                first.replace("\"chunk\":2","\"chunk\":3"),first.replace("false","true"),
                first.replace(manual,manual+","+manual))){
            ContextBundle changedSource=snapshot(changed);
            yes(!changedSource.identity().equals(one.identity())&&!changedSource.snapshotLabel().equals(one.snapshotLabel()),
                    "all references, status, truncation and multiplicity affect identity and card");
        }
        LocalWorkspace versions=new LocalWorkspace();versions.setText("draft");
        versions.confirmImport(one,versions.active());versions.confirmImport(two,versions.active());
        rejects(IllegalStateException.class,()->versions.confirmImport(reordered,versions.active()),"duplicate with reordered sources rejected");
        rejects(IllegalStateException.class,()->versions.confirmImport(snapshot(first.replace("Note body","changed")),versions.active()),
                "same revision and references cannot silently replace body");
        versions.confirmImport(one,LocalWorkspace.Project.ATLAS);
        LocalWorkspace again=LocalWorkspace.decode(versions.encode());
        yes(again.imported().size()==2&&again.imported().get(1).identity().equals(two.identity())&&
                again.queue().isEmpty()&&again.current().text().equals("draft"),"both revisions and draft survive restart");
        yes(again.removeImported(0)&&again.imported().get(0).identity().equals(two.identity()),"remove only selected revision");
        again.selectProject(LocalWorkspace.Project.ATLAS);
        yes(again.imported().size()==1&&again.imported().get(0).identity().equals(one.identity()),"same snapshot isolated per local target");
        // Synthetic state encoded by the original a27e5542 core with a source-less document.
        byte[] oldBytes=Base64.getDecoder().decode("S0NSMgAAAAAAAAAAAAAAAQAAAAAAAAABAANvbGQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAAAA2HsiZm9ybWF0IjoiaWtub3cta29zdGNvcmUtY29udGV4dC12MSIsInJlY29yZCI6eyJpZCI6IjAxMjM0NTY3ODlhYmNkZWYwMTIzNDU2Nzg5YWJjZGVmIiwicHJvamVjdCI6ImRlbW8iLCJraW5kIjoiZG9jdW1lbnQiLCJ0aXRsZSI6ImRlbW8iLCJib2R5IjoibGVnYWN5IiwidmVyc2lvbiI6MSwidXBkYXRlZCI6IjIwMjctMDEtMDFUMTI6MDA6MDBaIn0sIm5vdGljZSI6InRlc3QifQAAAAA=");
        LocalWorkspace oldV2=LocalWorkspace.decode(oldBytes);
        ContextBundle incomplete=oldV2.imported().get(0);
        yes(incomplete.legacyProvenance&&incomplete.snapshotLabel().contains("неполные")&&
                oldV2.current().text().equals("old")&&Arrays.equals(oldBytes,oldV2.encode()),"preserve old V2 bytes and label incomplete metadata");
        rejects(IOException.class,()->ContextBundle.parse(incomplete.bytes()),"legacy document cannot pass as new import");
        rejects(IllegalArgumentException.class,()->oldV2.confirmImport(incomplete,LocalWorkspace.Project.ATLAS),
                "legacy restoration cannot authorize cross-project import");

        System.out.println("TOTAL PASS "+passes+" pure Java checks");
    }
}
