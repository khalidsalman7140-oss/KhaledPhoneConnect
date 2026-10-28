package com.khaled.phoneconnect

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import org.json.JSONObject
import java.io.BufferedReader
import java.io.ByteArrayOutputStream
import java.io.InputStreamReader
import java.net.ServerSocket
import java.net.Socket
import java.util.concurrent.CopyOnWriteArrayList

/**
 * يبث شاشة الهاتف الحقيقية (MediaProjection) إلى الكمبيوتر الموثوق فقط.
 * كل اتصال يجب أن يرسل رمز الربط الصحيح أولاً وإلا يُغلق فوراً.
 */
class ScreenStreamService : Service() {

    private var projection: MediaProjection? = null
    private var virtualDisplay: VirtualDisplay? = null
    private var imageReader: ImageReader? = null
    private var server: ServerSocket? = null
    private val clients = CopyOnWriteArrayList<Socket>()

    @Volatile
    private var running = true

    @Volatile
    private var latestFrame: ByteArray? = null

    private var width = 720
    private var height = 1280
    private val handler = Handler(Looper.getMainLooper())

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForegroundInternal()
        val resultCode = intent?.getIntExtra("resultCode", 0) ?: 0
        val data: Intent? = if (Build.VERSION.SDK_INT >= 33)
            intent?.getParcelableExtra("data", Intent::class.java)
        else
            @Suppress("DEPRECATION") intent?.getParcelableExtra("data")
        if (resultCode != 0 && data != null) {
            val mgr = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
            projection = mgr.getMediaProjection(resultCode, data)
            startCapture()
        }
        return START_STICKY
    }

    private fun startForegroundInternal() {
        val channelId = "kpc_stream"
        if (Build.VERSION.SDK_INT >= 26) {
            val ch = NotificationChannel(channelId, "بث الشاشة", NotificationManager.IMPORTANCE_LOW)
            (getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager)
                .createNotificationChannel(ch)
        }
        val builder = if (Build.VERSION.SDK_INT >= 26)
            Notification.Builder(this, channelId)
        else
            Notification.Builder(this)
        builder.setContentTitle("Khaled Phone Connect")
            .setContentText("جارٍ بث شاشة الهاتف إلى الكمبيوتر")
            .setSmallIcon(android.R.drawable.presence_video_online)
        val notif = builder.build()
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION)
        } else {
            startForeground(1, notif)
        }
    }

    private fun startCapture() {
        val metrics = resources.displayMetrics
        val scale = 720f / metrics.widthPixels
        width = 720
        height = Math.max(1, (metrics.heightPixels * scale).toInt())
        imageReader = ImageReader.newInstance(width, height, PixelFormat.RGBA_8888, 2)
        try {
            projection?.registerCallback(object : MediaProjection.Callback() {}, handler)
        } catch (e: Exception) {
        }
        virtualDisplay = projection?.createVirtualDisplay(
            "kpc", width, height, metrics.densityDpi,
            DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR,
            imageReader!!.surface, null, null
        )
        Thread { captureLoop() }.start()
        Thread { acceptLoop() }.start()
        Thread { sendLoop() }.start()
        Thread { streamNotifyLoop() }.start()
    }

    private fun streamNotifyLoop() {
        while (running) {
            Discovery.sendBroadcast("KPC2 STREAM")
            try {
                Thread.sleep(2000)
            } catch (e: Exception) {
            }
        }
    }

    private fun captureLoop() {
        while (running) {
            var image: android.media.Image? = null
            try {
                image = imageReader?.acquireLatestImage()
                if (image == null) {
                    Thread.sleep(90)
                    continue
                }
                val plane = image.planes[0]
                val buffer = plane.buffer
                buffer.rewind()
                val pixelStride = plane.pixelStride
                val rowStride = plane.rowStride
                val rowPadding = rowStride - pixelStride * width
                val bmp = Bitmap.createBitmap(width + rowPadding / pixelStride, height, Bitmap.Config.ARGB_8888)
                bmp.copyPixelsFromBuffer(buffer)
                val out = ByteArrayOutputStream()
                bmp.compress(Bitmap.CompressFormat.JPEG, 55, out)
                latestFrame = out.toByteArray()
                bmp.recycle()
            } catch (e: Exception) {
            } finally {
                try {
                    image?.close()
                } catch (e: Exception) {
                }
            }
            try {
                Thread.sleep(60)
            } catch (e: Exception) {
            }
        }
    }

    private fun acceptLoop() {
        try {
            server = ServerSocket(STREAM_PORT)
            while (running) {
                val client = server!!.accept()
                Thread { authThenAdd(client) }.start()
            }
        } catch (e: Exception) {
        }
    }

    private fun authThenAdd(client: Socket) {
        try {
            client.soTimeout = 6000
            val reader = BufferedReader(InputStreamReader(client.getInputStream()))
            val first = reader.readLine() ?: run { client.close(); return }
            val token = try {
                JSONObject(first).optString("token")
            } catch (e: Exception) {
                ""
            }
            if (!TokenStore.isValid(applicationContext, token)) {
                client.close()
                return
            }
            client.tcpNoDelay = true
            clients.add(client)
        } catch (e: Exception) {
            try {
                client.close()
            } catch (e2: Exception) {
            }
        }
    }

    private fun sendLoop() {
        while (running) {
            val frame = latestFrame
            if (frame != null) {
                val iterator = clients.iterator()
                while (iterator.hasNext()) {
                    val c = iterator.next()
                    try {
                        val n = frame.size
                        c.getOutputStream().write(
                            byteArrayOf(
                                (n shr 24).toByte(), (n shr 16).toByte(),
                                (n shr 8).toByte(), n.toByte()
                            )
                        )
                        c.getOutputStream().write(frame)
                        c.getOutputStream().flush()
                    } catch (e: Exception) {
                        clients.remove(c)
                        try {
                            c.close()
                        } catch (e2: Exception) {
                        }
                    }
                }
            }
            try {
                Thread.sleep(80)
            } catch (e: Exception) {
            }
        }
    }

    override fun onDestroy() {
        running = false
        try {
            server?.close()
        } catch (e: Exception) {
        }
        for (c in clients) {
            try {
                c.close()
            } catch (e: Exception) {
            }
        }
        try {
            virtualDisplay?.release()
        } catch (e: Exception) {
        }
        try {
            imageReader?.close()
        } catch (e: Exception) {
        }
        try {
            projection?.stop()
        } catch (e: Exception) {
        }
        super.onDestroy()
    }

    override fun onBind(intent: Intent?) = null

    companion object {
        const val STREAM_PORT = 19000
    }
}
