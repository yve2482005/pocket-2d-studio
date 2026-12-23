package org.pocket2d;

import android.media.MediaCodec;
import android.media.MediaCodecInfo;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaMetadataRetriever;
import android.media.MediaMuxer;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

/**
 * Native H.264 + AAC MP4 encoder for Pocket 2D Studio.
 *
 * Python (via Pyjnius) feeds I420/NV12 video frames and interleaved PCM16
 * audio; this class owns MediaCodec configuration, timestamps, output
 * draining, MediaMuxer interleaving, cleanup and cancellation. Keeping this
 * in Java avoids fragile Pyjnius handling of ByteBuffers and BufferInfo.
 *
 * Packaged into the APK via buildozer.spec: android.add_src = src/android/java
 */
public class PocketEncoder {
    private static final int COLOR_YUV420_PLANAR = 19;       // I420
    private static final int COLOR_YUV420_SEMIPLANAR = 21;   // NV12
    private static final long TIMEOUT_US = 10000;

    private final String outPath;
    private final boolean hasAudio;
    private MediaCodec videoCodec;
    private MediaCodec audioCodec;
    private MediaMuxer muxer;
    private int videoTrack = -1;
    private int audioTrack = -1;
    private boolean muxerStarted = false;
    private boolean videoEos = false;
    private boolean audioEos = false;
    private int colorFormat = COLOR_YUV420_PLANAR;
    private volatile boolean cancelled = false;

    private static class PendingSample {
        int track; byte[] data; MediaCodec.BufferInfo info;
        PendingSample(int t, byte[] d, MediaCodec.BufferInfo i) {
            track = t; data = d; info = i;
        }
    }
    private final List<PendingSample> pending = new ArrayList<>();

