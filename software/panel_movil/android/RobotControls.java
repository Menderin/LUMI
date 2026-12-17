package cl.lumi.panel;

import android.app.Activity;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import org.json.*;
import java.util.UUID;
import java.util.concurrent.*;

/** Mando NUC; una sola peticion manual en vuelo, STOP por ejecutor separado. */
final class RobotControls {
    interface Transport {
        JSONObject request(String path,JSONObject body)throws Exception;
        boolean ready();
        boolean videoFresh();
    }
    private final Activity activity;
    private final Transport transport;
    private final Handler ui=new Handler(Looper.getMainLooper());
    private final ExecutorService actions=Executors.newSingleThreadExecutor();
    private final ExecutorService manual=Executors.newSingleThreadExecutor();
    private final ExecutorService stops=Executors.newSingleThreadExecutor();
    private volatile JSONObject state=new JSONObject();
    private volatile boolean inFlight=false, closed=false;
    private JSONObject ultimoEstado=new JSONObject();
    private long estadoRecibido, ultimoIntento;
    private volatile long generacionSeguimiento;
    private volatile boolean recuperacionAutomatica;
    private String sesionAutomatica="", calibracionAutomatica="";

    void cancelarRecuperacion(){recuperacionAutomatica=false;generacionSeguimiento++;}
    boolean requiereEstadoRapido(){return manualOpen||recuperacionAutomatica||iniciandoSeguimiento;}
    private boolean foreground=true, touching=false;
    private volatile boolean manualOpen=false;
    private String gesture,token,session;
    private int left=0,right=0,sequence=0;
    private final LinearLayout panel;
    private final TextView status;
    private final Button enable,calibrate;
    private final Stick stick;

