package cl.lumi.panel;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.graphics.*;
import android.net.*;
import android.os.*;
import android.provider.Settings;
import android.util.Base64;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.*;

/** Banco NUC de vision. Esta actividad no contiene transporte de motores. */
public class VisionActivity extends Activity {
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final ExecutorService frames=Executors.newSingleThreadExecutor();
    private final ExecutorService commands=Executors.newSingleThreadExecutor();
    private volatile long epoch;
    private volatile boolean connected, foreground;
    private volatile Network wifi;
    private volatile String base="http://10.42.0.1:8080";
    private boolean busy, reviewMode, enrollmentOpen, reviewSeen;
    private TextView status, detail, notice;
    private Button connect, enroll, capture, confirm, repeat, cancel, follow, review;
    private LinearLayout enrollment, drawer, viewPanel, controlPanel, automaticPanel;
    private TextView summary, connectionLabel, stopNotice, enrollmentHint;
    private Button selectPerson, manualTab, automaticTab;
    private String openPanel="";
    private boolean manualMode;
    private View diagnostics;
    private VideoWorkspace workspace;
    private View navigationPane;
    private LinearLayout modeTabs;
    private Button panelClose;
    private JSONArray paginasRevision;
    private int paginaRevision;
    private Button siguienteRevision;
    private SnapshotView video;
    private NativeWebRtc rtc;
    private RobotControls robotControls;
    private boolean robotOperational=false;
    private volatile long lastJpegFrame;
    private volatile boolean rtcMode=true, selecting;
    private Button videoMode;
    private String phase="desconectado";
    private final VideoFrameStats displayStats=new VideoFrameStats();
    private final LatestFrameSlot<VideoUpdate> pendingVideo=new LatestFrameSlot<>();
    private long frameLoadMs;
    private long lastVideoLog;
    private final ControlWifiPower wifiPower=new ControlWifiPower();
    private String videoFormat="JPEG/JSON";
    private static final class FrameRouteUnavailable extends IOException {}
    private static final class VideoUpdate {
        final long generation,loadMs;
        final JSONObject snapshot;
        final Bitmap bitmap;
        final String error;
        VideoUpdate(long generation,long loadMs,JSONObject snapshot,Bitmap bitmap,String error){
            this.generation=generation;this.loadMs=loadMs;this.snapshot=snapshot;this.bitmap=bitmap;this.error=error;
        }
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().setStatusBarColor(LumiUi.BG);getWindow().setNavigationBarColor(LumiUi.BG);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR|View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        base=getPreferences(0).getString("nuc_url",base);
        VideoWorkspace root=new VideoWorkspace(this);workspace=root;
        root.setBackgroundColor(LumiUi.BG);setContentView(root);
        root.setOnApplyWindowInsetsListener((view,insets)->{
            view.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());return insets;
        });root.requestApplyInsets();
        ScrollView infoScroll=new ScrollView(this);root.addView(infoScroll,new LinearLayout.LayoutParams(0,-1));
        LinearLayout information=new LinearLayout(this);information.setOrientation(1);
        information.setPadding(dp(12),dp(8),dp(12),dp(8));infoScroll.addView(information);
        TextView brand=label(information,"LUMI",20,LumiUi.BLUE);brand.setTypeface(null,Typeface.BOLD);
        connectionLabel=label(information,"Sin conexión",14,LumiUi.MUTED);
        LinearLayout camera=new LinearLayout(this);camera.setOrientation(1);
        root.addView(camera,new LinearLayout.LayoutParams(0,-1));
        rtcMode=getPreferences(0).getBoolean("webrtc",true);rtc=new NativeWebRtc(this);video=new SnapshotView();
        rtc.setSizeListener(()->{if(!selecting&&!reviewMode)workspace.setAspect(rtc.aspectRatio());});
        FrameLayout viewport=new FrameLayout(this);viewport.setBackgroundColor(0xff101b24);
        viewport.addView(rtc.view(),new FrameLayout.LayoutParams(-1,-1));
        viewport.addOnLayoutChangeListener((w,l,t,r,b,ol,ot,or,ob)->rtc.fit());
        viewport.addView(video,new FrameLayout.LayoutParams(-1,-1));camera.addView(viewport,new LinearLayout.LayoutParams(-1,0,1));
        summary=label(information,"Conéctate al robot para ver la cámara",18,LumiUi.INK);
        notice=label(information,"",14,LumiUi.AMBER);notice.setVisibility(View.GONE);
        stopNotice=label(information,"",14,LumiUi.RED);stopNotice.setVisibility(View.GONE);

