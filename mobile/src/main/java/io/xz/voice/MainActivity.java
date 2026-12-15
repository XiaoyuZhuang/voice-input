package io.xz.voice;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.widget.*;
import java.io.OutputStream;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import javax.net.ssl.*;
import org.json.JSONObject;

public class MainActivity extends Activity {
    private SharedPreferences prefs;
    private TextView status;
    private EditText input;
    private Button scan, send;
    private String[] pair;

    private Button gallery;
    private static final int MINT = 0xff65f2c4;
    private int dp(int n) { return Math.round(n * getResources().getDisplayMetrics().density); }

    private Button button(String text, int color, int bg) {
        Button b = new Button(this);
        b.setText(text);
        b.setTextSize(15);
        b.setTextColor(color);
        b.setBackground(shape(bg, 16));
        b.setPadding(dp(8), 0, dp(8), 0);
        b.setStateListAnimator(null);
        return b;
    }

    private android.graphics.drawable.GradientDrawable shape(int bg, int radius) {
        android.graphics.drawable.GradientDrawable d = new android.graphics.drawable.GradientDrawable();
        d.setCornerRadius(dp(radius));
        d.setColor(bg);
        return d;
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("computer", MODE_PRIVATE);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(dp(20), dp(16), dp(20), dp(16));
        panel.setBackgroundColor(Color.BLACK);
        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        ImageView icon = new ImageView(this);
        icon.setImageResource(R.drawable.wave);
        header.addView(icon, dp(54), dp(54));
        TextView title = new TextView(this);
        title.setText("语音输入");
        title.setTextSize(24);
        title.setTypeface(android.graphics.Typeface.DEFAULT_BOLD);
        title.setTextColor(Color.WHITE);
        header.addView(title);
        panel.addView(header);
        status = new TextView(this);
        status.setPadding(dp(4), dp(4), 0, dp(14));
        status.setTextColor(0xffb8c5c2);
        panel.addView(status);
        LinearLayout row = new LinearLayout(this);
        scan = button("扫码配对", MINT, 0xff112b24);
        scan.setOnClickListener(v -> {
            try { startActivityForResult(new Intent(this, Scanner.class), 10); }
            catch (RuntimeException e) { status.setText("无法打开相机，请从图片识别"); }
        });
        gallery = button("从图片识别", Color.WHITE, 0xff1b1c1e);
        gallery.setOnClickListener(v -> {
            try { startActivityForResult(new Intent(Intent.ACTION_GET_CONTENT)
                    .setType("image/*").addCategory(Intent.CATEGORY_OPENABLE), 11); }
            catch (RuntimeException e) { status.setText("无法打开图片选择器"); }
        });
        row.addView(scan, new LinearLayout.LayoutParams(0, dp(48), 1));
        row.addView(new Space(this), dp(10), 1);
        row.addView(gallery, new LinearLayout.LayoutParams(0, dp(48), 1));
        panel.addView(row);
        input = new EditText(this);
        input.setId(100);
        input.setGravity(Gravity.TOP | Gravity.START);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        input.setHint("点击这里，用输入法的麦克风说话");
        input.setHintTextColor(0xff909a98);
        input.setTextColor(Color.WHITE);
        input.setTextSize(17);
        input.setPadding(dp(16), dp(14), dp(16), dp(14));
        android.graphics.drawable.GradientDrawable border = shape(Color.BLACK, 18);
        border.setStroke(dp(1), 0xff303634);
        input.setBackground(border);
        LinearLayout.LayoutParams area = new LinearLayout.LayoutParams(-1, 0, 1);
        area.setMargins(0,dp(16),0,dp(16));
        panel.addView(input, area);
        send = button("发送到电脑", Color.BLACK, MINT);
        send.setOnClickListener(v -> submit());
        panel.addView(send, -1, dp(54));
        setContentView(panel);
        showPair(prefs.getString("qr", ""));
    }

