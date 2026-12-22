package org.pocket2d;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;

/**
 * MediaStore + Storage Access Framework file transfer helpers.
 * No broad storage permission is required: MediaStore inserts into
 * Movies/Pocket2DStudio (API 29+), SAF copies use user-granted URIs.
 */
public class PocketStorage {

    /** Publish a finished MP4 to Movies/Pocket2DStudio. Returns content URI. */
    public static String publishVideo(Context context, String filePath,
                                      String displayName) throws IOException {
        if (Build.VERSION.SDK_INT < 29) {
            throw new IOException("MediaStore relative-path publishing needs "
                    + "Android 10+; use the SAF save dialog instead");
        }
        ContentResolver resolver = context.getContentResolver();
        ContentValues values = new ContentValues();
        values.put(MediaStore.Video.Media.DISPLAY_NAME, displayName);
        values.put(MediaStore.Video.Media.MIME_TYPE, "video/mp4");
        values.put(MediaStore.Video.Media.RELATIVE_PATH, "Movies/Pocket2DStudio");
        values.put(MediaStore.Video.Media.IS_PENDING, 1);
        Uri uri = resolver.insert(MediaStore.Video.Media.EXTERNAL_CONTENT_URI, values);
        if (uri == null) throw new IOException("MediaStore insert failed");
        try {
            copyFileToUri(context, filePath, uri.toString());
            values.clear();
            values.put(MediaStore.Video.Media.IS_PENDING, 0);
            resolver.update(uri, values, null, null);
        } catch (IOException e) {
            resolver.delete(uri, null, null);
            throw e;
        }
        return uri.toString();
    }

    public static void copyFileToUri(Context context, String filePath,
                                     String uriString) throws IOException {
        Uri uri = Uri.parse(uriString);
        OutputStream out = context.getContentResolver().openOutputStream(uri, "wt");
        if (out == null) throw new IOException("Cannot open output stream for " + uriString);
        try (InputStream in = new FileInputStream(new File(filePath))) {
            byte[] buffer = new byte[65536];
            int read;
            while ((read = in.read(buffer)) > 0) out.write(buffer, 0, read);
            out.flush();
        } finally {
            out.close();
        }
    }

    public static void copyUriToFile(Context context, String uriString,
                                     String filePath) throws IOException {
        Uri uri = Uri.parse(uriString);
        InputStream in = context.getContentResolver().openInputStream(uri);
        if (in == null) throw new IOException("Cannot open input stream for " + uriString);
        File parent = new File(filePath).getParentFile();
        if (parent != null && !parent.exists()) parent.mkdirs();
        try (OutputStream out = new FileOutputStream(new File(filePath))) {
            byte[] buffer = new byte[65536];
            int read;
            while ((read = in.read(buffer)) > 0) out.write(buffer, 0, read);
            out.flush();
        } finally {
            in.close();
        }
    }
}