        drawer=new LinearLayout(this);drawer.setOrientation(1);drawer.setBackgroundColor(LumiUi.WHITE);
        drawer.setPadding(dp(12),dp(6),dp(12),dp(6));drawer.setVisibility(View.GONE);
        panelClose=LumiUi.button(this,drawer,"Cerrar panel","close");panelClose.setOnClickListener(w->showPanel(""));
        ScrollView drawerScroll=new ScrollView(this);drawer.addView(drawerScroll,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout contents=new LinearLayout(this);contents.setOrientation(1);drawerScroll.addView(contents);
        viewPanel=new LinearLayout(this);viewPanel.setOrientation(1);contents.addView(viewPanel);
        label(viewPanel,"Ver tu robot",20,LumiUi.INK);
        LumiUi.button(this,viewPanel,"Elegir Wi-Fi","wifi").setOnClickListener(w->{disconnect();startActivity(new Intent(Settings.ACTION_WIFI_SETTINGS));});
        connect=button(viewPanel,"Conectar al robot");connect.setOnClickListener(w->{if(connected)disconnect();else connect();});
        Button settings=button(viewPanel,"Ajustes de conexión");
        LinearLayout settingsPanel=new LinearLayout(this);settingsPanel.setOrientation(1);settingsPanel.setVisibility(View.GONE);viewPanel.addView(settingsPanel);
        settings.setOnClickListener(w->settingsPanel.setVisibility(settingsPanel.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE));
        button(settingsPanel,"Dirección del NUC").setOnClickListener(w->address());
        videoMode=button(settingsPanel,rtcMode?"Vídeo: WebRTC":"Vídeo: JPEG");
        videoMode.setOnClickListener(w->{disconnect();rtcMode=!rtcMode;getPreferences(0).edit().putBoolean("webrtc",rtcMode).apply();
            videoMode.setText(rtcMode?"Vídeo: WebRTC":"Vídeo: JPEG");videoVisibility();showNotice("Pulsa Conectar para usar "+(rtcMode?"WebRTC":"JPEG"));refreshNotice();});
        Button details=button(viewPanel,"Detalles técnicos");
        LinearLayout messages=new LinearLayout(this);messages.setOrientation(1);messages.setVisibility(View.GONE);viewPanel.addView(messages);diagnostics=messages;
        details.setOnClickListener(w->diagnostics.setVisibility(diagnostics.getVisibility()==View.VISIBLE?View.GONE:View.VISIBLE));
        status=label(messages,"Sin conexión",14,LumiUi.INK);detail=label(messages,"",14,LumiUi.MUTED);
        controlPanel=new LinearLayout(this);controlPanel.setOrientation(1);contents.addView(controlPanel);
        LinearLayout tabs=new LinearLayout(this);modeTabs=tabs;controlPanel.addView(tabs);
        manualTab=button(tabs,"Manual");automaticTab=button(tabs,"Auto");automaticTab.setContentDescription("Modo automático");
        manualTab.setOnClickListener(w->chooseControlMode(true));automaticTab.setOnClickListener(w->chooseControlMode(false));
        automaticPanel=new LinearLayout(this);automaticPanel.setOrientation(1);controlPanel.addView(automaticPanel);
        LinearLayout menu=automaticPanel;
        enroll=button(menu,"Enrolar persona");
        enroll.setOnClickListener(v->{
            enrollmentOpen=!enrollmentOpen;
            enrollment.setVisibility(enrollmentOpen?View.VISIBLE:View.GONE);
            if(enrollmentOpen && (phase.equals("espera") || phase.equals("fallo"))) action("iniciar");
        });
        enrollment=new LinearLayout(this); enrollment.setOrientation(1);
        menu.addView(enrollment); enrollment.setVisibility(View.GONE);
        enrollmentHint=label(enrollment,"Selecciona tu recuadro y sigue las instrucciones de captura.",14,LumiUi.MUTED);
        selectPerson=button(enrollment,"Seleccionar por número");selectPerson.setOnClickListener(v->choosePerson());
        capture=button(enrollment,"Comenzar captura"); capture.setOnClickListener(v->action("capturar"));
        review=button(enrollment,"Ver recortes"); review.setOnClickListener(v->toggleReview());
        siguienteRevision=button(enrollment,"Siguiente pagina de recortes");
        siguienteRevision.setOnClickListener(v->{
            if(paginasRevision==null||paginaRevision+1>=paginasRevision.length())return;
            try{
                paginaRevision++;
                video.show(decode(paginasRevision.getJSONObject(paginaRevision)),null);
                reviewSeen=paginaRevision==paginasRevision.length()-1;
                showNotice("Pagina "+(paginaRevision+1)+" / "+paginasRevision.length());buttons();
            }catch(Exception error){showNotice(error.getMessage());}
        });
        confirm=button(enrollment,"Confirmar enrolamiento"); confirm.setOnClickListener(v->action("confirmar"));
        repeat=button(enrollment,"Nuevo enrolamiento"); repeat.setOnClickListener(v->action("repetir"));
        cancel=button(enrollment,"Cancelar"); cancel.setOnClickListener(v->action("cancelar"));
        follow=button(menu,"Iniciar seguimiento visual");
        follow.setOnClickListener(v->{String accion=robotOperational&&phase.equals("siguiendo")?"rearmar":phase.equals("perdido")?"reanudar":"iniciar_seguimiento";
            if(robotOperational && robotControls!=null)robotControls.follow(accion);
            else action(accion);});
        robotControls=new RobotControls(this,controlPanel,messages,stopNotice,new RobotControls.Transport(){
            public JSONObject request(String path,JSONObject body)throws Exception{
                return VisionActivity.this.request(path,body,wifi,base);
            }
            public boolean ready(){return connected&&foreground&&!phase.equals("reconectando")&&!phase.equals("conectando");}
            public boolean videoFresh(){return rtcMode?rtc.fresh():SystemClock.elapsedRealtime()-lastJpegFrame<500;}
        });
        LinearLayout rail=new LinearLayout(this);rail.setOrientation(1);rail.setPadding(dp(8),dp(6),dp(8),dp(6));
        rail.setBackgroundColor(LumiUi.WHITE);root.addView(rail,new LinearLayout.LayoutParams(0,-1));
        ScrollView railScroll=new ScrollView(this);navigationPane=railScroll;rail.addView(railScroll,new LinearLayout.LayoutParams(-1,0,1));
        LinearLayout navigation=new LinearLayout(this);navigation.setOrientation(1);railScroll.addView(navigation);
        LumiUi.button(this,navigation,"Ver tu robot","view").setOnClickListener(w->showPanel(openPanel.equals("view")?"":"view"));
        LumiUi.button(this,navigation,"Controla tu robot","control").setOnClickListener(w->showPanel(openPanel.equals("control")?"":"control"));
        String version="0.10.13";try{version=getPackageManager().getPackageInfo(getPackageName(),0).versionName;}catch(Exception ignored){}
        label(navigation,"LUMI "+version,14,LumiUi.MUTED);
        rail.addView(drawer,new LinearLayout.LayoutParams(-1,0,1));
        Button globalStop=LumiUi.button(this,rail,"Detener robot","stop");globalStop.setTextColor(LumiUi.WHITE);
        globalStop.setBackgroundTintList(android.content.res.ColorStateList.valueOf(LumiUi.RED));
        globalStop.setOnClickListener(w->robotControls.stop());
        renderMode();videoVisibility();buttons();
    }

