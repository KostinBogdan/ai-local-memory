package com.iknow.kostcore;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.*;
import android.content.res.Configuration;
import android.database.Cursor;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.text.Editable;
import android.text.InputFilter;
import android.text.TextWatcher;
import android.util.AtomicFile;
import android.util.Size;
import android.view.*;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import com.iknow.kostcore.core.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class MainActivity extends Activity {
    private static final int PICK=20,CAPTURE=21,EXPORT=22,IMPORT_CONTEXT=23;
    private static final int BLUE=Color.rgb(48,86,220),INK=Color.rgb(23,36,60),MUTED=Color.rgb(96,113,139),BG=Color.rgb(244,246,251);
    private LocalWorkspace state;
    private AtomicFile storage;
    private LinearLayout root, primary, secondary;
    private TextView statusView;
    private LocalWorkspace.Project pendingProject;
    private String pendingExport;
    private int pendingExportIndex=-1,pendingRequest=-1;
    private final Map<Long,Uri> liveUris=new HashMap<>();
    private final Map<Long,Bitmap> thumbnails=new HashMap<>();
    private WearableAdapter wearable;
    private String lastCommand="",status="",savedAdapterId="phone";
    private boolean persistenceDisabled=false,importBusy=false;

    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        storage=new AtomicFile(new File(getFilesDir(),"workspace-v1.bin"));
        state=load();wearable=WearableAdapter.phone(hasCamera());
        if(b!=null){
            try{String p=b.getString("pendingProject");if(p!=null)pendingProject=LocalWorkspace.Project.valueOf(p);}catch(IllegalArgumentException ignored){}
            pendingRequest=b.getInt("pendingRequest",-1);pendingExportIndex=b.getInt("pendingExportIndex",-1);if(pendingRequest==EXPORT&&pendingProject==state.active()&&pendingExportIndex>=0&&pendingExportIndex<state.queue().size()){String candidate=state.queue().get(pendingExportIndex).exportText();if(digest(candidate).equals(b.getString("pendingExportHash","")))pendingExport=candidate;}savedAdapterId=b.getString("adapter","phone");
            for(WearableAdapter a:adapters())if(a.id().equals(savedAdapterId))wearable=a;
        }
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        render();
    }

    private LocalWorkspace load(){
        if(!storage.getBaseFile().exists()&&!new File(storage.getBaseFile().getPath()+".bak").exists())return new LocalWorkspace();
        try(InputStream in=storage.openRead(); ByteArrayOutputStream out=new ByteArrayOutputStream()){byte[] buffer=new byte[8192];int n;while((n=in.read(buffer))!=-1){if(out.size()+n>2_000_000)throw new IOException("state too large");out.write(buffer,0,n);}return LocalWorkspace.decode(out.toByteArray());}
        catch(IOException e){persistenceDisabled=true;status="Локальный файл не прочитан. Не перезаписываем его автоматически; новые изменения только в памяти.";return new LocalWorkspace();}
    }
    private boolean save(){
        if(persistenceDisabled){setStatus("Сохранение отключено; изменения только в памяти");return false;}
        FileOutputStream out=null;
        try{out=storage.startWrite();out.write(state.encode());storage.finishWrite(out);return true;}
        catch(IOException e){if(out!=null)storage.failWrite(out);setStatus("Ошибка сохранения. Данные могут не пережить закрытие приложения.");return false;}
    }
    @Override protected void onPause(){save();super.onPause();}
    @Override protected void onSaveInstanceState(Bundle b){
        save();if(pendingProject!=null)b.putString("pendingProject",pendingProject.name());
        b.putInt("pendingRequest",pendingRequest);b.putInt("pendingExportIndex",pendingExportIndex);if(pendingExport!=null)b.putString("pendingExportHash",digest(pendingExport));b.putString("adapter",wearable.id());super.onSaveInstanceState(b);
    }
    private boolean hasCamera(){return new Intent(MediaStore.ACTION_IMAGE_CAPTURE).resolveActivity(getPackageManager())!=null;}
    private WearableAdapter[] adapters(){return new WearableAdapter[]{WearableAdapter.phone(hasCamera()),WearableAdapter.simulation(),WearableAdapter.metaPending(),WearableAdapter.xrPending()};}
    private int dp(float n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    private LinearLayout row(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.HORIZONTAL);l.setGravity(Gravity.CENTER_VERTICAL);return l;}
    private void add(LinearLayout l,View v){l.addView(v,new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,ViewGroup.LayoutParams.WRAP_CONTENT));}
    private void gap(LinearLayout l,int n){View v=new View(this);l.addView(v,new LinearLayout.LayoutParams(1,dp(n)));}
    private GradientDrawable background(int color,int radius,int border){GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(radius));if(border!=0)d.setStroke(dp(1),border);return d;}
    private TextView text(String s,int size,int color,boolean bold){TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);if(bold)v.setTypeface(Typeface.DEFAULT,Typeface.BOLD);v.setPadding(0,dp(2),0,dp(2));return v;}
    private LinearLayout card(LinearLayout parent,String title,String subtitle){
        LinearLayout l=column();l.setBackground(background(Color.WHITE,14,Color.rgb(221,228,238)));l.setPadding(dp(14),dp(13),dp(14),dp(13));
        LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.setMargins(0,0,0,dp(12));parent.addView(l,p);
        add(l,text(title,18,INK,true));if(subtitle!=null&&!subtitle.isEmpty())add(l,text(subtitle,13,MUTED,false));gap(l,8);return l;
    }
    private Button btn(String label, boolean main, Runnable action){
        Button b=new Button(this);b.setText(label);b.setTextSize(14);b.setAllCaps(false);b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setTextColor(main?Color.WHITE:BLUE);
        b.setBackground(background(main?BLUE:Color.rgb(235,240,255),10,0));b.setPadding(dp(10),dp(8),dp(10),dp(8));b.setOnClickListener(v->action.run());return b;
    }
    private void button(LinearLayout l,String label,boolean main,Runnable a){add(l,btn(label,main,a));gap(l,6);}
    private void two(LinearLayout l,String label1,Runnable a,String label2,Runnable b){
        LinearLayout r=row();LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(0,-2,1);p.setMargins(0,0,dp(5),0);r.addView(btn(label1,false,a),p);
        LinearLayout.LayoutParams q=new LinearLayout.LayoutParams(0,-2,1);q.setMargins(dp(5),0,0,0);r.addView(btn(label2,false,b),q);add(l,r);gap(l,6);
    }
    private void setStatus(String s){status=s;if(statusView!=null)statusView.setText(s);}
    private void error(String s){setStatus(s);new AlertDialog.Builder(this).setTitle("Проверка").setMessage(s).setPositiveButton("Закрыть",null).show();}
    private void hideKeyboard(){View f=getCurrentFocus();if(f!=null)((InputMethodManager)getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(f.getWindowToken(),0);}
    private ScrollView scroll(LinearLayout content){ScrollView view=new ScrollView(this);view.setFillViewport(false);view.addView(content);return view;}
    private void render(){
        root=column();root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((v,insets)->{
            if(Build.VERSION.SDK_INT>=30){Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());v.setPadding(i.left,i.top,i.right,i.bottom);}
            else v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        setContentView(root);root.requestApplyInsets();
        LinearLayout top=column();top.setPadding(dp(14),dp(8),dp(14),dp(6));top.setBackgroundColor(BG);
        add(top,text("IKNOW KOSTCORE",22,INK,true));
        add(top,text("Локальная рабочая область · Android alpha · Offline only",12,MUTED,false));
        LinearLayout projects=row();
        for(LocalWorkspace.Project p:LocalWorkspace.Project.values()){
            LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(0,-2,1);lp.setMargins(0,0,dp(6),0);
            projects.addView(btn(p.title,p==state.active(),()->{hideKeyboard();state.selectProject(p);lastCommand="";save();render();}),lp);
        }
        add(top,projects);statusView=text(status.isEmpty()?"Готово · передачи данных нет":status,12,MUTED,false);add(top,statusView);add(root,top);
        boolean wide=getResources().getConfiguration().screenWidthDp>=600 || getResources().getConfiguration().orientation==Configuration.ORIENTATION_LANDSCAPE;
        primary=column();primary.setPadding(dp(12),dp(4),dp(12),dp(10));
        secondary=column();secondary.setPadding(dp(12),dp(4),dp(12),dp(10));
        buildComposer(primary);
        buildContext(secondary);buildImports(secondary);buildWearable(secondary);buildQueue(secondary);buildPrivacy(secondary);
        if(wide){
            LinearLayout panes=row();panes.setGravity(Gravity.TOP);
            panes.addView(scroll(primary),new LinearLayout.LayoutParams(0,-1,1.15f));
            panes.addView(scroll(secondary),new LinearLayout.LayoutParams(0,-1,1f));
            root.addView(panes,new LinearLayout.LayoutParams(-1,0,1));
        }else{
            // Same entities and action order in one scrollable column.
            add(primary,secondary);root.addView(scroll(primary),new LinearLayout.LayoutParams(-1,0,1));
        }
    }
    private void buildComposer(LinearLayout parent){
        LinearLayout c=card(parent,"Рабочий чат","Проект "+state.active().title+" · текст, источники и выбранные файлы");
        EditText message=new EditText(this);message.setHint("Задайте вопрос или сохраните заметку");message.setText(state.current().text());message.setTextSize(16);message.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE);message.setMinLines(3);message.setMaxLines(5);
        message.setFilters(new InputFilter[]{new InputFilter.LengthFilter(LocalWorkspace.MAX_TEXT)});
        message.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){state.setText(s.toString());}
            public void afterTextChanged(Editable e){}
        });
        add(c,message);gap(c,8);
        two(c,"＋ Добавить файл",()->pickMenu(),"Проверить пакет",()->review());
        add(c,text("Файлы: "+state.current().attachments().size()+"/"+LocalWorkspace.MAX_ATTACH+" · только метаданные в очереди; оригиналы не копируются",12,MUTED,false));gap(c,6);
        for(LocalWorkspace.Attachment a:state.current().attachments()){
            LinearLayout item=column();item.setPadding(dp(8),dp(8),dp(8),dp(8));item.setBackground(background(Color.rgb(248,250,255),9,Color.rgb(221,228,238)));
            add(item,text(a.name,15,INK,true));add(item,text(a.description(),11,MUTED,false));
            if(a.origin==LocalWorkspace.Origin.SIMULATOR)add(item,text("Синтетический пример, без изображения",12,MUTED,false));
            else if(!liveUris.containsKey(a.id)&&!thumbnails.containsKey(a.id))add(item,text("Для просмотра содержимого выберите файл заново",12,MUTED,false));
            two(item,"Просмотр",()->previewAttachment(a),"Убрать",()->{state.remove(a.id);liveUris.remove(a.id);thumbnails.remove(a.id);save();render();});
            add(c,item);gap(c,6);
        }
        add(c,text("Отправка внешнему чату отключена. Предпросмотр сохраняет только локальный пакет.",12,MUTED,false));
    }
    private void buildContext(LinearLayout parent){
        LinearLayout c=card(parent,"Контекст и получатель","Локальная очередь. Реальное подключение к ПК / MCP / GPT отсутствует.");
        List<LocalWorkspace.Source> sources=state.sources(state.active());
        if(sources.isEmpty())add(c,text("В этом проекте пока нет источников",14,MUTED,false));
        for(LocalWorkspace.Source s:sources){
            CheckBox box=new CheckBox(this);box.setText(s.title);box.setTextColor(INK);box.setMinHeight(dp(48));box.setChecked(state.current().selected().contains(s.id));
            box.setOnCheckedChangeListener((v,on)->{state.toggleSource(s.id,on);save();});
            add(c,box);add(c,text(s.link,11,BLUE,false));add(c,text(s.excerpt,12,MUTED,false));gap(c,5);
        }
        CheckBox links=new CheckBox(this);links.setText("Только ссылки (не включать фрагменты)");links.setChecked(state.current().linksOnly());
        links.setOnCheckedChangeListener((v,on)->{state.setLinksOnly(on);save();});add(c,links);
        add(c,text("Источники — вымышленные примеры. Связи с PC-хранилищем пока нет.",12,MUTED,false));
    }
    private void buildImports(LinearLayout parent){
        LinearLayout c=card(parent,"Снимки с ПК","JSON v1 · локальные неподтверждённые копии; не добавляются в доверенные источники или очередь отправки.");
        Button pick=btn(importBusy?"Чтение выбранного файла…":"＋ Импорт снимка JSON с ПК",true,()->chooseContextFile());
        pick.setEnabled(!importBusy);add(c,pick);gap(c,6);
        List<ContextBundle> items=state.imported();
        add(c,text(items.size()+"/"+LocalWorkspace.MAX_IMPORTS+" снимков в проекте «"+state.active().title+"»",12,MUTED,false));
        for(int i=0;i<items.size();i++){
            final int idx=i;ContextBundle bundle=items.get(i);
            add(c,text(bundle.title,15,INK,true));
            add(c,text(bundle.snapshotLabel()+"\nНе проверен · состояние при экспорте",12,MUTED,false));
            two(c,"Просмотр",()->viewImported(bundle),"Удалить",()->{
                final LocalWorkspace.Project target=state.active();
                new AlertDialog.Builder(this).setTitle("Удалить локальный снимок?")
                    .setMessage(bundle.snapshotLabel()+"\nТолько эта копия в проекте «"+target.title+"». Исходный JSON и память ПК не меняются.")
                    .setNegativeButton("Отмена",null).setPositiveButton("Удалить",(dialog,which)->{
                        List<ContextBundle> now=state.imported();
                        if(state.active()==target&&idx<now.size()&&now.get(idx)==bundle){state.removeImported(idx);save();render();}
                    }).show();
            });
        }
        add(c,text("Вставка URL и команд из импортированного текста не выполняется. Импорт не разрешает доступ к папкам, очкам, GPT или MCP.",12,MUTED,false));
    }
    private void chooseContextFile(){
        if(importBusy)return;
        hideKeyboard();
        new AlertDialog.Builder(this).setTitle("Открыть один desktop JSON")
            .setMessage("Выберите локальный файл экспорта KOSTCORE с ПК. Будет прочитано не более 128 КиБ. Содержимое покажем до копирования. Системный провайдер может быть облачным — выбирайте местный файл.")
            .setNegativeButton("Отмена",null).setPositiveButton("Выбрать файл",(dialog,which)->{
                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);
                i.setType("*/*");i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/json","text/plain","application/octet-stream"});
                i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                pendingProject=state.active();pendingRequest=IMPORT_CONTEXT;
                try{startActivityForResult(i,IMPORT_CONTEXT);}
                catch(ActivityNotFoundException e){clearPending();error("Системный выбор JSON недоступен");}
            }).show();
    }
    private void readContextFile(Uri uri,LocalWorkspace.Project requestedIn){
        if(importBusy){setStatus("Предыдущий импорт ещё проверяется");return;}
        importBusy=true;setStatus("Читаем и проверяем выбранный локальный пакет…");render();
        new Thread(()->{
            ContextBundle parsed=null;
            try(InputStream input=getContentResolver().openInputStream(uri)){parsed=ContextBundle.read(input);}
            catch(IOException|RuntimeException ignored){}
            final ContextBundle result=parsed;
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed())return;
                importBusy=false;
                if(state.active()!=requestedIn){setStatus("Проект изменился во время чтения. Выберите пакет заново.");render();return;}
                if(result==null){error("Пакет отклонён: нужен корректный UTF-8 KOSTCORE JSON v1 до 128 КиБ с логическими относительными источниками. Ничего не сохранено.");render();return;}
                setStatus("Пакет проверен по формату; данные из ПК не подтверждены");render();previewImport(result,requestedIn);
            });
        },"kostcore-selected-json").start();
    }
    private TextView inertText(String value){
        TextView v=text(value,14,INK,false);v.setAutoLinkMask(0);v.setLinksClickable(false);v.setMovementMethod(null);return v;
    }
    private void previewImport(ContextBundle bundle,LocalWorkspace.Project requestedIn){
        LinearLayout body=column();body.setPadding(dp(20),dp(8),dp(20),dp(10));
        add(body,text("Выберите локальный проект вручную. Исходное имя проекта из файла не даёт разрешений.",14,INK,true));
        final LocalWorkspace.Project[] chosen={null};
        RadioGroup targets=new RadioGroup(this);targets.setOrientation(RadioGroup.VERTICAL);
        final HashMap<Integer,LocalWorkspace.Project> targetIds=new HashMap<>();
        for(LocalWorkspace.Project p:LocalWorkspace.Project.values()){
            RadioButton radio=new RadioButton(this);radio.setId(View.generateViewId());radio.setText("Копировать в «"+p.title+"»");radio.setMinHeight(dp(48));targetIds.put(radio.getId(),p);targets.addView(radio);
        }
        add(body,targets);gap(body,6);add(body,inertText(bundle.previewText()));gap(body,8);
        add(body,text("Будет создана только копия выбранного снимка. Не импортируются полномочия, файлы, команды, подключения или права. Не отправляется в AI.",12,MUTED,false));
        AlertDialog dialog=new AlertDialog.Builder(this).setTitle("Проверить снимок с ПК")
            .setView(scroll(body)).setNegativeButton("Отмена",null).setPositiveButton("Копировать локально",null).create();
        dialog.show();Button confirm=dialog.getButton(AlertDialog.BUTTON_POSITIVE);confirm.setEnabled(false);
        targets.setOnCheckedChangeListener((g,id)->{chosen[0]=targetIds.get(id);confirm.setEnabled(chosen[0]!=null);});
        confirm.setOnClickListener(v->{
            if(chosen[0]==null||state.active()!=requestedIn){dialog.dismiss();error("Выбор проекта изменился; откройте импорт заново.");return;}
            try{
                state.confirmImport(bundle,chosen[0]);dialog.dismiss();
                if(save())setStatus("Непроверенный снимок скопирован в «"+chosen[0].title+"»; передачи нет");
                render();
            }catch(RuntimeException e){dialog.dismiss();error(e.getMessage());}
        });
    }
    private void viewImported(ContextBundle bundle){
        LinearLayout body=column();body.setPadding(dp(20),dp(8),dp(20),dp(10));
        add(body,text("Локальная копия в проекте «"+state.active().title+"»",14,INK,true));
        add(body,inertText(bundle.previewText()));
        new AlertDialog.Builder(this).setTitle("Снимок с ПК (не проверен)").setView(scroll(body)).setPositiveButton("Закрыть",null).show();
    }
    private void pickMenu(){
        hideKeyboard();
        String[] labels={"Произвольный файл","Документ","Фото","Видео","Аудио"};
        String[] types={"*/*","*/*","image/*","video/*","audio/*"};
        new AlertDialog.Builder(this).setTitle("Выберите тип вложения")
            .setItems(labels,(d,which)->{
                if(state.current().attachments().size()>=LocalWorkspace.MAX_ATTACH){error("Черновик заполнен. Уберите вложение.");return;}
                Intent i=new Intent(Intent.ACTION_OPEN_DOCUMENT);
                i.addCategory(Intent.CATEGORY_OPENABLE);i.setType(types[which]);i.addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                if(which==1)i.putExtra(Intent.EXTRA_MIME_TYPES,new String[]{"application/pdf","text/*","application/msword","application/vnd.openxmlformats-officedocument.wordprocessingml.document","application/vnd.openxmlformats-officedocument.spreadsheetml.sheet","application/vnd.ms-excel"});
                try{pendingProject=state.active();pendingRequest=PICK;startActivityForResult(i,PICK);}catch(ActivityNotFoundException e){clearPending();error("Системный выбор файла недоступен");}
            }).setNegativeButton("Отмена",null).show();
    }
    private void previewAttachment(LocalWorkspace.Attachment a){
        LinearLayout body=column();body.setPadding(dp(22),dp(8),dp(22),dp(8));
        add(body,text(a.description(),14,INK,false));
        Bitmap bitmap=thumbnails.get(a.id);
        Uri uri=liveUris.get(a.id);
        if(bitmap!=null){ImageView image=new ImageView(this);image.setImageBitmap(bitmap);image.setAdjustViewBounds(true);image.setMaxHeight(dp(220));image.setContentDescription("Локальное превью снимка");add(body,image);}
        else if(uri!=null && Build.VERSION.SDK_INT>=29 && (a.mime.startsWith("image/")||a.mime.startsWith("video/"))){
            button(body,"Загрузить локальное превью",true,()->{
                try{
                    // Explicit user action; the selected Android provider may itself be online.
                    Bitmap image=getContentResolver().loadThumbnail(uri,new Size(480,360),null);
                    if(image!=null){ImageView v=new ImageView(this);v.setImageBitmap(image);v.setAdjustViewBounds(true);v.setMaxHeight(dp(220));v.setContentDescription("Локальное превью");add(body,v);}
                    else add(body,text("Провайдер не вернул превью",12,MUTED,false));
                }catch(Exception e){add(body,text("Превью недоступно; метаданные сохранены",12,MUTED,false));}
            });
        }
        add(body,text("Никакие байты не экспортируются. Превью не сохраняется в истории. Для остальных форматов доступны метаданные.",12,MUTED,false));
        new AlertDialog.Builder(this).setTitle("Просмотр вложения").setView(scroll(body)).setPositiveButton("Закрыть",null).show();
    }
    private void review(){
        hideKeyboard();
        try{
            final LocalWorkspace.Packet snapshot=state.preview();
            new AlertDialog.Builder(this).setTitle("Проверка локального пакета")
                .setMessage(snapshot.exportText()+"\n\nПодтвердите сохранение в приватную очередь. Ничего не отправляется.")
                .setNegativeButton("Вернуться",null).setPositiveButton("Сохранить локально",(d,w)->{
                    try{state.confirm(snapshot);for(LocalWorkspace.Attachment a:snapshot.attachments){liveUris.remove(a.id);thumbnails.remove(a.id);}if(save())setStatus("Пакет сохранён локально; не отправлен");render();}
                    catch(RuntimeException e){error(e.getMessage());}
                }).show();
        }catch(RuntimeException e){error(e.getMessage());}
    }
    private void buildWearable(LinearLayout parent){
        LinearLayout c=card(parent,"Режим очков и голос","Телефон работает сам по себе. Реальный SDK очков не подключён.");
        WearableAdapter[] a=adapters();String[] labels=new String[a.length];int chosen=0;for(int i=0;i<a.length;i++){labels[i]=a[i].label();if(a[i].id().equals(wearable.id()))chosen=i;}
        Spinner choice=new Spinner(this);ArrayAdapter<String> list=new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,labels);list.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);choice.setAdapter(list);choice.setSelection(chosen,false);add(c,choice);
        TextView caps=text(wearable.status()+"\n"+wearable.capabilities().toString(),12,MUTED,false);add(c,caps);
        TextView result=text(lastCommand.isEmpty()?"Короткая карточка ответа":lastCommand,16,INK,true);add(c,result);gap(c,5);
        EditText command=new EditText(this);command.setSingleLine(true);command.setHint("Найти тайлы / прочитать кратко");command.setFilters(new InputFilter[]{new InputFilter.LengthFilter(120)});add(c,command);gap(c,5);
        choice.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener(){
            public void onItemSelected(AdapterView<?> v,View child,int i,long id){wearable=a[i];caps.setText(wearable.status()+"\n"+wearable.capabilities().toString());}
            public void onNothingSelected(AdapterView<?> v){}
        });
        button(c,"Выполнить текстовую команду (демо)",true,()->{
            hideKeyboard();if(!wearable.supports(WearableAdapter.Capability.COMMAND_PARSER)){error("Адаптер не подключён: команды недоступны");return;}
            LocalCommands.Parsed p=LocalCommands.parse(command.getText().toString());String reply;
            switch(p.kind){
                case FIND:{List<LocalWorkspace.Source> found=state.find(p.query);reply=found.isEmpty()?"В проекте совпадений нет":found.get(0).title+"\n"+found.get(0).link;if(found.size()>1)reply+="\nЕщё результатов: "+(found.size()-1);break;}
                case BRIEF:{try{LocalWorkspace.Packet pack=state.preview();reply=pack.text.isEmpty()?(pack.sources.isEmpty()?"В черновике только метаданные вложений":pack.sources.get(0).title+"\n"+pack.sources.get(0).link):pack.text.substring(0,Math.min(140,pack.text.length()));}catch(RuntimeException e){reply="Нет текста или выбранных источников";}break;}
                case CAPTURE:confirmCapture();return;
                case STOP:reply="Нет активной записи. Сбор данных остановлен.";break;
                case REPEAT:reply=lastCommand.isEmpty()?"Нет предыдущего ответа":lastCommand;break;
                default:reply="Неизвестная команда. Поддержано: найти, прочитать кратко, сделать снимок, остановить, повторить.";
            }
            lastCommand=reply;result.setText(reply);
        });
        two(c,"Снимок",()->confirmCapture(),"Стоп / нет захвата",()->{lastCommand="Нет активного захвата";setStatus(lastCommand);result.setText(lastCommand);});
        add(c,text("Голосовой сценарий моделируется текстом. Микрофон не используется. Короткие карточки — предпосылка для display glasses; голосовые ответы/транскрибация ещё не реализованы.",12,MUTED,false));
    }
    private void confirmCapture(){
        if(state.current().attachments().size()>=LocalWorkspace.MAX_ATTACH){error("Черновик заполнен");return;}
        if(wearable.supports(WearableAdapter.Capability.SYNTHETIC_PHOTO)){
            new AlertDialog.Builder(this).setTitle("Синтетический снимок").setMessage("Добавить тестовые метаданные изображения без камеры?")
                .setNegativeButton("Нет",null).setPositiveButton("Добавить",(d,w)->{wearable.syntheticPhoto(state);if(save())setStatus("Добавлен синтетический кадр");render();}).show();return;
        }
        if(!wearable.supports(WearableAdapter.Capability.PHONE_CAMERA_INTENT)){error("Этот адаптер не поддерживает снимок. Очки не подключены.");return;}
        new AlertDialog.Builder(this).setTitle("Снимок на телефоне").setMessage("Открыть системную камеру один раз? Возвращается только thumbnail, он остаётся в памяти приложения. Никакой записи в фоне.")
            .setNegativeButton("Отмена",null).setPositiveButton("Открыть камеру",(d,w)->{
                try{pendingProject=state.active();pendingRequest=CAPTURE;startActivityForResult(new Intent(MediaStore.ACTION_IMAGE_CAPTURE),CAPTURE);}
                catch(ActivityNotFoundException e){clearPending();error("Системная камера недоступна");}
            }).show();
    }
    private void buildQueue(LinearLayout parent){
        LinearLayout c=card(parent,"Локальная очередь","Сохранено, не отправлено. История только текущего проекта.");
        List<LocalWorkspace.Packet> q=state.queue();
        if(q.isEmpty())add(c,text("Нет сохранённых пакетов",14,MUTED,false));
        for(int i=0;i<q.size();i++){
            final int idx=i;LocalWorkspace.Packet p=q.get(i);
            String summary=p.text.trim();if(summary.length()>70)summary=summary.substring(0,70)+"…";
            add(c,text(summary.isEmpty()?"Пакет контекста":summary,15,INK,true));add(c,text(p.sources.size()+" источников · "+p.attachments.size()+" файлов · локально",12,MUTED,false));
            two(c,"Открыть / экспорт",()->showQueue(idx,p),"Удалить",()->new AlertDialog.Builder(this).setTitle("Удалить локальную запись?").setMessage("Только этот пакет текущего проекта. Оригиналы файлов не изменяются.").setNegativeButton("Отмена",null).setPositiveButton("Удалить",(d,w)->{List<LocalWorkspace.Packet> now=state.queue();if(idx<now.size()&&now.get(idx)==p){state.removeQueue(idx);save();render();}}).show());
        }
    }
    private void showQueue(int idx,LocalWorkspace.Packet p){
        new AlertDialog.Builder(this).setTitle("Локальный пакет").setMessage(p.exportText()+"\n\nЭкспорт сохранит этот текст и метаданные в выбранный системный документ. Выберите локальную папку; облачный провайдер может синхронизировать выбранное место.")
            .setNegativeButton("Закрыть",null).setPositiveButton("Сохранить как .txt",(d,w)->{
                List<LocalWorkspace.Packet> now=state.queue();if(idx>=now.size()||now.get(idx)!=p){error("Пакет изменился, откройте его заново");return;}
                Intent i=new Intent(Intent.ACTION_CREATE_DOCUMENT);i.addCategory(Intent.CATEGORY_OPENABLE);i.setType("text/plain");i.putExtra(Intent.EXTRA_TITLE,"kostcore-"+p.project.name().toLowerCase(Locale.ROOT)+".txt");
                pendingProject=state.active();pendingRequest=EXPORT;pendingExportIndex=idx;pendingExport=p.exportText();try{startActivityForResult(i,EXPORT);}catch(ActivityNotFoundException e){clearPending();error("Системный экспорт недоступен");}
            }).show();
    }
    private void buildPrivacy(LinearLayout parent){
        LinearLayout c=card(parent,"Приватность","Нет разрешений сети, микрофона, Bluetooth или широкого доступа к диску. Текст и метаданные хранятся в приватном файле приложения, без отдельного шифрования.");
        button(c,"Очистить этот проект",false,()->new AlertDialog.Builder(this).setTitle("Очистить локальные данные?")
            .setMessage("Удалить черновик, метаданные, очередь и импортированные снимки только этого проекта? Экспортированные копии и оригиналы файлов останутся.")
            .setNegativeButton("Отмена",null).setPositiveButton("Очистить",(d,w)->{for(LocalWorkspace.Attachment a:state.current().attachments()){liveUris.remove(a.id);thumbnails.remove(a.id);}state.clearProject();if(save())setStatus("Данные проекта очищены");render();}).show());
        if(persistenceDisabled)add(c,text("Сохранение отключено из-за повреждённого файла. Экспорт пакета доступен вручную.",13,Color.rgb(164,72,26),true));
    }
    private static String digest(String text){
        try{byte[] hash=java.security.MessageDigest.getInstance("SHA-256").digest(text.getBytes(StandardCharsets.UTF_8));StringBuilder out=new StringBuilder();for(byte b:hash)out.append(String.format(Locale.ROOT,"%02x",b&0xff));return out.toString();}
        catch(java.security.NoSuchAlgorithmException e){throw new AssertionError(e);}
    }
    private void clearPending(){pendingProject=null;pendingExport=null;pendingExportIndex=-1;pendingRequest=-1;}
    @Override protected void onActivityResult(int request,int result,Intent data){
        super.onActivityResult(request,result,data);
        if(request!=PICK && request!=CAPTURE && request!=EXPORT && request!=IMPORT_CONTEXT)return;
        if(request!=pendingRequest){setStatus("Неподтверждённый результат проигнорирован");return;}
        if(result!=RESULT_OK||data==null){clearPending();setStatus("Действие отменено");return;}
        if(pendingProject==null||pendingProject!=state.active()){clearPending();error("Проект изменился. Действие отменено.");return;}
        try{
            if(request==IMPORT_CONTEXT){
                Uri uri=data.getData();if(uri==null||!"content".equals(uri.getScheme()))throw new IOException("Недоступный документ");
                readContextFile(uri,pendingProject);
            }else if(request==PICK){
                Uri uri=data.getData();if(uri==null||!"content".equals(uri.getScheme()))throw new IOException("Недоступный документ");
                String name="Файл";long bytes=-1;
                try(Cursor c=getContentResolver().query(uri,new String[]{OpenableColumns.DISPLAY_NAME,OpenableColumns.SIZE},null,null,null)){
                    if(c!=null&&c.moveToFirst()){int n=c.getColumnIndex(OpenableColumns.DISPLAY_NAME),s=c.getColumnIndex(OpenableColumns.SIZE);if(n>=0&&!c.isNull(n))name=c.getString(n);if(s>=0&&!c.isNull(s))bytes=c.getLong(s);}
                }
                String mime=getContentResolver().getType(uri);
                LocalWorkspace.Attachment a=state.add(name,mime,bytes,LocalWorkspace.Origin.PICKER);
                liveUris.put(a.id,uri);if(save())setStatus("Метаданные добавлены, оригинал не копировался");render();
            }else if(request==CAPTURE){
                // The system camera returns at most a thumbnail in this flow; never persist image bytes.
                Object v=data.getExtras()==null?null:data.getExtras().get("data");
                if(!(v instanceof Bitmap))throw new IOException("Камера не вернула thumbnail");
                Bitmap small=(Bitmap)v;
                LocalWorkspace.Attachment a=state.add("phone-thumbnail.jpg","image/jpeg",-1,LocalWorkspace.Origin.PHONE_THUMBNAIL);
                thumbnails.put(a.id,small);if(save())setStatus("Thumbnail доступен только в памяти");render();
            }else{
                Uri uri=data.getData();if(uri==null||!"content".equals(uri.getScheme())||pendingExport==null)throw new IOException("Экспорт не подтверждён");
                try(OutputStream o=getContentResolver().openOutputStream(uri,"w")){
                    if(o==null)throw new IOException("Нет доступа к файлу");o.write(pendingExport.getBytes(StandardCharsets.UTF_8));o.flush();
                }
                setStatus("Локальный текстовый пакет записан в выбранный документ");
            }
        }catch(Exception e){error(request==EXPORT?"Экспорт не завершён: проверьте выбранный документ, он может содержать частичный текст.":"Операция недоступна. Проверьте разрешение, выбранный файл или провайдер.");}
        finally{clearPending();}
    }
}
