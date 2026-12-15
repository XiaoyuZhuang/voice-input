package io.xz.voice;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.widget.*;
import com.google.zxing.integration.android.IntentIntegrator;
import com.google.zxing.integration.android.IntentResult;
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

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences("computer", MODE_PRIVATE);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        int pad = (int)(20 * getResources().getDisplayMetrics().density);
        panel.setPadding(pad, pad, pad, pad);
        TextView title = new TextView(this);
        title.setText("语音输入");
        title.setTextSize(26);
        title.setTextColor(Color.rgb(20, 48, 64));
        panel.addView(title);
        status = new TextView(this);
        status.setPadding(0, pad/2, 0, pad/2);
        panel.addView(status);
        scan = new Button(this);
        scan.setOnClickListener(v -> new IntentIntegrator(this)
                .setDesiredBarcodeFormats(IntentIntegrator.QR_CODE)
                .setPrompt("扫描电脑端二维码").setBeepEnabled(false).initiateScan());
        panel.addView(scan);
        input = new EditText(this);
        input.setId(100);
        input.setGravity(Gravity.TOP | Gravity.START);
        input.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        input.setHint("点这里，用手机输入法的麦克风说话");
        panel.addView(input, new LinearLayout.LayoutParams(-1, 0, 1));
        send = new Button(this);
        send.setText("发送到电脑");
        send.setTextColor(Color.WHITE);
        send.setBackgroundColor(Color.rgb(0, 105, 97));
        send.setOnClickListener(v -> submit());
        panel.addView(send);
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
            status.setText(qr.isEmpty() ? "请与电脑连接同一局域网" : "二维码无效，请重新扫描");
        }
        scan.setText(pair == null ? "扫描电脑二维码" : "重新扫码配对");
        send.setEnabled(pair != null);
    }

    @Override protected void onActivityResult(int request, int result, Intent data) {
        super.onActivityResult(request, result, data);
        IntentResult code = IntentIntegrator.parseActivityResult(request, result, data);
        if (code != null && code.getContents() != null) showPair(code.getContents());
    }

    private void submit() {
        String text = input.getText().toString();
        if (text.trim().isEmpty()) { input.setError("请先输入文字"); return; }
        send.setEnabled(false);
        scan.setEnabled(false);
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
                runOnUiThread(() -> { send.setEnabled(true); scan.setEnabled(true); });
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
