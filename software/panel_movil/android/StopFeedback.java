package cl.lumi.panel;

/** STOP needs a fresh, disarmed ESP report after its HTTP acknowledgement. */
final class StopFeedback {
    private long requestedAt, acknowledgedAt;
    private int state; // 0 idle, 1 pending, 2 confirmed, 3 unconfirmed
    void request(long now,boolean connected){requestedAt=now;acknowledgedAt=-1;state=connected?1:3;}
    void acknowledged(long now){if(state==1)acknowledgedAt=now;}
    void failed(){if(state==1)state=3;}
    void clear(){state=0;}
    static boolean healthyBridge(String reason){return "none".equals(reason)||"supervisor_detenido".equals(reason);}
    void observe(long now,boolean fresh,boolean available,boolean enabled,boolean armed,int left,int right){
        if(state==2 && enabled)state=0;
        if(state!=1)return;
        if(acknowledgedAt>=0 && now>acknowledgedAt && fresh && available && !enabled && !armed && left==0 && right==0)state=2;
        else if(now-requestedAt>=3000)state=3;
    }
    String message(long now){if(state==1 && now-requestedAt>=3000)state=3;
        return state==1?"Parada solicitada…":state==2?"Robot detenido":state==3?"Parada sin confirmar. Revisa la conexión.":"";}
    boolean pending(){return state==1;}
}
