"""Byte-stream volumes. The trusted index lives in the signed APK, never in a player file."""
import hashlib
import json
from pathlib import Path
import re
from string import Template
from zipfile import ZipFile

from .android_install_text import INSTALL_TEXT
from .transfer_progress import ByteProgress
from .translation_targets import DEFAULT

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


def prepare(sdk, temp, assets, check, meter=None, *, locale=DEFAULT):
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
                      'android:configChanges="orientation|screenSize|keyboardHidden" '
                      'android:exported="true">' + launch[0] + '</activity></application>')
    manifest.write_text(xml, encoding='utf8')
    java = rapt / 'prototype/renpyandroid/src/main/java/org/renpy/android/ImportGame.java'
    java.write_text(_activity(token, locale), encoding='utf8')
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


def bundle(dest, volumes, check, progress=None, *, locale=DEFAULT):
    path = dest.with_suffix('.zip')
    sources = [dest, *volumes]
    meter = ByteProgress(progress, '正在打包资源分卷', sum(p.stat().st_size for p in sources))
    with ZipFile(path, 'x') as z:
        z.writestr('README.txt', _instructions(dest, volumes, locale))
        for src in sources:
            with src.open('rb') as f, z.open(src.name, 'w', force_zip64=True) as out:
                meter.copy(f, out, check)
    meter.finish()
    return path


def _instructions(apk, volumes, locale):
    text = INSTALL_TEXT[locale]
    parts = volumes[0].name
    if len(volumes) > 1:
        parts += ' – ' + volumes[-1].name
    return (f'Android · {apk.name}\n{parts} ({len(volumes)})\n\n'
            f'1. {text.extract}\n2. {text.install}\n3. {text.select}\n'
            f'   • {text.folder}\n   • {text.files}\n\n{text.retry}\n')


def _activity(token: str, locale: str) -> str:
    # Only built-in messages become Java string literals. The player needs no locale resources.
    labels = {key: json.dumps(value) for key, value in INSTALL_TEXT[locale]._asdict().items()}
    return Template(ACTIVITY).substitute(token=token, **labels)


SELECTION = r'''
class Selection<T> {
    interface Reader<T> { void read(int part, T item) throws Exception; }
    private final HashMap<Integer, T> items = new HashMap<>();

    void add(String name, T item) throws IOException {
        if (name != null && name.matches("game-[0-9]{4}\\.rtdata"))
            add(Integer.parseInt(name.substring(5, 9)) - 1, item);
    }

    void add(int part, T item) throws IOException {
        if (item == null || items.put(part, item) != null) throw new IOException();
    }

    void importFrom(int part, int count, Reader<T> reader) throws Exception {
        for (; part < count && items.containsKey(part); ++part)
            reader.read(part, items.get(part));
    }
}
'''


ACTIVITY = r'''
package org.renpy.android;
import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.provider.OpenableColumns;
import android.view.Gravity;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import java.io.*;
import java.security.MessageDigest;
import java.util.HashMap;
import java.util.Locale;
import java.util.Scanner;

public class ImportGame extends Activity {
    private static final int FILES = 42, FOLDER = 43;
    private File home;
    private JSONArray index;
    private TextView status;
    private Button files, folder;
    private static final Object lock = new Object();

    public void onCreate(Bundle state) {
        super.onCreate(state);
        home = getDir("rt_$token", MODE_PRIVATE);
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setGravity(Gravity.CENTER);
        status = new TextView(this);
        status.setGravity(Gravity.CENTER);
        layout.addView(status);
        setContentView(layout);
        try (Scanner s = new Scanner(getAssets().open("x-game/x-volume-index.json"), "UTF-8")) {
            index = new JSONArray(s.useDelimiter("\\A").next());
        } catch (Exception e) {
            status.setText($invalid);
            return;
        }
        folder = new Button(this);
        folder.setText($folder);
        folder.setOnClickListener(v -> pick(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), FOLDER));
        layout.addView(folder);
        files = new Button(this);
        files.setText($files);
        files.setOnClickListener(v -> {
            Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
            i.addCategory(Intent.CATEGORY_OPENABLE);
            i.setType("*/*");
            i.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, true);
            pick(i, FILES);
        });
        layout.addView(files);
        refresh("");
    }

    private void pick(Intent intent, int request) {
        try {
            startActivityForResult(intent, request);
        } catch (android.content.ActivityNotFoundException e) {
            refresh($alternate + "\n");
        }
    }

    private int nextPart() {
        int part = 0;
        while (part < index.length() && new File(home, "done-" + part).exists()) part++;
        return part;
    }

    private String progress(int part) {
        return String.format(Locale.US, "game-%04d.rtdata (%d/%d)", part + 1, part + 1, index.length());
    }

    private void refresh(String msg) {
        if (isFinishing() || isDestroyed()) return;
        int part = nextPart();
        if (part >= index.length()) {
            startActivity(new Intent(this, PythonSDLActivity.class));
            finish();
            return;
        }
        status.setText(msg + $next_file + " " + progress(part));
        files.setEnabled(true);
        folder.setEnabled(true);
    }

    protected void onActivityResult(int req, int result, Intent data) {
        super.onActivityResult(req, result, data);
        if ((req != FILES && req != FOLDER) || result != RESULT_OK || data == null) return;
        files.setEnabled(false);
        folder.setEnabled(false);
        status.setText($importing + "…");
        new Thread(() -> {
            try {
                Selection<Uri> selection = new Selection<>();
                if (req == FOLDER) {
                    listFolder(data.getData(), selection);
                } else {
                    ClipData clip = data.getClipData();
                    if (clip == null) {
                        // A single URI need not expose a display name. Still verify every byte.
                        selection.add(nextPart(), data.getData());
                    } else {
                        for (int i = 0; i < clip.getItemCount(); i++) {
                            Uri uri = clip.getItemAt(i).getUri();
                            try (Cursor c = getContentResolver().query(uri,
                                    new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
                                if (c != null && c.moveToFirst()) selection.add(c.getString(0), uri);
                            }
                        }
                    }
                }
                synchronized (lock) {
                    selection.importFrom(nextPart(), index.length(), (part, uri) -> {
                        runOnUiThread(() -> status.setText($importing + " " + progress(part)));
                        try (InputStream src = new BufferedInputStream(getContentResolver().openInputStream(uri))) {
                            readVolume(part, src);
                        }
                    });
                }
                runOnUiThread(() -> refresh(""));
            } catch (Exception e) {
                runOnUiThread(() -> refresh($retry + "\n"));
            }
        }).start();
    }

    private void listFolder(Uri tree, Selection<Uri> selection) throws IOException {
        Uri children = DocumentsContract.buildChildDocumentsUriUsingTree(tree,
                DocumentsContract.getTreeDocumentId(tree));
        String[] columns = {DocumentsContract.Document.COLUMN_DOCUMENT_ID, OpenableColumns.DISPLAY_NAME,
                            DocumentsContract.Document.COLUMN_MIME_TYPE};
        try (Cursor c = getContentResolver().query(children, columns, null, null, null)) {
            if (c == null) throw new IOException();
            while (c.moveToNext()) {
                if (DocumentsContract.Document.MIME_TYPE_DIR.equals(c.getString(2))) continue;
                selection.add(c.getString(1), DocumentsContract.buildDocumentUriUsingTree(tree, c.getString(0)));
            }
        }
    }

    private void readVolume(int part, InputStream src) throws Exception {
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
''' + SELECTION