    RobotControls(Activity a,LinearLayout parent,LinearLayout messages,Transport t){
        activity=a;transport=t;
        Button open=button(parent,"Control manual");
        panel=new LinearLayout(a);panel.setOrientation(1);panel.setVisibility(View.GONE);parent.addView(panel);
        open.setOnClickListener(v->{
            boolean show=panel.getVisibility()!=View.VISIBLE;
            panel.setVisibility(show?View.VISIBLE:View.GONE);manualOpen=show;
            if(!show){release();return;}
            cancelarRecuperacion();
            if(transport.ready()&&!state.optString("modo").equals("manual")) action("/api/control/modo",body("modo","manual"));
        });
        status=new TextView(a);status.setTextColor(0xfff0faf6);status.setText("Control detenido");
        status.setTextSize(14);status.setPadding(0,dp(6),0,dp(6));messages.addView(status);
        enable=button(panel,"Habilitar mando");
        enable.setOnClickListener(v->action("/api/control/habilitar",new JSONObject()));
        stick=new Stick(a);panel.addView(stick,new LinearLayout.LayoutParams(-1,dp(164)));
        LinearLayout rotations=new LinearLayout(a);panel.addView(rotations);
        hold(button(rotations,"↶ Eje"),-1,1);
        hold(button(rotations,"Eje ↷"),1,-1);
        Button stop=button(parent,"DETENER ROBOT");stop.setTextColor(0xffa51c30);
        stop.setOnClickListener(v->stop());
        calibrate=button(parent,"Recalibrar distancia · 1,5 m");
        calibrate.setOnClickListener(v->{cancelarRecuperacion();release();action("/api/calibracion-distancia",body("accion","iniciar"));});
        ui.post(tick);
    }
    private int dp(int x){return Math.round(x*activity.getResources().getDisplayMetrics().density);}
    private Button button(LinearLayout parent,String text){
        Button b=new Button(activity);b.setText(text);b.setAllCaps(false);b.setMinHeight(dp(48));
        b.setContentDescription(text);
        if(parent.getOrientation()==LinearLayout.HORIZONTAL)parent.addView(b,new LinearLayout.LayoutParams(0,-2,1));
        else parent.addView(b,new LinearLayout.LayoutParams(-1,-2));
        return b;
    }
    private JSONObject body(String k,Object v){JSONObject o=new JSONObject();try{o.put(k,v);}catch(JSONException ignored){}return o;}
    private JSONObject envelope(JSONObject b)throws JSONException{
        b.put("id",UUID.randomUUID().toString());
        b.put("sesion_control",state.optString("sesion_control"));return b;
    }
    void update(JSONObject root){
        ultimoEstado=root;estadoRecibido=SystemClock.elapsedRealtime();
        JSONObject next=root.optJSONObject("control");
        state=next!=null?next:new JSONObject();
        boolean ready=transport.ready()&&state.optBoolean("disponible");
        enable.setEnabled(ready&&state.optString("modo").equals("manual")&&!state.optBoolean("habilitado"));
        JSONObject d=root.optJSONObject("distancia");
        String fase=root.optString("estado");
        boolean aruco=d!=null && "aruco".equals(d.optString("fuente_distancia"));
        calibrate.setVisibility(aruco?View.GONE:View.VISIBLE);
        calibrate.setEnabled(ready && d!=null && !d.optBoolean("calibrando") &&
            (fase.equals("listo") || fase.equals("perdido") || fase.equals("siguiendo")));
        if(recuperacionAutomatica && (!sesionAutomatica.equals(state.optString("sesion_control")) ||
            d==null || !calibracionAutomatica.equals(d.optString("calibracion_id")) ||
            "manual".equals(state.optString("modo")) ||
            !("siguiendo".equals(fase)||"perdido".equals(fase))))cancelarRecuperacion();
        JSONObject b=state.optJSONObject("base");
        String applied=b==null?"Sin estado de la ESP":("ROS: "+state.optInt("izquierda")+" / "+state.optInt("derecha")+
            "\nESP: "+b.optInt("applied_left")+" / "+b.optInt("applied_right")+
            ("none".equals(b.optString("bridge_fault"))?"":" · "+b.optString("bridge_fault"))+
            (b.optBoolean("dry_run")?" · sin potencia":""));
        String armado=state.optBoolean("habilitado")?(state.optBoolean("rearme_confirmado")?
            "Habilitado · rearme confirmado":"Habilitando · esperando ESP"):"Deshabilitado";
        String causa=state.isNull("motivo_desarme")?"":("\nÚltimo desarme: "+state.optString("motivo_desarme"));
        String marker=aruco?"\nArUco ID "+d.optInt("marker_id")+" · "+d.optString("motivo_distancia")+"\nReferencia: lente–tarjeta":"";
        String distance=d==null?"":("\nDistancia: "+(d.optBoolean("distancia_m_valida")?String.format(java.util.Locale.US,"%.2f m",d.optDouble("distancia_m")):(d.isNull("altura_referencia_px")?d.optString("mensaje"):d.optString("motivo_distancia")))+
            (d.optBoolean("distancia_validada")?" · validada":" · sin validación física"));
        status.setText(state.optString("modo","detenido")+" · "+armado+" · "+state.optString("intencion",state.optString("motivo","Control ROS no disponible"))+"\n"+applied+causa+distance+marker+(recuperacionAutomatica?"\nRecuperacion automatica activa":"")+
            (state.optBoolean("ensayo_elevado")?"\nENSAYO: ruedas elevadas":"")+
            (d!=null&&d.optBoolean("calibrando")?"\nCalibrando: permanece quieto a 1,5 m":""));
        if(touching&&(!ready||!state.optBoolean("habilitado")||!state.optString("rearme_id").equals(token))) release();
    }
    private volatile boolean iniciandoSeguimiento;
    boolean controlVisible(){return manualOpen;}
    boolean puedeRearmarSeguimiento(){return state.optBoolean("disponible")&&!state.optBoolean("habilitado");}
    void follow(String accion){
        if(iniciandoSeguimiento)return;
        if(!state.optBoolean("disponible")){
            Toast.makeText(activity,"Control ROS sin estado vigente. Espera la conexión y vuelve a pulsar.",Toast.LENGTH_LONG).show();
            return;
        }
        iniciandoSeguimiento=true;
        final long generacion=generacionSeguimiento;
        release();
        actions.execute(()->{
            try{
                if(!accion.equals("rearmar"))transport.request("/api/enrolamiento",body("accion",accion));
                JSONObject c=null;
                long fin=SystemClock.elapsedRealtime()+2500;
                while(SystemClock.elapsedRealtime()<fin){
                    JSONObject root=transport.request("/api/estado",null);
                    c=root.optJSONObject("control");
                    if(c!=null&&c.optString("vision_estado").equals("siguiendo"))break;
                    Thread.sleep(100);
                }
                if(c==null||!c.optString("vision_estado").equals("siguiendo"))throw new Exception("Esperando identidad vigente en ROS");
                JSONObject root=transport.request("/api/estado",null);
                JSONObject distance=root.optJSONObject("distancia");
                if(distance==null||(!distance.optBoolean("calibracion_disponible")&&distance.isNull("altura_referencia_px")))
                    throw new Exception("Sin referencia: enrola quieto a 1,5 m o pulsa Recalibrar");
                if(c.optString("perfil").equals("potencia")&&!c.optBoolean("ensayo_elevado")&&!distance.optBoolean("distancia_validada"))
                    throw new Exception("Para ruedas elevadas inicia el NUC con --ensayo-elevado; en suelo falta validar distancia");
                JSONObject modo=body("modo","seguimiento");modo.put("id",UUID.randomUUID().toString());modo.put("sesion_control",c.getString("sesion_control"));
                if(generacion!=generacionSeguimiento)return;
                transport.request("/api/control/modo",modo);
                JSONObject h=body("id",UUID.randomUUID().toString());h.put("sesion_control",c.getString("sesion_control"));
                if(generacion!=generacionSeguimiento)return;
                // Habilitar y STOP comparten orden FIFO. STOP invalida la generacion primero.
                stops.submit(()->{
                    if(generacion==generacionSeguimiento)transport.request("/api/control/habilitar",h);
                    return null;
                }).get();
                final String sesion=c.getString("sesion_control");
                final String calibracion=distance.optString("calibracion_id");
                final boolean usaAruco="aruco".equals(distance.optString("fuente_distancia"));
                ui.post(()->{
                    if(generacion!=generacionSeguimiento){stop("boton_detener");return;}
                    recuperacionAutomatica=usaAruco;
                    sesionAutomatica=sesion;calibracionAutomatica=calibracion;
                });
            }catch(Exception e){ui.post(()->{stop("error_seguimiento");Toast.makeText(activity,e.getMessage(),Toast.LENGTH_LONG).show();});}
            finally{ui.post(()->iniciandoSeguimiento=false);}
        });
    }
    private void action(String path,JSONObject body){
        if(!transport.ready())return;
        try{envelope(body);}catch(JSONException e){return;}
        actions.execute(()->{try{transport.request(path,body);}catch(Exception e){ui.post(()->Toast.makeText(activity,e.getMessage(),Toast.LENGTH_LONG).show());}});
    }
    private void begin(int i,int d){
        if(!transport.ready()||!transport.videoFresh()||!state.optBoolean("habilitado")||!state.optBoolean("rearme_confirmado")||!state.optString("modo").equals("manual"))return;
        if(!touching){gesture=UUID.randomUUID().toString();sequence=0;token=state.optString("rearme_id");session=state.optString("sesion_control");touching=true;}
        int limit=state.optInt("limite_pwm",600);left=i*limit;right=d*limit;
    }
    private JSONObject manualBody(int i,int d)throws JSONException{
        JSONObject o=new JSONObject();o.put("id",UUID.randomUUID().toString());o.put("sesion_control",session);
        o.put("rearme_id",token);o.put("gesto",gesture);o.put("seq",++sequence);
        o.put("izquierda",i);o.put("derecha",d);return o;
    }
    private void release(){
        if(!touching)return;
        touching=false;left=right=0;
        try{JSONObject o=manualBody(0,0);stops.execute(()->{try{transport.request("/api/control/manual",o);}catch(Exception ignored){}});}catch(JSONException ignored){}
    }
    void stop(){stop("boton_detener");}
    void stop(String origen){
        cancelarRecuperacion();
        if(closed)return;
        release();
        if(!transport.ready())return;
        JSONObject o=new JSONObject();try{envelope(o);o.put("origen",origen);}catch(JSONException ignored){}
        stops.execute(()->{try{transport.request("/api/control/parar",o);}catch(Exception ignored){}});
    }
    private void intentarRecuperacion(){
        if(!recuperacionAutomatica||iniciandoSeguimiento||!foreground)return;
        long ahora=SystemClock.elapsedRealtime();
        if(ahora-estadoRecibido>=350||ahora-ultimoIntento<100||!transport.ready()||!transport.videoFresh())return;
        JSONObject d=ultimoEstado.optJSONObject("distancia");
        String motivo=state.optString("motivo");
        boolean perdidaVisual="objetivo_perdido_o_ambiguo".equals(motivo)||"objetivo_perdido".equals(motivo);
        if(!perdidaVisual||!"perdido".equals(state.optString("modo"))||state.optBoolean("habilitado")||
           !"perdido".equals(ultimoEstado.optString("estado"))||ultimoEstado.optInt("coincidencias_reencuentro")<3||
           d==null||!d.optBoolean("distancia_m_valida"))return;
        double distancia=d.optDouble("distancia_m"),instantanea=d.optDouble("distancia_instantanea_m");
        if(!Double.isFinite(distancia)||!Double.isFinite(instantanea)||
           Math.min(distancia,instantanea)<=1.2||Math.max(distancia,instantanea)>2.2)return;
        ultimoIntento=ahora;
        follow("reanudar");
    }
    private final Runnable tick=new Runnable(){public void run(){
        intentarRecuperacion();
        if(foreground&&touching){
            if(!transport.ready()){stop("conexion_no_disponible");}
            else if(!transport.videoFresh()){stop("video_no_reciente");}
            else if(!inFlight){
                try{
                    final JSONObject o=manualBody(left,right);final String g=gesture;inFlight=true;
                    manual.execute(()->{try{transport.request("/api/control/manual",o);}catch(Exception e){ui.post(()->{if(touching&&g.equals(gesture)){stop("error_mando");Toast.makeText(activity,e.getMessage(),Toast.LENGTH_SHORT).show();}});}
                        finally{inFlight=false;}});
                }catch(JSONException ignored){stop("error_mando");}
            }
        }
        if(foreground)ui.postDelayed(this,100);
    }};
    private void hold(Button b,int i,int d){b.setOnTouchListener((v,e)->{
        if(e.getActionMasked()==MotionEvent.ACTION_DOWN){begin(i,d);return true;}
        if(e.getActionMasked()==MotionEvent.ACTION_UP||e.getActionMasked()==MotionEvent.ACTION_CANCEL){release();v.performClick();return true;}
        return true;
    });}
    void pause(){stop("app_segundo_plano");foreground=false;ui.removeCallbacks(tick);}
    void resume(){foreground=true;ui.removeCallbacks(tick);ui.post(tick);}
    void close(){if(closed)return;pause();closed=true;actions.shutdownNow();manual.shutdownNow();stops.shutdown();}
    private final class Stick extends View {
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);float x=0,y=0;
        Stick(Activity a){super(a);setContentDescription("Joystick manual. Arriba avanzar, abajo retroceder, lados curva. Soltar detiene.");}
        protected void onDraw(Canvas c){
            float cx=getWidth()/2f,cy=getHeight()/2f,r=Math.min(cx,cy)*.8f;
            p.setColor(0xffc9ded4);c.drawCircle(cx,cy,r,p);
            p.setColor(0xff285d4a);c.drawCircle(cx+x*r*.65f,cy+y*r*.65f,r*.3f,p);
        }
        public boolean onTouchEvent(MotionEvent e){
            getParent().requestDisallowInterceptTouchEvent(true);
            if(e.getActionMasked()==MotionEvent.ACTION_UP||e.getActionMasked()==MotionEvent.ACTION_CANCEL){x=y=0;release();invalidate();performClick();return true;}
            if(e.getActionMasked()==MotionEvent.ACTION_DOWN||e.getActionMasked()==MotionEvent.ACTION_MOVE){
                float r=Math.min(getWidth(),getHeight())*.4f;
                x=Math.max(-1,Math.min(1,(e.getX()-getWidth()/2f)/r));
                y=Math.max(-1,Math.min(1,(e.getY()-getHeight()/2f)/r));
                if(Math.max(Math.abs(x),Math.abs(y))<.2f)release();
                else if(Math.abs(y)>=Math.abs(x))begin(y<0?1:-1,y<0?1:-1);
                else begin(x<0?0:1,x<0?1:0);
                invalidate();return true;
            }
            return true;
        }
        public boolean performClick(){super.performClick();return true;}
    }
}