    private void showPanel(String name){
        if(panelClose.getParent()!=null)((ViewGroup)panelClose.getParent()).removeView(panelClose);
        if(name.equals("control")){
            panelClose.setText("");panelClose.setContentDescription("Cerrar panel");
            modeTabs.addView(panelClose,0,new LinearLayout.LayoutParams(dp(48),dp(48)));
        }else{
            panelClose.setText("Cerrar panel");drawer.addView(panelClose,0,new LinearLayout.LayoutParams(-1,-2));
        }
        openPanel=name;drawer.setVisibility(name.isEmpty()?View.GONE:View.VISIBLE);
        navigationPane.setVisibility(name.isEmpty()?View.VISIBLE:View.GONE);
        viewPanel.setVisibility(name.equals("view")?View.VISIBLE:View.GONE);
        controlPanel.setVisibility(name.equals("control")?View.VISIBLE:View.GONE);
        if(!name.equals("control")&&robotControls!=null)robotControls.hideManualGesture();
    }
    private void chooseControlMode(boolean manual){
        if(manual==manualMode)return;
        robotControls.selectMode(manual,()->{manualMode=manual;renderMode();buttons();});
    }
    private void renderMode(){
        automaticPanel.setVisibility(manualMode?View.GONE:View.VISIBLE);
        robotControls.showManual(manualMode);
        manualTab.setTypeface(null,manualMode?Typeface.BOLD:Typeface.NORMAL);
        automaticTab.setTypeface(null,manualMode?Typeface.NORMAL:Typeface.BOLD);
        manualTab.setSelected(manualMode);automaticTab.setSelected(!manualMode);
    }
    private void showNotice(String text){notice.setText(text);refreshNotice();}
    private void refreshNotice(){notice.setVisibility(notice.length()==0?View.GONE:View.VISIBLE);}
    @Override public void onBackPressed(){if(!openPanel.isEmpty())showPanel("");else super.onBackPressed();}

    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView label(LinearLayout parent,String text,int size,int color){
        TextView t=new TextView(this);t.setText(text);t.setTextSize(size);t.setTextColor(color);
        t.setPadding(0,dp(4),0,dp(4));parent.addView(t);return t;
    }
    private Button button(LinearLayout parent,String text){
        return LumiUi.button(this,parent,text,null);
    }
    private Network wifiNetwork(){
        ConnectivityManager cm=(ConnectivityManager)getSystemService(CONNECTIVITY_SERVICE);
        for(Network n:cm.getAllNetworks()){
            NetworkCapabilities c=cm.getNetworkCapabilities(n);
            if(c!=null && c.hasTransport(NetworkCapabilities.TRANSPORT_WIFI))return n;
        }
        return null;
    }
    private void address(){
        EditText input=new EditText(this);input.setSingleLine();input.setImeOptions(android.view.inputmethod.EditorInfo.IME_FLAG_NO_EXTRACT_UI);input.setText(base);
        new AlertDialog.Builder(this).setTitle("Dirección del NUC").setMessage("IP del NUC en su Wi-Fi y puerto 8080")
            .setView(input).setPositiveButton("Guardar",(d,w)->{
                String candidate=input.getText().toString().trim();
                if(!candidate.startsWith("http://"))candidate="http://"+candidate;
                try{
                    URL u=new URL(candidate);
                    if(!u.getProtocol().equals("http") || u.getHost().isEmpty() || !u.getPath().isEmpty())
                        throw new Exception();
                    disconnect();base=candidate;
                    getPreferences(0).edit().putString("nuc_url",base).apply();
                    showNotice("Dirección guardada: "+base);
                }catch(Exception error){showNotice("Dirección inválida. Ejemplo: http://10.42.0.1:8080");}
            }).setNegativeButton("Cancelar",null).show();
    }
    private void connect(){
        wifi=wifiNetwork();
        if(wifi==null){showNotice("Primero conéctate al Wi-Fi del NUC desde Ajustes.");return;}
        if(!rtcMode)wifiPower.acquire(this);
        connected=true; long generation=++epoch;
        connectionLabel.setText("  Conectando…");phase="conectando";connect.setText("Desconectar");showNotice("Conectando a "+base);buttons();
        frames.execute(()->poll(generation));
    }
    private void disconnect(){
        robotOperational=false;
        if(connectionLabel!=null)connectionLabel.setText("  Sin conexión");
        if(robotControls!=null)robotControls.stop("desconexion_app");
        wifiPower.release();
        if(rtc!=null)rtc.stop();
        connected=false;epoch++;busy=false;reviewMode=false;reviewSeen=false;phase="desconectado";
        if(video!=null){video.clear();videoVisibility();}
        if(connect!=null){connect.setText("Conectar al robot");status.setText("Sin conexión");buttons();}
    }
    private JSONObject request(String path,JSONObject body,Network network,String address)throws Exception{
        long requestStart=SystemClock.elapsedRealtime();
        if(network==null)throw new IOException("No hay red Wi-Fi seleccionada");
        HttpURLConnection c=(HttpURLConnection)network.openConnection(new URL(address+path));
        c.setConnectTimeout(path.startsWith("/api/control/")?700:2000);
        c.setReadTimeout(path.startsWith("/api/control/")?900:path.equals("/api/webrtc/offer")?15000:path.startsWith("/api/vision/frame")?1200:5000);
        c.setUseCaches(false);
        boolean responseRead=false;
        try{
            if(body!=null){
                c.setRequestMethod("POST");c.setDoOutput(true);
                c.setRequestProperty("Content-Type","application/json");
                byte[] bytes=body.toString().getBytes(StandardCharsets.UTF_8);
                c.setFixedLengthStreamingMode(bytes.length);
                try(OutputStream out=c.getOutputStream()){out.write(bytes);}
            }
            int code=c.getResponseCode();
            long headersAt=SystemClock.elapsedRealtime();
            InputStream raw=code<400?c.getInputStream():c.getErrorStream();
            if(raw==null)throw new IOException("HTTP "+code);
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            try(InputStream in=raw){byte[] buffer=new byte[8192];int n;
                while((n=in.read(buffer))!=-1){out.write(buffer,0,n);if(out.size()>4*1024*1024)throw new IOException("Respuesta demasiado grande");}}
            responseRead=true; // Cuerpo leido y cerrado: permitir reutilizacion de conexion HTTP/1.1.
            long bodyAt=SystemClock.elapsedRealtime();
            JSONObject response;
            if(path.equals("/api/vision/frame.jpg") && code==404)throw new FrameRouteUnavailable();
            if(path.equals("/api/vision/frame.jpg") && code==200){
                String metadata=c.getHeaderField("X-Lumi-Metadata");
                if(metadata==null)throw new IOException("Imagen sin metadatos de selección");
                response=new JSONObject(metadata);
                response.put("_jpeg_bytes",out.toByteArray());
            }else response=new JSONObject(new String(out.toByteArray(),StandardCharsets.UTF_8));
            if(path.startsWith("/api/vision/frame") && bodyAt-lastVideoLog>=2000){
                lastVideoLog=bodyAt;
                android.util.Log.d("LUMI_VIDEO","cabeceras_ms="+(headersAt-requestStart)+
                    " cuerpo_ms="+(bodyAt-headersAt)+" json_ms="+(SystemClock.elapsedRealtime()-bodyAt)+" bytes="+out.size());
            }
            if(code>=400)throw new IOException(response.optString("error","HTTP "+code));
            return response;
        }finally{if(!responseRead)c.disconnect();}
    }
    private Bitmap decode(JSONObject response)throws Exception{
        Object raw=response.opt("_jpeg_bytes");
        byte[] bytes=raw instanceof byte[]?(byte[])raw:Base64.decode(response.getString("jpeg"),Base64.DEFAULT);
        Bitmap b=BitmapFactory.decodeByteArray(bytes,0,bytes.length);
        if(b==null)throw new IOException("Imagen inválida");return b;
    }
    private void deliver(VideoUpdate next){
        if(pendingVideo.offer(next))ui.post(()->{
            VideoUpdate current=pendingVideo.take();
            if(current==null||current.generation!=epoch||!connected)return;
            if(current.error!=null){
                if(robotControls!=null)robotControls.stop("error_estado_app");
                connectionLabel.setText("  Reconectando…");summary.setText("Conexión interrumpida");phase="reconectando";status.setText("Reconectando al NUC…");
                showNotice(current.error+" · Reintentando por Wi-Fi");video.clear();buttons();refreshNotice();return;
            }
            frameLoadMs=current.loadMs;
            videoFormat=current.snapshot.optString("_formato_video","JPEG/JSON");
            update(current.snapshot.optJSONObject("estado"));
            if(!reviewMode && current.bitmap!=null){lastJpegFrame=SystemClock.elapsedRealtime();video.show(current.bitmap,current.snapshot);}
            videoVisibility();
        });
    }
    private void poll(long generation){
        long lastWifiCheck=0;
        boolean binary=true;
        while(connected && foreground && generation==epoch){
            long start=SystemClock.elapsedRealtime();
            boolean success=false;
            try{
                Network current=wifi;
                if(current==null || start-lastWifiCheck>=1000){
                    Network available=wifiNetwork();
                    if(current==null || available==null || !current.equals(available))current=available;
                    lastWifiCheck=start;wifi=current;
                }
                if(current==null)throw new IOException("Wi-Fi desconectado");
                if(rtcMode && !selecting){
                    JSONObject state=request("/api/estado",null,current,base);
                    if(!state.optString("servidor").equals("lumi-vision-nuc-v1"))
                        throw new IOException("Este destino no es el servidor de visión del NUC");
                    JSONObject message=new JSONObject();message.put("estado",state);
                    message.put("_formato_video","WebRTC VP8");
                    deliver(new VideoUpdate(generation,SystemClock.elapsedRealtime()-start,message,null,null));
                    Thread.sleep(robotControls!=null&&robotControls.requiereEstadoRapido()?100:500);continue;
                }
                // Imagen y recuadros del mismo instante para seleccionar sin desfase.
                JSONObject frame;
                try{frame=request(binary?"/api/vision/frame.jpg":"/api/vision/frame",null,current,base);}
                catch(FrameRouteUnavailable error){
                    binary=false;
                    frame=request("/api/vision/frame",null,current,base);
                }
                final String format=binary?"JPEG binario":"JPEG/JSON";
                JSONObject state=frame.optJSONObject("estado");
                if(state==null || !state.optString("servidor").equals("lumi-vision-nuc-v1"))
                    throw new IOException("Este destino no es el servidor de visión del NUC");
                frame.getString("frame_id");
                Bitmap bitmap=decode(frame);
                frame.remove("_jpeg_bytes");frame.remove("jpeg");
                frame.put("_formato_video",format);
                long load=SystemClock.elapsedRealtime()-start;
                deliver(new VideoUpdate(generation,load,frame,bitmap,null));
                success=true;
            }catch(Exception error){
                deliver(new VideoUpdate(generation,0,null,null,
                    error.getMessage()!=null?error.getMessage():"No se pudo recibir la imagen"));
            }
            long wait=VideoFrameStats.waitMillis(start,SystemClock.elapsedRealtime(),success);
            try{if(wait>0)Thread.sleep(wait);}catch(InterruptedException error){return;}
        }
    }
    private void update(JSONObject state){
        if(state==null)return;
        phase=state.optString("estado");
        robotOperational=state.optBoolean("ros_operativo");
        selecting=phase.equals("seleccionando")||phase.equals("seleccionado");
        if(rtcMode && connected && state.optBoolean("webrtc") && rtc.needsRestart())startRtc();
        status.setText(phase+" · "+state.optString("mensaje"));
        if(rtcMode){
            detail.setText(String.format(java.util.Locale.getDefault(),
                "%s · NUC: %.1f FPS / %.0f ms · WebRTC: %.1f FPS recibidos\n%s · Movimiento restringido",
                state.optString("metodo"),state.optDouble("fps"),state.optDouble("procesamiento_ms"),rtc.fps(),
                state.optBoolean("webrtc")?rtc.state():"Reinicia el servidor con --webrtc"));
        }else detail.setText(String.format(java.util.Locale.getDefault(),
            "%s · NUC: %.1f FPS / %.0f ms · App: %.1f FPS · Carga: %d ms\nMovimiento restringido · JPEG",
            state.optString("metodo"),state.optDouble("fps"),state.optDouble("procesamiento_ms"),
            displayStats.fps(SystemClock.elapsedRealtime()),frameLoadMs));
        int segundos=(int)Math.ceil(state.optDouble("segundos_restantes"));
        showNotice(phase.equals("preparando")?state.optString("mensaje")+" · "+segundos+" s":
            phase.equals("enrolando")?state.optString("mensaje")+" · "+segundos+" s restantes":
            phase.equals("revision")?(reviewMode?"Recortes: página "+(paginaRevision+1)+" / "+(paginasRevision==null?1:paginasRevision.length()):"Revisa identidad y vistas en todos los recortes antes de confirmar."):
            phase.equals("seleccionando")?"Toca el recuadro de la persona que quieres enrolar.":"");
        if(!phase.equals("revision")){reviewSeen=false;if(reviewMode){reviewMode=false;review.setText("Ver recortes");}}
        if(robotControls!=null){robotControls.update(state);
            if(robotOperational){detail.setText(detail.getText().toString().replace("Movimiento restringido","Control ROS"));
                JSONObject ctrl=state.optJSONObject("control");
                detail.append("\n"+(ctrl==null?"Sin supervisor":ctrl.optString("modo","detenido")));}}
        detail.append("\nHistograma: "+state.optString("perfil_histograma","clasico"));
        JSONObject retroControl=state.optJSONObject("control");
        detail.append("\nRetroceso ArUco: "+(retroControl!=null&&retroControl.optBoolean("retroceso_aruco")?"habilitado en NUC":"desactivado"));
        connectionLabel.setText("  Conectado");
        JSONObject distance=state.optJSONObject("distancia"),control=state.optJSONObject("control");
        String readable=phase.equals("perdido")?"Buscando objetivo":phase.equals("siguiendo")?"Siguiendo":
            phase.equals("listo")?"Listo":phase.equals("enrolando")?"Enrolando":phase.equals("preparando")?"Preparando captura":
            phase.equals("revision")?"Revisar enrolamiento":phase.equals("seleccionando")?"Selecciona una persona":"Detenido";
        if(control!=null && "manual".equals(control.optString("modo")))readable="Control manual";
        else if(phase.equals("siguiendo") && control!=null && !"seguimiento".equals(control.optString("modo")))readable="Seguimiento pausado";
        String measurement=distance==null?"Sin medida de distancia":distance.optBoolean("distancia_m_valida")?
            String.format(java.util.Locale.getDefault(),"%.2f m",distance.optDouble("distancia_m")):
            "Sin distancia: "+distance.optString("motivo_distancia","sin medida").replace('_',' ');
        if(control!=null && control.optBoolean("retroceso_activo") && control.optInt("izquierda")<0 && control.optInt("derecha")<0){
            readable="Retroceso por proximidad";
            JSONObject proximity=distance==null?null:distance.optJSONObject("aruco_proximidad");
            if(proximity!=null && proximity.optBoolean("valida"))measurement=String.format(java.util.Locale.getDefault(),"ArUco: %.2f m",proximity.optDouble("distancia_m"));
        }
        summary.setText(readable+"  ·  "+measurement);
        String alert=notice.getText().toString();
        if(control!=null){
            if(control.optBoolean("ensayo_elevado"))alert+=(alert.isEmpty()?"":"\n")+"Ensayo: ruedas elevadas";
            String reason=control.optString("motivo","");
            if(!reason.isEmpty()&&!reason.equals("operador")&&!reason.equals("parada")&&!reason.equals("ninguno")&&
               !reason.equals("none")&&!reason.equals("manual_vigente")&&!reason.equals("seguimiento_vigente"))
                alert+=(alert.isEmpty()?"":"\n")+control.optString("intencion","Detenido")+": "+reason.replace('_',' ');
        }
        if(!state.isNull("error"))alert+=(alert.isEmpty()?"":"\n")+state.optString("error");
        showNotice(alert);refreshNotice();videoVisibility();buttons();
    }
    private void videoVisibility(){
        if(rtc==null||video==null)return;
        boolean live=rtcMode&&!selecting&&!reviewMode;
        if(live)workspace.setAspect(rtc.aspectRatio());
        rtc.visible(live);video.setVisibility(live?View.GONE:View.VISIBLE);
    }
    private void startRtc(){
        final Network network=wifi;final String address=base;
        rtc.start(new NativeWebRtc.Signaling(){
            public JSONObject offer(JSONObject body)throws Exception{return request("/api/webrtc/offer",body,network,address);}
            public void close(String session)throws Exception{
                JSONObject body=new JSONObject();body.put("sesion",session);request("/api/webrtc/cerrar",body,network,address);
            }
        });
    }
    private void buttons(){
        boolean ready=connected && !busy && !phase.equals("conectando") && !phase.equals("reconectando");
        enroll.setEnabled(ready);capture.setEnabled(ready&&phase.equals("seleccionado"));
        confirm.setEnabled(ready&&phase.equals("revision")&&reviewSeen);
        review.setEnabled(ready&&phase.equals("revision"));
        siguienteRevision.setVisibility(reviewMode?View.VISIBLE:View.GONE);
        siguienteRevision.setEnabled(ready&&reviewMode&&paginasRevision!=null&&paginaRevision+1<paginasRevision.length());
        repeat.setEnabled(ready);cancel.setEnabled(ready);
        enrollmentHint.setVisibility(selecting?View.VISIBLE:View.GONE);
        selectPerson.setVisibility(selecting?View.VISIBLE:View.GONE);
        capture.setVisibility(phase.equals("seleccionado")?View.VISIBLE:View.GONE);
        review.setVisibility(phase.equals("revision")?View.VISIBLE:View.GONE);
        confirm.setVisibility(phase.equals("revision")?View.VISIBLE:View.GONE);
        repeat.setVisibility((phase.equals("fallo")||phase.equals("revision")||phase.equals("listo")||phase.equals("perdido"))?View.VISIBLE:View.GONE);
        cancel.setVisibility((selecting||phase.equals("preparando")||phase.equals("enrolando")||phase.equals("revision"))?View.VISIBLE:View.GONE);
        follow.setVisibility((phase.equals("listo")||phase.equals("perdido")||phase.equals("siguiendo"))?View.VISIBLE:View.GONE);
        refreshNotice();
        follow.setEnabled(ready&&(phase.equals("listo")||phase.equals("perdido")||
            (phase.equals("siguiendo")&&robotOperational&&robotControls!=null&&robotControls.puedeRearmarSeguimiento())));
        follow.setText(robotOperational?((phase.equals("perdido")||phase.equals("siguiendo"))?"Reanudar seguimiento del robot":"Iniciar seguimiento del robot"):
            (phase.equals("perdido")?"Reanudar seguimiento visual":"Iniciar seguimiento visual"));
    }
    private void choosePerson(){
        if(!connected||busy||video.snapshot==null||reviewMode||
            (!phase.equals("seleccionando")&&!phase.equals("seleccionado"))){
            showNotice("Pulsa Enrolar y espera los recuadros de la cámara.");return;
        }
        final JSONObject image=video.snapshot;
        JSONArray boxes=image.optJSONArray("cajas");
        if(boxes==null||boxes.length()==0){showNotice("Todavía no hay personas detectadas.");return;}
        String[] labels=new String[boxes.length()];
        for(int i=0;i<labels.length;i++)labels[i]="Persona "+(i+1);
        new AlertDialog.Builder(this).setTitle("Persona en esta imagen").setItems(labels,(d,index)->{
            try{JSONObject body=new JSONObject();body.put("frame_id",image.getString("frame_id"));
                body.put("candidato",index);send("/api/vision/seleccionar",body);
            }catch(JSONException error){showNotice("Espera una nueva imagen.");}
        }).setNegativeButton("Cancelar",null).show();
    }
    private void action(String name){
        if(robotControls!=null)robotControls.cancelarRecuperacion();
        try{JSONObject body=new JSONObject();body.put("accion",name);send("/api/enrolamiento",body);}
        catch(JSONException error){showNotice(error.getMessage());}
    }
    private void send(String path,JSONObject body){
        if(!connected || busy)return;
        busy=true;buttons();long generation=epoch;Network network=wifi;String address=base;
        commands.execute(()->{
            String failure=null;
            try{request(path,body,network,address);}catch(Exception error){failure=error.getMessage();}
            final String result=failure;
            ui.post(()->{if(generation!=epoch)return;busy=false;buttons();
                if(result!=null){showNotice(result);Toast.makeText(this,result,Toast.LENGTH_LONG).show();}});
        });
    }
    private void toggleReview(){
        if(reviewMode){reviewMode=false;review.setText("Ver recortes");videoVisibility();buttons();return;}
        if(!connected||busy)return;
        busy=true;buttons();long generation=epoch;Network network=wifi;String address=base;
        commands.execute(()->{
            try{
                JSONObject image=request("/api/vision/revision",null,network,address);
                Bitmap bitmap=decode(image);
                ui.post(()->{if(generation!=epoch)return;busy=false;reviewMode=true;
                    paginasRevision=image.optJSONArray("paginas");paginaRevision=0;
                    reviewSeen=paginasRevision==null||paginasRevision.length()<=1;
                    videoVisibility();video.show(bitmap,null);review.setText("Volver a cámara");buttons();});
            }catch(Exception error){ui.post(()->{if(generation!=epoch)return;busy=false;buttons();showNotice(error.getMessage());});}
        });
    }
    @Override protected void onResume(){super.onResume();foreground=true;if(robotControls!=null)robotControls.resume();}
    @Override protected void onPause(){if(robotControls!=null)robotControls.pause();foreground=false;disconnect();super.onPause();}
    @Override protected void onDestroy(){disconnect();if(robotControls!=null)robotControls.close();frames.shutdownNow();commands.shutdownNow();rtc.release();super.onDestroy();}

