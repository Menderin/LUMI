package cl.lumi.panel;
public final class VideoLayoutTest {
    static void check(int w,int h,float density){
        VideoLayout l=new VideoLayout(w,h,density,.75f);
        if(l.information+l.video+l.sidebar!=w)throw new AssertionError("Width not conserved");
        if(Math.abs(l.verticalMargin-h*.03)>1)throw new AssertionError("Margin not 3 percent");
        int expected=Math.round((h-2*l.verticalMargin)*.75f);
        if(l.video!=expected)throw new AssertionError("Video not full height");
        if(l.sidebar<248*density-1)throw new AssertionError("Sidebar too narrow");
    }
    public static void main(String[] args){
        check(2400,954,2.625f);check(1280,624,2f);
        VideoLayout landscape=new VideoLayout(1280,624,2f,4f/3);
        if(landscape.video<=0||landscape.information<128*2)throw new AssertionError("Landscape overflow");
        System.out.println("VideoLayout: 3% margins, full portrait height, wider sidebar and width conservation OK");
    }
}
