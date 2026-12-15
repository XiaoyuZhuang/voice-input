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
        header.addView(new Space(this), new LinearLayout.LayoutParams(0, 1, 1));
        autoSend = new Switch(this);
        autoSend.setText("自动发送 · 1 秒");
        autoSend.setTextSize(13);
        autoSend.setTextColor(0xffcfddd9);
        autoSend.setSwitchPadding(dp(6));
        autoSend.setMinHeight(dp(48));
        autoSend.setChecked(prefs.getBoolean("autoSend", false));
        autoSend.setOnCheckedChangeListener((v, checked) -> {
            cancelSend();
            prefs.edit().putBoolean("autoSend", checked).apply();
            Toast.makeText(this, checked ? "停止输入 1 秒后自动发送" : "已切换为手动发送",
                    Toast.LENGTH_SHORT).show();
        });
        header.addView(autoSend);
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
        input.addTextChangedListener(new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {}
            public void onTextChanged(CharSequence s, int start, int before, int count) {}
            public void afterTextChanged(android.text.Editable s) {
                if (!internalEdit) changed();
            }
        });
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

    private Switch autoSend;
    private boolean foreground, internalEdit;
    private final android.os.Handler timer = new android.os.Handler(android.os.Looper.getMainLooper());
    private long lastChange;

    private boolean composing() {
        return android.view.inputmethod.BaseInputConnection.getComposingSpanStart(input.getText()) >= 0;
    }

    private final Runnable delayedSend = new Runnable() {
        @Override public void run() {
            if (!foreground || !autoSend.isChecked() || pair == null ||
                    input.getText().toString().trim().isEmpty()) return;
            // Some keyboards finish composition by removing a span without editing text.
            long now = android.os.SystemClock.uptimeMillis();
            if (composing()) {
                lastChange = now;
                timer.postDelayed(this, 100);
            } else if (now - lastChange < 1000) {
                timer.postDelayed(this, 1000 - (now - lastChange));
            } else if (busy) {
                timer.postDelayed(this, 100);
            } else {
                submit();
            }
        }
    };

    private void cancelSend() {
        timer.removeCallbacks(delayedSend);
    }

    private void changed() {
        cancelSend();
        if (!foreground || !autoSend.isChecked() || pair == null ||
                input.getText().toString().trim().isEmpty()) return;
        lastChange = android.os.SystemClock.uptimeMillis();
        timer.postDelayed(delayedSend, composing() ? 100 : 1000);
    }

    @Override protected void onResume() {
        super.onResume();
        foreground = true;
    }

    @Override protected void onPause() {
        foreground = false;
        cancelSend();
        super.onPause();
    }

    private String[] pending;
    private boolean busy;

    private void controls(boolean working) {
        busy = working;
        scan.setEnabled(!working);
        gallery.setEnabled(!working);
        send.setEnabled(!working && pending != null);
        send.setAlpha(send.isEnabled() ? 1f : 0.45f);
        send.setText(pair == null && pending != null ? "重试连接" : "发送到电脑");
        scan.setText(pending == null ? "扫码配对" : "重新扫码");
    }

    private boolean local(String ip) {
        return android.util.Patterns.IP_ADDRESS.matcher(ip).matches() &&
                ip.matches("(192[.]168|10|172[.](1[6-9]|2[0-9]|3[01]))[.][0-9.]+");
    }

    private void showPair(String qr) {
        String[] p = qr.split("[|]", -1);
        if (p.length == 4 && (p[0].equals("VI1") || p[0].equals("VI2")) &&
                p[2].matches("[0-9a-f]{64}") && p[3].matches("[0-9a-f]{48}")) {
            String[] addresses = p[1].split(",", -1);
            boolean valid = addresses.length <= 6;
            for (String ip : addresses) valid &= local(ip);
            if (valid) {
                pending = p;
                pair = null;
                connect();
                return;
            }
        }
        status.setText(qr.isEmpty() ? "支持手机热点，扫码连接电脑" : "二维码无效，请扫描新版电脑端");
        controls(false);
    }

    private void connect() {
        controls(true);
        String[] candidates = pending.clone();
        status.setText("正在验证电脑…");
        new Thread(() -> {
            String error = "无法连接电脑";
            for (String ip : candidates[1].split(",")) {
                String[] target = candidates.clone();
                target[1] = ip;
                runOnUiThread(() -> status.setText("正在验证  " + ip));
                try {
                    int code = transmit(target, null);
                    if (code == 204) {
                        runOnUiThread(() -> {
                            if (isDestroyed() || isFinishing()) return;
                            pair = target;
                            java.util.LinkedHashSet<String> order = new java.util.LinkedHashSet<>();
                            order.add(ip);
                            java.util.Collections.addAll(order, candidates[1].split(","));
                            pending[1] = android.text.TextUtils.join(",", order);
                            prefs.edit().putString("qr", android.text.TextUtils.join("|", pending)).apply();
                            status.setText("已配对成功  ·  " + ip);
                            controls(false);
                        });
                        return;
                    }
                    error = describe(code);
                    break;
                } catch (Exception ex) {
                    error = failure(ex, false);
                }
            }
            final String message = error;
            runOnUiThread(() -> { status.setText(message); controls(false); });
        }).start();
    }

    private String describe(int code) {
        switch (code) {
            case 404: return "请更新电脑端 EXE 后重新扫码";
            case 403: return "配对已失效，请重新扫码";
            case 413: return "文字过长，请分段发送";
            case 503: return "电脑剪贴板被占用，请稍后重试";
            default: return "电脑返回错误 " + code + "，请查看电脑端";
        }
    }

    private String failure(Exception e, boolean sending) {
        if (e instanceof SSLException) return "证书验证或加密连接失败，请检查两端时间并重新扫码";
        if (e instanceof java.net.ConnectException) return "无法连接电脑，请检查 EXE 和「热点连接助手」";
        if (e instanceof SecurityException) return "请在系统设置中允许本应用访问局域网";
        if (sending) return "未收到确认，请先检查电脑剪贴板，避免重复发送";
        if (e instanceof java.net.SocketTimeoutException) return "连接超时，请在电脑上打开「热点连接助手」";
        return "网络不可达，请确认电脑已连热点并刷新二维码 · " + e.getClass().getSimpleName();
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
                    if (!busy) controls(false);
                });
            }
        }).start();
    }

    private void submit() {
        cancelSend();
        if (busy) return;
        if (pair == null) { connect(); return; }
        String text = input.getText().toString();
        if (text.trim().isEmpty()) { input.setError("请先输入文字"); return; }
        final String[] target = pair;
        controls(true);
        status.setText("正在发送…");
        new Thread(() -> {
            try {
                int code = transmit(target, text);
                runOnUiThread(() -> {
                    if (code == 204) {
                        status.setText("已复制到电脑  ·  " + target[1]);
                        // Keep any new suffix typed while the previous request was in flight.
                        if (input.getText().toString().startsWith(text)) {
                            internalEdit = true;
                            try { input.getText().delete(0, text.length()); }
                            finally { internalEdit = false; }
                        } else {
                            // An older part of the draft changed; do not resend it automatically.
                            cancelSend();
                        }
                    } else {
                        cancelSend();
                        if (code == 403 || code == 404) pair = null;
                        status.setText(describe(code));
                    }
                });
            } catch (Exception ex) {
                runOnUiThread(() -> { cancelSend(); pair = null; status.setText(failure(ex, true)); });
            } finally {
                runOnUiThread(() -> controls(false));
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
        URL url = new URL("https://" + p[1] + ":18763" + (text == null ? "/pair" : "/input"));
        HttpsURLConnection conn = (HttpsURLConnection)url.openConnection(Proxy.NO_PROXY);
        try {
            conn.setSSLSocketFactory(tls.getSocketFactory());
            conn.setHostnameVerifier((host, session) -> host.equals(p[1]));
            conn.setInstanceFollowRedirects(false);
            conn.setConnectTimeout(text == null ? 2500 : 5000);
            conn.setReadTimeout(5000);
            conn.setRequestMethod("POST");
            conn.setRequestProperty("Authorization", "Bearer " + p[3]);
            conn.setRequestProperty("Content-Type", "application/json");
            conn.setDoOutput(true);
            byte[] body = text == null ? "{}".getBytes(StandardCharsets.UTF_8) : new JSONObject().put("text", text).toString().getBytes(StandardCharsets.UTF_8);
            conn.setFixedLengthStreamingMode(body.length);
            try (OutputStream out = conn.getOutputStream()) { out.write(body); }
            return conn.getResponseCode();
        } finally { conn.disconnect(); }
    }
}