    public PocketEncoder(String outPath, int width, int height, int fps,
                         int videoBitrate, boolean withAudio,
                         int sampleRate, int channels, int audioBitrate)
            throws IOException {
        this.outPath = outPath;
        this.hasAudio = withAudio;
        if (width % 2 != 0 || height % 2 != 0) {
            throw new IllegalArgumentException("H.264 requires even width/height");
        }
        File parent = new File(outPath).getParentFile();
        if (parent != null && !parent.exists()) parent.mkdirs();

        videoCodec = MediaCodec.createEncoderByType("video/avc");
        colorFormat = pickColorFormat(videoCodec);
        MediaFormat vFormat = MediaFormat.createVideoFormat("video/avc", width, height);
        vFormat.setInteger(MediaFormat.KEY_COLOR_FORMAT, colorFormat);
        vFormat.setInteger(MediaFormat.KEY_BIT_RATE, videoBitrate);
        vFormat.setInteger(MediaFormat.KEY_FRAME_RATE, fps);
        vFormat.setInteger(MediaFormat.KEY_I_FRAME_INTERVAL, 1);
        videoCodec.configure(vFormat, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
        videoCodec.start();

        if (hasAudio) {
            audioCodec = MediaCodec.createEncoderByType("audio/mp4a-latm");
            MediaFormat aFormat = MediaFormat.createAudioFormat(
                    "audio/mp4a-latm", sampleRate, channels);
            aFormat.setInteger(MediaFormat.KEY_AAC_PROFILE,
                    MediaCodecInfo.CodecProfileLevel.AACObjectLC);
            aFormat.setInteger(MediaFormat.KEY_BIT_RATE, audioBitrate);
            aFormat.setInteger(MediaFormat.KEY_MAX_INPUT_SIZE, 16384);
            audioCodec.configure(aFormat, null, null, MediaCodec.CONFIGURE_FLAG_ENCODE);
            audioCodec.start();
        }
        muxer = new MediaMuxer(outPath, MediaMuxer.OutputFormat.MUXER_OUTPUT_MPEG_4);
        // Portrait canvas is encoded as-is; no rotation metadata is needed
        // because frames are already in display orientation.
        muxer.setOrientationHint(0);
    }

    private int pickColorFormat(MediaCodec codec) {
        MediaCodecInfo.CodecCapabilities caps = codec.getCodecInfo()
                .getCapabilitiesForType("video/avc");
        boolean planar = false, semi = false;
        for (int f : caps.colorFormats) {
            if (f == COLOR_YUV420_PLANAR) planar = true;
            if (f == COLOR_YUV420_SEMIPLANAR) semi = true;
        }
        if (planar) return COLOR_YUV420_PLANAR;
        if (semi) return COLOR_YUV420_SEMIPLANAR;
        throw new IllegalStateException(
                "No supported YUV420 byte-buffer color format on this device");
    }

    /** 19 = I420 planar, 21 = NV12 semiplanar. Python converts accordingly. */
    public int getColorFormat() { return colorFormat; }

    public void writeVideoFrame(byte[] data, long ptsUs) throws IOException {
        int index; int stalls = 0;
        while ((index = videoCodec.dequeueInputBuffer(TIMEOUT_US)) < 0) {
            if (cancelled) throw new IOException("cancelled");
            drain(false);
            if (++stalls > 300) throw new IOException(
                "video encoder stalled (no input buffer)");
        }
        ByteBuffer buf = videoCodec.getInputBuffer(index);
        buf.clear();
        buf.put(data, 0, Math.min(data.length, buf.capacity()));
        videoCodec.queueInputBuffer(index, 0, Math.min(data.length, buf.capacity()),
                ptsUs, 0);
        drain(false);
    }

    public void writeAudioPcm(byte[] pcm, long ptsUs, int sampleRate, int channels)
            throws IOException {
        if (!hasAudio) return;
        int offset = 0;
        long pts = ptsUs;
        while (offset < pcm.length) {
            int index; int stalls = 0;
            while ((index = audioCodec.dequeueInputBuffer(TIMEOUT_US)) < 0) {
                if (cancelled) throw new IOException("cancelled");
                drain(false);
                if (++stalls > 300) throw new IOException(
                    "audio encoder stalled (no input buffer)");
            }
            ByteBuffer buf = audioCodec.getInputBuffer(index);
            buf.clear();
            int chunk = Math.min(pcm.length - offset, buf.capacity());
            chunk -= chunk % (2 * channels); // whole PCM16 frames only
            if (chunk <= 0) chunk = Math.min(pcm.length - offset, buf.capacity());
            buf.put(pcm, offset, chunk);
            audioCodec.queueInputBuffer(index, 0, chunk, pts, 0);
            offset += chunk;
            pts += (long) (chunk / (2 * channels)) * 1000000L / sampleRate;
            drain(false);
        }
    }

    private void maybeStartMuxer() {
        if (muxerStarted) return;
        if (videoTrack < 0) return;
        if (hasAudio && audioTrack < 0) return;
        muxer.start();
        muxerStarted = true;
        for (PendingSample s : pending) {
            ByteBuffer buf = ByteBuffer.wrap(s.data);
            muxer.writeSampleData(s.track, buf, s.info);
        }
        pending.clear();
    }

    private void writeSample(int track, ByteBuffer buf, MediaCodec.BufferInfo info) {
        if ((info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) != 0) {
            return; // codec config is carried in the muxer track format
        }
        if (info.size <= 0) return;
        buf.position(info.offset);
        buf.limit(info.offset + info.size);
        if (muxerStarted) {
            muxer.writeSampleData(track, buf, info);
        } else {
            byte[] copy = new byte[info.size];
            buf.get(copy);
            MediaCodec.BufferInfo copyInfo = new MediaCodec.BufferInfo();
            copyInfo.set(0, info.size, info.presentationTimeUs, info.flags);
            pending.add(new PendingSample(track, copy, copyInfo));
        }
    }

    private void drain(boolean endOfStream) {
        drainCodec(videoCodec, true);
        if (hasAudio) drainCodec(audioCodec, false);
    }

    private void drainCodec(MediaCodec codec, boolean isVideo) {
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        while (true) {
            int index = codec.dequeueOutputBuffer(info, endOfStreamDrainTimeout());
            if (index == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                if (isVideo) videoTrack = muxer.addTrack(codec.getOutputFormat());
                else audioTrack = muxer.addTrack(codec.getOutputFormat());
                maybeStartMuxer();
            } else if (index >= 0) {
                ByteBuffer buf = codec.getOutputBuffer(index);
                int track = isVideo ? videoTrack : audioTrack;
                if (track >= 0 && buf != null) writeSample(track, buf, info);
                codec.releaseOutputBuffer(index, false);
                if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                    if (isVideo) videoEos = true; else audioEos = true;
                    return;
                }
            } else {
                return; // INFO_TRY_AGAIN_LATER
            }
        }
    }

    private long endOfStreamDrainTimeout() { return TIMEOUT_US; }

    /** Signal EOS, drain fully, finalize the MP4. Returns output byte size. */
    public long finish() throws IOException {
        int vIndex = videoCodec.dequeueInputBuffer(TIMEOUT_US * 10);
        if (vIndex >= 0) {
            videoCodec.queueInputBuffer(vIndex, 0, 0, 0,
                    MediaCodec.BUFFER_FLAG_END_OF_STREAM);
        }
        if (hasAudio) {
            int aIndex = audioCodec.dequeueInputBuffer(TIMEOUT_US * 10);
            if (aIndex >= 0) {
                audioCodec.queueInputBuffer(aIndex, 0, 0, 0,
                        MediaCodec.BUFFER_FLAG_END_OF_STREAM);
            }
        }
        long deadline = System.currentTimeMillis() + 30000;
        while ((!videoEos || (hasAudio && !audioEos))
                && System.currentTimeMillis() < deadline) {
            drain(true);
        }
        release();
        File out = new File(outPath);
        if (!out.exists() || out.length() == 0) {
            throw new IOException("Encoder produced no output file: " + outPath);
        }
        return out.length();
    }

    /** Abort and delete the partial file. Safe to call after errors. */
    public void cancel() {
        cancelled = true;
        try { release(); } catch (Exception ignored) { }
        File out = new File(outPath);
        if (out.exists()) out.delete();
    }

