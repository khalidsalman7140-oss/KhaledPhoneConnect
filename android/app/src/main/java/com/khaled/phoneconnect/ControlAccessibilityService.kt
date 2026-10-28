package com.khaled.phoneconnect

import android.accessibilityservice.AccessibilityService
import android.accessibilityservice.GestureDescription
import android.graphics.Path
import android.view.KeyEvent
import android.view.accessibility.AccessibilityEvent
import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.net.ServerSocket
import kotlin.math.abs

/**
 * تستقبل أوامر التحكم من الكمبيوتر الموثوق فقط (بعد التحقق من الرمز)
 * وتحوّلها إلى إيماءات حقيقية على الهاتف. لا يحتاج root.
 */
class ControlAccessibilityService : AccessibilityService() {

    private var server: ServerSocket? = null

    @Volatile
    private var running = true

    override fun onServiceConnected() {
        super.onServiceConnected()
        running = true
        Thread { controlLoop() }.start()
    }

    private fun controlLoop() {
        try {
            server = ServerSocket(CONTROL_PORT)
            while (running) {
                val client = server!!.accept()
                Thread { handleClient(client) }.start()
            }
        } catch (e: Exception) {
        }
    }

    private fun handleClient(client: java.net.Socket) {
        try {
            client.soTimeout = 6000
            val reader = BufferedReader(InputStreamReader(client.getInputStream()))
            val first = reader.readLine() ?: run { client.close(); return }
            val token = try { JSONObject(first).optString("token") } catch (e: Exception) { "" }
            if (!TokenStore.isValid(applicationContext, token)) {
                client.close()
                return
            }
            client.soTimeout = 0
            while (running) {
                val line = reader.readLine() ?: break
                if (line.isBlank()) continue
                try {
                    handleEvent(JSONObject(line))
                } catch (e: Exception) {
                }
            }
        } catch (e: Exception) {
        } finally {
            try {
                client.close()
            } catch (e: Exception) {
            }
        }
    }

    private var downX = 0f
    private var downY = 0f
    private var path: Path? = null
    private var moved = false

    private fun handleEvent(ev: JSONObject) {
        val w = resources.displayMetrics.widthPixels.toFloat()
        val h = resources.displayMetrics.heightPixels.toFloat()
        when (ev.optString("t")) {
            "down" -> {
                val x = (ev.optDouble("x", 0.5) * w).toFloat()
                val y = (ev.optDouble("y", 0.5) * h).toFloat()
                downX = x
                downY = y
                moved = false
                path = Path().apply { moveTo(x, y) }
            }
            "move" -> {
                val p = path ?: return
                val x = (ev.optDouble("x", 0.5) * w).toFloat()
                val y = (ev.optDouble("y", 0.5) * h).toFloat()
                if (abs(x - downX) > 15 || abs(y - downY) > 15) moved = true
                p.lineTo(x, y)
            }
            "up" -> {
                val p = path ?: return
                val duration = if (moved) 350L else 60L
                val builder = GestureDescription.Builder()
                builder.addStroke(GestureDescription.StrokeDescription(p, 0, duration))
                try {
                    dispatchGesture(builder.build(), null, null)
                } catch (e: Exception) {
                }
                path = null
            }
            "key" -> dispatchKey(ev.optString("k"))
            "global" -> when (ev.optString("a")) {
                "back" -> performGlobalAction(GLOBAL_ACTION_BACK)
                "home" -> performGlobalAction(GLOBAL_ACTION_HOME)
                "recents" -> performGlobalAction(GLOBAL_ACTION_RECENTS)
            }
        }
    }

    private fun dispatchKey(k: String) {
        if (k.isEmpty()) return
        val keyCode = when (k) {
            "enter" -> KeyEvent.KEYCODE_ENTER
            "backspace" -> KeyEvent.KEYCODE_DEL
            "space" -> KeyEvent.KEYCODE_SPACE
            "tab" -> KeyEvent.KEYCODE_TAB
            "escape" -> KeyEvent.KEYCODE_ESCAPE
            "up" -> KeyEvent.KEYCODE_DPAD_UP
            "down" -> KeyEvent.KEYCODE_DPAD_DOWN
            "left" -> KeyEvent.KEYCODE_DPAD_LEFT
            "right" -> KeyEvent.KEYCODE_DPAD_RIGHT
            "delete" -> KeyEvent.KEYCODE_FORWARD_DEL
            "home" -> KeyEvent.KEYCODE_HOME
            "end" -> KeyEvent.KEYCODE_MOVE_END
            "pageup" -> KeyEvent.KEYCODE_PAGE_UP
            "pagedown" -> KeyEvent.KEYCODE_PAGE_DOWN
            else -> KeyEvent.keyCodeFromString("KEYCODE_" + k.uppercase())
        }
        if (keyCode == KeyEvent.KEYCODE_UNKNOWN) return
        try {
            dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, keyCode))
            dispatchKeyEvent(KeyEvent(KeyEvent.ACTION_UP, keyCode))
        } catch (e: Exception) {
        }
    }

    override fun onAccessibilityEvent(event: AccessibilityEvent?) {}

    override fun onInterrupt() {}

    override fun onDestroy() {
        running = false
        try {
            server?.close()
        } catch (e: Exception) {
        }
        super.onDestroy()
    }

    companion object {
        const val CONTROL_PORT = 19001
    }
}
