package com.khaled.phoneconnect

import android.app.Activity
import android.os.Build
import android.os.Bundle
import android.view.View
import android.webkit.WebView
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.Spinner
import android.widget.Toast

/**
 * عرض شاشة الكمبيوتر على الهاتف - مشاهدة فقط (بدون أي تحكم).
 */
class PcViewActivity : Activity() {

    private lateinit var webView: WebView
    private lateinit var spinnerQ: Spinner
    private var pcIp: String = ""
    private var fullscreen = false

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_pc_view)

        pcIp = intent.getStringExtra("ip") ?: TokenStore.firstIp(this) ?: ""
        webView = findViewById(R.id.webView)
        spinnerQ = findViewById(R.id.spinnerQuality)
        spinnerQ.adapter = ArrayAdapter.createFromResource(
            this, R.array.qualities, android.R.layout.simple_spinner_item
        ).also { it.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item) }

        webView.settings.apply {
            javaScriptEnabled = false
            builtInZoomControls = false
            displayZoomControls = false
        }

        findViewById<Button>(R.id.btnReconnect).setOnClickListener { reload() }
        findViewById<Button>(R.id.btnPause).setOnClickListener {
            webView.stopLoading()
            webView.loadUrl("about:blank")
            toast("توقف العرض مؤقتاً")
        }
        findViewById<Button>(R.id.btnFullscreen).setOnClickListener { toggleFullscreen() }
        findViewById<Button>(R.id.btnBackMain).setOnClickListener { finish() }

        if (pcIp.isEmpty()) {
            toast("لا يوجد كمبيوتر موثوق - اربط عبر Wi-Fi أولاً")
        } else {
            reload()
        }
    }

    private fun quality(): Int {
        return when (spinnerQ.selectedItemPosition) {
            0 -> 70
            2 -> 40
            else -> 55
        }
    }

    private fun reload() {
        if (pcIp.isEmpty()) return
        val token = TokenStore.tokenFor(this, pcIp) ?: ""
        webView.loadUrl("http://$pcIp:8080/?token=$token&q=${quality()}")
        toast("جارٍ الاتصال بالكمبيوتر $pcIp ...")
    }

    private fun toggleFullscreen() {
        fullscreen = !fullscreen
        if (fullscreen) {
            if (Build.VERSION.SDK_INT >= 30) {
                webView.windowInsetsController?.hide(android.view.WindowInsets.Type.systemBars())
            } else {
                @Suppress("DEPRECATION")
                webView.systemUiVisibility = (View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                        or View.SYSTEM_UI_FLAG_FULLSCREEN
                        or View.SYSTEM_UI_FLAG_HIDE_NAVIGATION)
            }
            toast("ملء الشاشة - للخروج اضغط زر الرجوع")
        } else {
            if (Build.VERSION.SDK_INT >= 30) {
                webView.windowInsetsController?.show(android.view.WindowInsets.Type.systemBars())
            } else {
                @Suppress("DEPRECATION")
                webView.systemUiVisibility = View.SYSTEM_UI_FLAG_VISIBLE
            }
        }
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }
}
