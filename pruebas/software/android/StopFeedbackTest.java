package cl.lumi.panel;
public final class StopFeedbackTest {
    static void equal(String want,String got){if(!want.equals(got))throw new AssertionError(got);}
    public static void main(String[] args){
        StopFeedback s=new StopFeedback();
        s.request(100,true);s.observe(110,true,true,false,false,0,0);
        equal("Parada solicitada…",s.message(110)); // Old report cannot acknowledge HTTP STOP.
        s.acknowledged(120);s.observe(130,false,true,false,false,0,0);
        equal("Parada solicitada…",s.message(130));
        s.observe(140,true,true,false,true,0,0);equal("Parada solicitada…",s.message(140));
        s.observe(150,true,true,false,false,0,2);equal("Parada solicitada…",s.message(150));
        s.observe(160,true,true,false,false,0,0);equal("Robot detenido",s.message(160));
        s.observe(170,true,true,true,true,0,0);equal("",s.message(170));
        s.request(200,false);equal("Parada sin confirmar. Revisa la conexión.",s.message(200));
        s.request(300,true);s.acknowledged(310);equal("Parada sin confirmar. Revisa la conexión.",s.message(3300));
        s.request(4000,true);s.failed();equal("Parada sin confirmar. Revisa la conexión.",s.message(4010));
        if(!StopFeedback.healthyBridge("supervisor_detenido")||!StopFeedback.healthyBridge("none")||
            StopFeedback.healthyBridge("supervisor_caducado"))throw new AssertionError("Bridge stale accepted");
        System.out.println("StopFeedback: ACK + fresh telemetry, fault, disconnect and timeout OK");
    }
}