    private class SnapshotView extends View {
        private Bitmap bitmap;
        private JSONObject snapshot;
        private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
        SnapshotView(){super(VisionActivity.this);setBackgroundColor(0xff081412);
            setContentDescription("Cámara del NUC. Toca un recuadro para seleccionar a la persona.");}
        void clear(){bitmap=null;snapshot=null;displayStats.reset();invalidate();}
        void show(Bitmap b,JSONObject data){bitmap=b;snapshot=data;
            if(b!=null&&(!rtcMode||selecting||reviewMode))workspace.setAspect(b.getWidth()/(float)b.getHeight());invalidate();}
        @Override protected void onDraw(Canvas canvas){
            super.onDraw(canvas);if(bitmap==null)return;
            FrameMapping map=new FrameMapping(bitmap.getWidth(),bitmap.getHeight(),getWidth(),getHeight());
            canvas.save();canvas.translate(map.left,map.top);canvas.scale(map.scale,map.scale);
            paint.setStyle(Paint.Style.FILL);paint.setColor(Color.WHITE);paint.setFilterBitmap(true);
            canvas.drawBitmap(bitmap,0,0,paint);
            if(snapshot!=null){
                displayStats.record(snapshot.optString("frame_id",null),SystemClock.elapsedRealtime());
                JSONArray boxes=snapshot.optJSONArray("cajas");
                if(boxes!=null)for(int i=0;i<boxes.length();i++){
                    JSONArray b=boxes.optJSONArray(i);if(b==null)continue;
                    int selected=snapshot.optInt("seleccionado",-1),target=snapshot.optInt("objetivo",-1);
                    paint.setColor(i==target?0xff32e889:i==selected?0xff66dbff:0xffffcc55);
                    paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(3);
                    canvas.drawRect((float)b.optDouble(0),(float)b.optDouble(1),(float)b.optDouble(2),(float)b.optDouble(3),paint);
                    paint.setStyle(Paint.Style.FILL);paint.setTextSize(18);
                    canvas.drawText("Persona "+(i+1),(float)b.optDouble(0),Math.max(20,(float)b.optDouble(1)-5),paint);
                }
            }
            canvas.restore();
        }
        @Override public boolean onTouchEvent(MotionEvent event){
            if(event.getAction()!=MotionEvent.ACTION_UP)return true;
            performClick();
            if(bitmap==null||snapshot==null||reviewMode||busy)return true;
            if(!phase.equals("seleccionando")&&!phase.equals("seleccionado"))return true;
            float[] point=new FrameMapping(bitmap.getWidth(),bitmap.getHeight(),getWidth(),getHeight())
                .imagePoint(event.getX(),event.getY());
            if(point==null)return true;
            JSONArray boxes=snapshot.optJSONArray("cajas");int chosen=-1;
            if(boxes!=null)for(int i=0;i<boxes.length();i++){
                JSONArray b=boxes.optJSONArray(i);if(b==null)continue;
                if(point[0]>=b.optDouble(0)&&point[0]<=b.optDouble(2)&&point[1]>=b.optDouble(1)&&point[1]<=b.optDouble(3)){
                    if(chosen!=-1){showNotice("Recuadros superpuestos: separa a las personas antes de seleccionar.");return true;}
                    chosen=i;
                }
            }
            if(chosen<0){showNotice("Toca dentro de un recuadro.");return true;}
            try{
                JSONObject body=new JSONObject();body.put("frame_id",snapshot.getString("frame_id"));body.put("candidato",chosen);
                send("/api/vision/seleccionar",body);
            }catch(JSONException error){showNotice("Espera la siguiente imagen e inténtalo otra vez.");}
            return true;
        }
        @Override public boolean performClick(){super.performClick();return true;}
    }
}
