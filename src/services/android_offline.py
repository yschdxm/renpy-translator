"""Byte-stream volumes. The trusted index lives in the signed APK, never in a player file."""
import hashlib
import json
from pathlib import Path
import re
from zipfile import ZipFile

from .transfer_progress import ByteProgress

VOLUME = 1024 ** 3


def split(temp, assets, check, limit=VOLUME, *, meter=None):
    volumes = []
    data = [[]]
    stream = None
    left = 0
    try:
        for src, name in assets:
            with src.open('rb') as f:
                offset = 0
                while chunk := f.read(min(left or limit, 1 << 20)):
                    check()
                    if not left:
                        if stream:
                            stream.close()
                        path = temp / f'game-{len(volumes) + 1:04}.rtdata'
                        volumes.append(path)
                        stream = path.open('xb')
                        left = limit
                        if len(volumes) > 1:
                            data.append([])
                    rows = data[-1]
                    if not rows or rows[-1][0] != name:
                        sha = hashlib.sha256()
                        rows.append([name, offset, 0, None])
                    stream.write(chunk)
                    if meter:
                        meter.advance(len(chunk))
                    sha.update(chunk)
                    rows[-1][2] += len(chunk)
                    rows[-1][3] = sha.hexdigest()
                    offset += len(chunk)
                    left -= len(chunk)
                if not offset:
                    data[-1].append([name, 0, 0, hashlib.sha256().hexdigest()])
    finally:
        if stream:
            stream.close()
    if not volumes:
        raise ValueError('没有离线资源')
    if meter:
        meter.finish()
    return volumes, json.dumps(data, separators=(',', ':')).encode('ascii')


def prepare(sdk, temp, assets, check, meter=None):
    volumes, index = split(temp, assets, check, meter=meter)
    token = hashlib.sha256(index).hexdigest()[:24]
    rapt = sdk / 'rapt'
    manifest = rapt / 'templates/app-AndroidManifest.xml'
    xml = manifest.read_text('utf8')
    launch = re.search(r'<intent-filter>\s*<action android:name="android.intent.action.MAIN".*?</intent-filter>',
                       xml, re.S)
    if not launch:
        raise ValueError('RAPT 启动入口无法识别')
    xml = xml.replace(launch[0], '', 1).replace('android:exported="true"', 'android:exported="false"', 1)
    xml = xml.replace('</application>', '<activity android:name="org.renpy.android.ImportGame" '
                      'android:exported="true">' + launch[0] + '</activity></application>')
    manifest.write_text(xml, encoding='utf8')
    java = rapt / 'prototype/renpyandroid/src/main/java/org/renpy/android/ImportGame.java'
    java.write_text(ACTIVITY.replace('TOKEN', token), encoding='utf8')
    for py in (sdk / 'renpy.py', sdk / 'renpy/main.py'):
        src = py.read_text('utf8')
        src, count = re.subn(r'android_game = os.path.join\(os.environ\[.ANDROID_PUBLIC.\], .game.\)',
                             'android_game = os.path.join(os.environ["ANDROID_PRIVATE"], "..", '
                             f'"app_rt_{token}", "game")', src)
        if count:
            py.write_text(src, encoding='utf8')
            break
    else:
        raise ValueError('无法确定此版本的 Android 资源搜索路径')
    info = temp / 'volume-index.json'
    info.write_bytes(index)
    return volumes, [(info, 'volume-index.json')]


def bundle(dest, volumes, check, progress=None):
    path = dest.with_suffix('.zip')
    sources = [dest, *volumes]
    meter = ByteProgress(progress, '正在打包资源分卷', sum(p.stat().st_size for p in sources))
    with ZipFile(path, 'x') as z:
        for src in sources:
            with src.open('rb') as f, z.open(src.name, 'w', force_zip64=True) as out:
                meter.copy(f, out, check)
    meter.finish()
    return path


ACTIVITY = r'''
package org.renpy.android;
import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.widget.Button;
import org.json.JSONArray;
import java.io.*;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.Scanner;

public class ImportGame extends Activity {
    private File home;
    private JSONArray index;
    private int part;
    private Button button;
    private static final Object lock = new Object();

    public void onCreate(Bundle state) {
        super.onCreate(state);
        home = getDir("rt_TOKEN", MODE_PRIVATE);
        button = new Button(this);
        setContentView(button);
        try (Scanner s = new Scanner(getAssets().open("x-game/x-volume-index.json"), "UTF-8")) {
            index = new JSONArray(s.useDelimiter("\\A").next());
        } catch (Exception e) {
            button.setText("Invalid APK");
            return;
        }
        button.setOnClickListener(v -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType("*/*");
            startActivityForResult(i, 42);
        });
        refresh("");
    }

    private void refresh(String msg) {
        if (isFinishing() || isDestroyed()) return;
        part = 0;
        while (new File(home, "done-" + part).exists()) part++;
        if (part >= index.length()) {
            startActivity(new Intent(this, PythonSDLActivity.class));
            finish();
            return;
        }
        button.setText(msg + String.format(Locale.US, "Open game-%04d.rtdata (%d/%d)",
                       part + 1, part + 1, index.length()));
        button.setEnabled(true);
    }

    protected void onActivityResult(int req, int result, Intent data) {
        super.onActivityResult(req, result, data);
        if (req != 42 || result != RESULT_OK || data == null) return;
        button.setEnabled(false);
        button.setText("Importing…");
        new Thread(() -> {
            try (InputStream src = new BufferedInputStream(getContentResolver().openInputStream(data.getData()))) {
                synchronized (lock) {
                    if (!new File(home, "done-" + part).exists()) readVolume(src);
                }
                runOnUiThread(() -> refresh(""));
            } catch (Exception e) {
                runOnUiThread(() -> refresh("Check file and free space. "));
            }
        }).start();
    }

    private void readVolume(InputStream src) throws Exception {
        JSONArray files = index.getJSONArray(part);
        File root = new File(home, "game");
        byte[] buf = new byte[262144];
        for (int i = 0; i < files.length(); ++i) {
            JSONArray f = files.getJSONArray(i);
            File file = new File(root, f.getString(0));
            if (!file.getCanonicalPath().startsWith(root.getCanonicalPath() + "/")) throw new IOException();
            file.getParentFile().mkdirs();
            long start = f.getLong(1), left = f.getLong(2);
            if (file.length() < start || home.getUsableSpace() < left - (file.length() - start))
                throw new IOException();
            MessageDigest hash = MessageDigest.getInstance("SHA-256");
            try (RandomAccessFile out = new RandomAccessFile(file, "rw")) {
                out.setLength(start);
                out.seek(start);
                while (left > 0) {
                    int n = src.read(buf, 0, (int)Math.min(left, buf.length));
                    if (n <= 0) throw new EOFException();
                    out.write(buf, 0, n);
                    hash.update(buf, 0, n);
                    left -= n;
                }
                StringBuilder hex = new StringBuilder();
                for (byte b : hash.digest()) hex.append(String.format(Locale.US, "%02x", b & 255));
                if (!hex.toString().equals(f.getString(3))) throw new IOException();
            }
        }
        if (src.read() != -1) throw new IOException();
        if (!new File(home, "done-" + part).createNewFile()) throw new IOException();
    }
}
'''