    private void showPair(String qr) {
        String[] p = qr.split("[|]", -1);
        if (p.length == 4 && p[0].equals("VI1") &&
            android.util.Patterns.IP_ADDRESS.matcher(p[1]).matches() &&
            p[1].matches("(192[.]168|10|172[.](1[6-9]|2[0-9]|3[01]))[.][0-9.]+") &&
            p[2].matches("[0-9a-f]{64}") && p[3].matches("[0-9a-f]{48}")) {
            pair = p;
            prefs.edit().putString("qr", qr).apply();
            status.setText("电脑  " + p[1]);
        } else {
            status.setText(qr.isEmpty() ? "连接同一局域网后，扫描电脑端二维码" : "二维码无效，请重新扫描");
        }
        send.setAlpha(pair == null ? 0.45f : 1f);
        scan.setText(pair == null ? "扫码配对" : "重新扫码");
        send.setEnabled(pair != null);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        if (result != RESULT_OK || data == null) return;
        if (request == 10 && data.hasExtra("qr")) showPair(data.getStringExtra("qr"));
        if (request != 11 || data.getData() == null) return;
        android.net.Uri uri = data.getData();
        if (!"content".equals(uri.getScheme())) return;
        status.setText("正在识别图片…");
        scan.setEnabled(false);
        gallery.setEnabled(false);
        send.setEnabled(false);
        new Thread(() -> {
            try {
                android.graphics.BitmapFactory.Options opt = new android.graphics.BitmapFactory.Options();
                opt.inJustDecodeBounds = true;
                try (java.io.InputStream in = getContentResolver().openInputStream(uri)) {
                    android.graphics.BitmapFactory.decodeStream(in, null, opt);
                }
                opt.inJustDecodeBounds = false;
                opt.inSampleSize = 1;
                while (Math.max(opt.outWidth,opt.outHeight) / opt.inSampleSize > 2048) opt.inSampleSize *= 2;
                try (java.io.InputStream in = getContentResolver().openInputStream(uri)) {
                    android.graphics.Bitmap b = android.graphics.BitmapFactory.decodeStream(in, null, opt);
                    int w=b.getWidth(), h=b.getHeight();
                    int[] pixels = new int[w*h];
                    b.getPixels(pixels,0,w,0,0,w,h);
                    b.recycle();
                    String qr = Scanner.decode(new com.google.zxing.RGBLuminanceSource(w,h,pixels));
                    runOnUiThread(() -> showPair(qr));
                }
            } catch (Exception ex) {
                runOnUiThread(() -> status.setText("未识别到二维码，请裁剪后重试"));
            } finally {
                runOnUiThread(() -> {
                    gallery.setEnabled(true);
                    scan.setEnabled(true);
                    send.setEnabled(pair != null);
                });
            }
        }).start();
    }

    private void submit() {
        String text = input.getText().toString();
        if (text.trim().isEmpty()) { input.setError("请先输入文字"); return; }
        send.setEnabled(false);
        scan.setEnabled(false);
        gallery.setEnabled(false);
        status.setText("正在发送…");
        new Thread(() -> {
            try {
                int code = transmit(pair, text);
                runOnUiThread(() -> {
                    if (code == 204) {
                        status.setText("已发送到 " + pair[1]);
                        if (input.getText().toString().equals(text)) input.setText("");
                    } else status.setText(code == 413 ? "文字太长，请分段发送" : "发送失败，请重新扫码");
                });
            } catch (Exception ex) {
                runOnUiThread(() -> status.setText("连接失败，请检查电脑端和网络，或重新扫码"));
            } finally {
                runOnUiThread(() -> { send.setEnabled(true); scan.setEnabled(true); gallery.setEnabled(true); });
            }
        }).start();
    }

    // The QR code supplies the trusted certificate fingerprint for this specific PC.
    private static int transmit(String[] p, String text) throws Exception {
        X509TrustManager pin = new X509TrustManager() {
            public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
            public void checkClientTrusted(X509Certificate[] chain, String type) throws CertificateException {
                throw new CertificateException();
            }
            public void checkServerTrusted(X509Certificate[] chain, String type) throws CertificateException {
                try {
                    chain[0].checkValidity();
                    byte[] hash = MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded());
                    StringBuilder hex = new StringBuilder();
                    for (byte b : hash) hex.append(String.format("%02x", b & 255));
                    if (!hex.toString().equals(p[2])) throw new CertificateException();
                } catch (Exception ex) { throw new CertificateException(ex); }
            }
        };
        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, new TrustManager[]{pin}, null);
        URL url = new URL("https://" + p[1] + ":18763/input");
        HttpsURLConnection conn = (HttpsURLConnection)url.openConnection(Proxy.NO_PROXY);
        try {
            conn.setSSLSocketFactory(tls.getSocketFactory());
            conn.setHostnameVerifier((host, session) -> host.equals(p[1]));
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(5000);
            conn.setReadTimeout(5000);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Authorization", "Bearer " + p[3]);
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setDoOutput(true);
            byte[] body = new JSONObject().put("text", text).toString().getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(body.length);
            try (OutputStream out = conn.getOutputStream()) { out.write(body); }
            return conn.getResponseCode();
        } finally { conn.disconnect(); }
    }
}
