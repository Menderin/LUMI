package cl.lumi.panel;

/** Geometry in pixels, independent of Android, shared by measurement and tests. */
final class VideoLayout {
    final int information,video,sidebar,verticalMargin;
    VideoLayout(int width,int height,float density,float aspect){
        verticalMargin=Math.max(1,Math.round(height*.03f));
        int preferred=Math.round(Math.max(248,Math.min(340,width/density*.34f))*density);
        sidebar=Math.min(preferred,Math.max(1,width-Math.round(160*density)));
        int minimumInfo=Math.min(Math.round(128*density),Math.max(1,(width-sidebar)/2));
        video=Math.max(1,Math.min(Math.round((height-verticalMargin*2)*aspect),width-sidebar-minimumInfo));
        information=Math.max(1,width-sidebar-video);
    }
}