    private void release() {
        if (videoCodec != null) {
            try { videoCodec.stop(); } catch (Exception ignored) { }
            videoCodec.release(); videoCodec = null;
        }
        if (audioCodec != null) {
            try { audioCodec.stop(); } catch (Exception ignored) { }
            audioCodec.release(); audioCodec = null;
        }
        if (muxer != null) {
            if (muxerStarted) {
                try { muxer.stop(); } catch (Exception ignored) { }
            }
            muxer.release(); muxer = null; muxerStarted = false;
        }
    }

    /**
     * Decode any Android-supported audio file (MP3/M4A/AAC/OGG/WAV...) to
     * raw interleaved PCM16 using MediaExtractor + MediaCodec.
     * Returns "sampleRate,channels,durationUs".
     */
    public static String decodeAudioToPcm(String inPath, String outPcmPath)
            throws IOException {
        MediaExtractor extractor = new MediaExtractor();
        extractor.setDataSource(inPath);
        int trackIndex = -1;
        MediaFormat format = null;
        for (int i = 0; i < extractor.getTrackCount(); i++) {
            MediaFormat f = extractor.getTrackFormat(i);
            String mime = f.getString(MediaFormat.KEY_MIME);
            if (mime != null && mime.startsWith("audio/")) {
                trackIndex = i; format = f; break;
            }
        }
        if (trackIndex < 0) {
            extractor.release();
            throw new IOException("No audio track found in " + inPath);
        }
        extractor.selectTrack(trackIndex);
        int sampleRate = format.getInteger(MediaFormat.KEY_SAMPLE_RATE);
        int channels = format.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
        long durationUs = format.containsKey(MediaFormat.KEY_DURATION)
                ? format.getLong(MediaFormat.KEY_DURATION) : 0;
        MediaCodec decoder = MediaCodec.createDecoderByType(
                format.getString(MediaFormat.KEY_MIME));
        decoder.configure(format, null, null, 0);
        decoder.start();
        FileOutputStream out = new FileOutputStream(outPcmPath);
        MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
        boolean inputEos = false, outputEos = false;
        try {
            while (!outputEos) {
                if (!inputEos) {
                    int inIndex = decoder.dequeueInputBuffer(TIMEOUT_US);
                    if (inIndex >= 0) {
                        ByteBuffer buf = decoder.getInputBuffer(inIndex);
                        int size = extractor.readSampleData(buf, 0);
                        if (size < 0) {
                            decoder.queueInputBuffer(inIndex, 0, 0, 0,
                                    MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                            inputEos = true;
                        } else {
                            decoder.queueInputBuffer(inIndex, 0, size,
                                    extractor.getSampleTime(), 0);
                            extractor.advance();
                        }
                    }
                }
                int outIndex = decoder.dequeueOutputBuffer(info, TIMEOUT_US);
                if (outIndex >= 0) {
                    if (info.size > 0) {
                        ByteBuffer buf = decoder.getOutputBuffer(outIndex);
                        byte[] chunk = new byte[info.size];
                        buf.position(info.offset);
                        buf.limit(info.offset + info.size);
                        buf.get(chunk);
                        out.write(chunk);
                    }
                    decoder.releaseOutputBuffer(outIndex, false);
                    if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) {
                        outputEos = true;
                    }
                } else if (outIndex == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat outFormat = decoder.getOutputFormat();
                    sampleRate = outFormat.getInteger(MediaFormat.KEY_SAMPLE_RATE);
                    channels = outFormat.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                }
            }
        } finally {
            out.close();
            try { decoder.stop(); } catch (Exception ignored) { }
            decoder.release();
            extractor.release();
        }
        return sampleRate + "," + channels + "," + durationUs;
    }

    /**
     * Probe a finished MP4. Returns
     * "durationMs,width,height,rotation,hasAudio(0/1),videoMime".
     */
    public static String probe(String path) throws IOException {
        MediaMetadataRetriever retriever = new MediaMetadataRetriever();
        retriever.setDataSource(path);
        String duration = retriever.extractMetadata(
                MediaMetadataRetriever.METADATA_KEY_DURATION);
        String width = retriever.extractMetadata(
                MediaMetadataRetriever.METADATA_KEY_VIDEO_WIDTH);
        String height = retriever.extractMetadata(
                MediaMetadataRetriever.METADATA_KEY_VIDEO_HEIGHT);
        String rotation = retriever.extractMetadata(
                MediaMetadataRetriever.METADATA_KEY_VIDEO_ROTATION);
        retriever.release();
        MediaExtractor extractor = new MediaExtractor();
        extractor.setDataSource(path);
        int hasAudio = 0; String videoMime = "";
        for (int i = 0; i < extractor.getTrackCount(); i++) {
            String mime = extractor.getTrackFormat(i)
                    .getString(MediaFormat.KEY_MIME);
            if (mime != null && mime.startsWith("audio/")) hasAudio = 1;
            if (mime != null && mime.startsWith("video/")) videoMime = mime;
        }
        extractor.release();
        return duration + "," + width + "," + height + "," + rotation
                + "," + hasAudio + "," + videoMime;
    }
}
