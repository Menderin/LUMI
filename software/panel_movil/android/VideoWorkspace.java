package cl.lumi.panel;

import android.app.Activity;
import android.widget.LinearLayout;

/** Information / full-height image / controls. Opening controls never resizes video. */
final class VideoWorkspace extends LinearLayout {
    private float aspect=.75f;
    VideoWorkspace(Activity activity){super(activity);setOrientation(HORIZONTAL);}
    void setAspect(float value){
        if(value>0 && (!Float.isNaN(value)&&!Float.isInfinite(value)) && Math.abs(value-aspect)>.001f){aspect=value;requestLayout();}
    }
    @Override protected void onMeasure(int widthSpec,int heightSpec){
        if(getChildCount()==3){
            int w=Math.max(1,MeasureSpec.getSize(widthSpec)-getPaddingLeft()-getPaddingRight());
            int h=Math.max(1,MeasureSpec.getSize(heightSpec)-getPaddingTop()-getPaddingBottom());
            VideoLayout layout=new VideoLayout(w,h,getResources().getDisplayMetrics().density,aspect);
            int[] widths={layout.information,layout.video,layout.sidebar};
            for(int i=0;i<3;i++){
                LinearLayout.LayoutParams p=(LinearLayout.LayoutParams)getChildAt(i).getLayoutParams();
                p.width=widths[i];p.weight=0;
            }
            getChildAt(1).setPadding(0,layout.verticalMargin,0,layout.verticalMargin);
        }
        super.onMeasure(widthSpec,heightSpec);
    }
}
