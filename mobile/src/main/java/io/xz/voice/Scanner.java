package io.xz.voice;

import android.Manifest;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.*;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.*;
import androidx.activity.ComponentActivity;
import androidx.camera.core.*;
import androidx.camera.lifecycle.ProcessCameraProvider;
import androidx.camera.view.PreviewView;
import com.google.zxing.*;
import com.google.zxing.common.HybridBinarizer;
import com.google.zxing.qrcode.QRCodeReader;
import java.nio.ByteBuffer;
import java.util.concurrent.*;

public final class Scanner extends ComponentActivity {
    private final ExecutorService worker = Executors.newSingleThreadExecutor();
    private PreviewView preview;
    private TextView info;
    private volatile boolean done;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        info = new TextView(this);
        info.setText("正在打开相机…");
        info.setTextSize(17);
        info.setGravity(Gravity.CENTER);
        info.setPadding(12, 48, 12, 48);
        panel.addView(info);
        preview = new PreviewView(this);
        preview.setImplementationMode(PreviewView.ImplementationMode.COMPATIBLE);
        panel.addView(preview, new LinearLayout.LayoutParams(-1, 0, 1));
        Button cancel = new Button(this);
        cancel.setText("返回");
        cancel.setOnClickListener(v -> finish());
        panel.addView(cancel);
        setContentView(panel);
        if (checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED)
            startCamera();
        else requestPermissions(new String[]{Manifest.permission.CAMERA}, 7);
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        if (code != 7) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) startCamera();
        else unavailable();
    }

    private void unavailable() {
        info.setText("相机不可用，请返回首页从图片识别二维码");
    }

    private void startCamera() {
        try {
            com.google.common.util.concurrent.ListenableFuture<ProcessCameraProvider> provider =
                    ProcessCameraProvider.getInstance(this);
            provider.addListener(() -> {
                if (isDestroyed() || isFinishing()) return;
                try {
                    ProcessCameraProvider cameras = provider.get();
                    Preview view = new Preview.Builder().build();
                    view.setSurfaceProvider(preview.getSurfaceProvider());
                    ImageAnalysis analysis = new ImageAnalysis.Builder()
                            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST).build();
                    analysis.setAnalyzer(worker, this::analyze);
                    CameraSelector lens = cameras.hasCamera(CameraSelector.DEFAULT_BACK_CAMERA)
                            ? CameraSelector.DEFAULT_BACK_CAMERA : CameraSelector.DEFAULT_FRONT_CAMERA;
                    Camera camera = cameras.bindToLifecycle(this, lens, view, analysis);
                    camera.getCameraInfo().getCameraState().observe(this, s -> {
                        if (s.getError() != null) unavailable();
                        else if (s.getType() == CameraState.Type.OPEN) info.setText("请对准电脑上的二维码");
                    });
                } catch (Exception e) { unavailable(); }
            }, this::runOnUiThread);
        } catch (Exception e) { unavailable(); }
    }

    static String decode(LuminanceSource source) throws ReaderException {
        return new QRCodeReader().decode(new BinaryBitmap(new HybridBinarizer(source))).getText();
    }

    private void analyze(ImageProxy frame) {
        try {
            if (done) return;
            int w = frame.getWidth(), h = frame.getHeight();
            ImageProxy.PlaneProxy y = frame.getPlanes()[0];
            ByteBuffer buf = y.getBuffer();
            int offset = buf.position();
            byte[] data = new byte[w*h];
            for (int row=0; row<h; row++) {
                buf.position(offset + row*y.getRowStride());
                buf.get(data, row*w, w);
            }
            String qr = decode(new PlanarYUVLuminanceSource(data,w,h,0,0,w,h,false));
            done = true;
            runOnUiThread(() -> {
                if (!isDestroyed() && !isFinishing()) {
                    setResult(RESULT_OK, new Intent().putExtra("qr", qr));
                    finish();
                }
            });
        } catch (ReaderException ignored) {
            // Most preview frames contain no readable QR code.
        } catch (RuntimeException error) {
            done = true;
            runOnUiThread(this::unavailable);
        } finally { frame.close(); }
    }

    @Override protected void onDestroy() {
        done = true;
        super.onDestroy();
        worker.shutdown();
    }
}
