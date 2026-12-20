package tw.nt5.localaivideo;

import android.app.Activity;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.TextView;

public final class MainActivity extends Activity {
    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        TextView status = new TextView(this);
        status.setId(android.R.id.text1);
        status.setGravity(Gravity.CENTER);
        status.setTextSize(20);
        status.setText(R.string.launch_status);
        setContentView(status);
    }
}
