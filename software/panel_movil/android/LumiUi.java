package cl.lumi.panel;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.*;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.widget.*;

/** Shared native controls. No transport or robot state lives here. */
final class LumiUi {
    static final int BG=0xfff3f5f7, WHITE=0xffffffff, INK=0xff172b3a,
        BLUE=0xff167db7, RED=0xffb42332, AMBER=0xff946200, MUTED=0xff506473;
    static int dp(Activity a,int value){return Math.round(value*a.getResources().getDisplayMetrics().density);}
    static Button button(Activity a,LinearLayout parent,String title,String icon){
        Button b=new Button(a);b.setText(title);b.setAllCaps(false);b.setTextSize(14);
        b.setMinHeight(dp(a,48));b.setMinimumHeight(dp(a,48));b.setGravity(Gravity.CENTER_VERTICAL|Gravity.START);
        b.setPadding(dp(a,12),dp(a,5),dp(a,10),dp(a,5));b.setContentDescription(title);
        b.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{}},new int[]{0xff677580,INK}));
        b.setBackgroundTintList(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{android.R.attr.state_pressed},new int[]{}},new int[]{0xffe7ebef,0xffcde7f5,0xffedf5fa}));
        if(icon!=null){Drawable d=new LineIcon(a,icon);b.setCompoundDrawables(d,null,null,null);b.setCompoundDrawablePadding(dp(a,8));}
        LinearLayout.LayoutParams p=parent.getOrientation()==LinearLayout.HORIZONTAL?
            new LinearLayout.LayoutParams(0,-2,1):new LinearLayout.LayoutParams(-1,-2);
        p.topMargin=dp(a,3);p.bottomMargin=dp(a,3);parent.addView(b,p);return b;
    }
    static GradientDrawable background(Activity a,int color){
        GradientDrawable d=new GradientDrawable();d.setColor(color);d.setCornerRadius(dp(a,8));return d;
    }
    private static final class LineIcon extends Drawable {
        final Paint p=new Paint(Paint.ANTI_ALIAS_FLAG);final String kind;
        LineIcon(Activity a,String k){kind=k;setBounds(0,0,dp(a,20),dp(a,20));}
        public void draw(Canvas c){c.save();c.translate(getBounds().left,getBounds().top);c.scale(getBounds().width()/24f,getBounds().height()/24f);
            p.setColor(BLUE);p.setStrokeWidth(1.8f);p.setStyle(Paint.Style.STROKE);p.setStrokeCap(Paint.Cap.ROUND);p.setStrokeJoin(Paint.Join.ROUND);
            if(kind.equals("view")){c.drawRoundRect(2,5,22,19,3,3,p);c.drawCircle(12,12,4,p);}
            else if(kind.equals("control")){c.drawRoundRect(2,6,22,19,4,4,p);c.drawLine(6,12,12,12,p);c.drawLine(9,9,9,15,p);c.drawCircle(17,11,1,p);}
            else if(kind.equals("stop")){p.setColor(WHITE);c.drawRoundRect(5,5,19,19,2,2,p);}
            else if(kind.equals("close")){c.drawLine(6,6,18,18,p);c.drawLine(18,6,6,18,p);}
            else if(kind.equals("wifi")){c.drawArc(2,3,22,23,225,90,false,p);c.drawArc(6,8,18,20,225,90,false,p);c.drawCircle(12,17,1,p);}
            else {c.drawCircle(12,12,9,p);c.drawLine(12,8,12,13,p);c.drawPoint(12,17,p);}
            c.restore();}
        public void setAlpha(int alpha){p.setAlpha(alpha);}public void setColorFilter(ColorFilter f){p.setColorFilter(f);}public int getOpacity(){return PixelFormat.TRANSLUCENT;}
    }
}
