package com.khaled.phoneconnect

import android.Manifest
import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.view.LayoutInflater
import android.widget.ArrayAdapter
import android.widget.Button
import android.widget.ImageView
import android.widget.ListView
import android.widget.TextView
import android.widget.Toast

class MainActivity : Activity() {

    private val REQ_PROJECTION = 1001
    private val REQ_NOTIF = 1002

    private lateinit var listPcs: ListView
    private lateinit var txtWifiStatus: TextView
    private lateinit var txtAccStatus: TextView
    private lateinit var btnStream: Button
    private lateinit var btnStopStream: Button

    private val discoveredIps = ArrayList<String>()
    private val discoveredNames = ArrayList<String>()
    private var selectedIp: String = ""

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        if (Build.VERSION.SDK_INT >= 33) {
            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), REQ_NOTIF)
        }

        Discovery.startBeacon(Build.MODEL)

        listPcs = findViewById(R.id.listPcs)
        txtWifiStatus = findViewById(R.id.txtWifiStatus)
        txtAccStatus = findViewById(R.id.txtAccStatus)
        btnStream = findViewById(R.id.btnStreamToPc)
        btnStopStream = findViewById(R.id.btnStopStream)

        val adapter = ArrayAdapter(this, android.R.layout.simple_list_item_1, discoveredNames)
        listPcs.adapter = adapter
        listPcs.setOnItemClickListener { _, _, pos, _ ->
            selectedIp = discoveredIps[pos]
            txtWifiStatus.text = "المحدد: ${discoveredNames[pos]}"
        }

        Discovery.startListener { ip, name ->
            runOnUiThread {
                if (!discoveredIps.contains(ip)) {
                    discoveredIps.add(ip)
                    discoveredNames.add("$name - $ip")
                    adapter.notifyDataSetChanged()
                    if (selectedIp.isEmpty()) {
                        selectedIp = ip
                        txtWifiStatus.text = "اكتشف تلقائياً: $name ($ip)"
                    }
                }
            }
        }

        findViewById<Button>(R.id.btnPair).setOnClickListener { startPairing() }
        btnStream.setOnClickListener { startPhoneMirroring() }
        btnStopStream.setOnClickListener {
            stopService(Intent(this, ScreenStreamService::class.java))
            toast("تم إيقاف بث الشاشة")
        }
        findViewById<Button>(R.id.btnPcView).setOnClickListener {
            val ip = selectedIp.ifEmpty { TokenStore.firstIp(this) ?: "" }
            if (ip.isEmpty()) {
                toast("اربط بكمبيوتر عبر Wi-Fi أولاً")
                return@setOnClickListener
            }
            startActivity(Intent(this, PcViewActivity::class.java).putExtra("ip", ip))
        }
        findViewById<Button>(R.id.btnAccSettings).setOnClickListener {
            startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
        }
        findViewById<Button>(R.id.btnBluetooth).setOnClickListener {
            toast("Bluetooth للإقران فقط - البث يتم عبر Wi-Fi")
            startActivity(Intent(Settings.ACTION_BLUETOOTH_SETTINGS))
        }
        findViewById<ImageView>(R.id.imgOwner).setOnClickListener { showOwnerDialog() }
        findViewById<Button>(R.id.btnOwner).setOnClickListener { showOwnerDialog() }

        updateAccStatus()
    }

    override fun onResume() {
        super.onResume()
        updateAccStatus()
    }

    private fun updateAccStatus() {
        val enabled = isAccessibilityEnabled()
        txtAccStatus.text = if (enabled)
            "خدمة التحكم: مفعّلة - استخدم زر «التحكم بالهاتف» في برنامج الكمبيوتر"
        else
            "خدمة التحكم: غير مفعّلة (العرض يعمل بدونها)"
    }

    private fun isAccessibilityEnabled(): Boolean {
        val enabled = Settings.Secure.getString(
            contentResolver, Settings.Secure.ENABLED_ACCESSIBILITY_SERVICES
        ) ?: return false
        return enabled.contains(packageName)
    }

    private fun startPairing() {
        if (selectedIp.isEmpty()) {
            toast("لا يوجد كمبيوتر مكتشف - تأكد أنه على نفس شبكة Wi-Fi")
            return
        }
        val ip = selectedIp
        txtWifiStatus.text = "جارٍ الربط مع $ip ..."
        var pinDialog: AlertDialog? = null
        PairingClient.pair(
            ip = ip,
            phoneName = Build.MODEL,
            onPin = { pin ->
                runOnUiThread {
                    val v = LayoutInflater.from(this).inflate(R.layout.dialog_pin, null)
                    v.findViewById<TextView>(R.id.txtPin).text = pin
                    pinDialog = AlertDialog.Builder(this)
                        .setTitle("رمز التحقق")
                        .setView(v)
                        .setMessage("اضغط «موافق» على الكمبيوتر إذا تطابق هذا الرمز مع المعروض هناك.")
                        .setCancelable(true)
                        .setOnCancelListener { txtWifiStatus.text = "أُلغي الربط" }
                        .show()
                }
            },
            onResult = { ok, pcName, token ->
                runOnUiThread {
                    pinDialog?.dismiss()
                    if (ok && token.isNotEmpty()) {
                        TokenStore.add(this, ip, pcName, token)
                        txtWifiStatus.text = "تم الربط والتحقق مع $pcName - اضغط «عرض شاشة الهاتف على الكمبيوتر»"
                        toast("تم الربط بنجاح")
                    } else {
                        txtWifiStatus.text = "فشل الربط أو رُفض من الكمبيوتر"
                        toast("فشل الربط")
                    }
                }
            }
        )
    }

    private fun startPhoneMirroring() {
        if (TokenStore.all(this).length() == 0) {
            toast("اربط بكمبيوتر عبر Wi-Fi أولاً (بطاقة الاتصال أعلاه)")
            return
        }
        if (!isAccessibilityEnabled()) {
            AlertDialog.Builder(this)
                .setTitle("تنبيه")
                .setMessage("العرض يعمل بدون خدمة إمكانية الوصول، لكن «التحكم بالهاتف من الكمبيوتر» يحتاج تفعيلها من بطاقة التحكم.")
                .setPositiveButton("متابعة للعرض", null)
                .show()
        }
        val mgr = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
        startActivityForResult(mgr.createScreenCaptureIntent(), REQ_PROJECTION)
    }

    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        super.onActivityResult(requestCode, resultCode, data)
        if (requestCode == REQ_PROJECTION) {
            if (resultCode == RESULT_OK && data != null) {
                val i = Intent(this, ScreenStreamService::class.java)
                i.putExtra("resultCode", resultCode)
                i.putExtra("data", data)
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(i) else startService(i)
                val ips = Discovery.localIps().joinToString("\n")
                AlertDialog.Builder(this)
                    .setTitle("بدأ بث شاشة الهاتف")
                    .setMessage(
                        "على الكمبيوتر سيتم فتح شاشة الهاتف تلقائياً (الجهاز الموثوق).\n\n" +
                                "عناوين هذا الهاتف:\n$ips\n\nتأكد أن الجهازين على نفس شبكة Wi-Fi."
                    )
                    .setPositiveButton("حسناً", null)
                    .show()
            } else {
                toast("تم إلغاء إذن تسجيل الشاشة")
            }
        }
    }

    private fun showOwnerDialog() {
        val v = LayoutInflater.from(this).inflate(R.layout.dialog_owner, null)
        AlertDialog.Builder(this)
            .setView(v)
            .setPositiveButton("إغلاق", null)
            .show()
    }

    private fun toast(msg: String) {
        Toast.makeText(this, msg, Toast.LENGTH_SHORT).show()
    }
}
