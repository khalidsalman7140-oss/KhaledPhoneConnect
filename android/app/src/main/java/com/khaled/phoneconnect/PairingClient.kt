package com.khaled.phoneconnect

import org.json.JSONObject
import java.io.BufferedReader
import java.io.InputStreamReader
import java.io.PrintWriter
import java.net.Socket

/**
 * يرسل طلب الربط إلى الكمبيوتر (منفذ 19002) وينتظر الموافقة مع رمز تحقق.
 * عند النجاح يستلم رمز الأمان الخاص بهذا الربط.
 */
object PairingClient {
    fun pair(
        ip: String,
        phoneName: String,
        onPin: (String) -> Unit,
        onResult: (ok: Boolean, pcName: String, token: String) -> Unit
    ) {
        Thread {
            var sock: Socket? = null
            try {
                sock = Socket(ip, 19002)
                sock.soTimeout = 60000
                val out = PrintWriter(sock.getOutputStream(), true)
                val reader = BufferedReader(InputStreamReader(sock.getInputStream()))
                out.println(JSONObject().put("op", "pair").put("name", phoneName).toString())
                while (true) {
                    val line = reader.readLine() ?: break
                    val obj = JSONObject(line)
                    when (obj.optString("op")) {
                        "show_pin" -> onPin(obj.optString("pin"))
                        "paired" -> {
                            onResult(
                                true,
                                obj.optString("pc_name", "PC"),
                                obj.optString("token", "")
                            )
                            return@Thread
                        }
                        "rejected" -> {
                            onResult(false, "", "")
                            return@Thread
                        }
                    }
                }
                onResult(false, "", "")
            } catch (e: Exception) {
                onResult(false, "", "")
            } finally {
                try {
                    sock?.close()
                } catch (e: Exception) {
                }
            }
        }.start()
    }
}
