package com.khaled.phoneconnect

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

/**
 * يخزن الأجهزة الموثوقة (الكمبيوترات) مع رموز الأمان الخاصة بالربط.
 * JSON: [{"ip":"...","name":"...","token":"..."}]
 */
object TokenStore {
    private const val PREFS = "kpc_trusted"
    private const val KEY = "devices"

    private fun arr(ctx: Context): JSONArray {
        val s = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getString(KEY, "[]") ?: "[]"
        return try {
            JSONArray(s)
        } catch (e: Exception) {
            JSONArray()
        }
    }

    private fun save(ctx: Context, a: JSONArray) {
        ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, a.toString()).apply()
    }

    fun add(ctx: Context, ip: String, name: String, token: String) {
        val a = arr(ctx)
        for (i in 0 until a.length()) {
            val o = a.getJSONObject(i)
            if (o.optString("ip") == ip) {
                o.put("name", name)
                o.put("token", token)
                save(ctx, a)
                return
            }
        }
        a.put(JSONObject().put("ip", ip).put("name", name).put("token", token))
        save(ctx, a)
    }

    fun remove(ctx: Context, ip: String) {
        val a = arr(ctx)
        val out = JSONArray()
        for (i in 0 until a.length()) {
            if (a.getJSONObject(i).optString("ip") != ip) out.put(a.getJSONObject(i))
        }
        save(ctx, out)
    }

    fun tokens(ctx: Context): List<String> {
        val a = arr(ctx)
        val list = ArrayList<String>()
        for (i in 0 until a.length()) list.add(a.getJSONObject(i).optString("token"))
        return list
    }

    fun tokenFor(ctx: Context, ip: String): String? {
        val a = arr(ctx)
        for (i in 0 until a.length()) {
            val o = a.getJSONObject(i)
            if (o.optString("ip") == ip) return o.optString("token")
        }
        return null
    }

    fun isValid(ctx: Context, token: String): Boolean {
        return token.isNotEmpty() && tokens(ctx).contains(token)
    }

    fun all(ctx: Context): JSONArray = arr(ctx)

    fun firstIp(ctx: Context): String? {
        val a = arr(ctx)
        return if (a.length() > 0) a.getJSONObject(0).optString("ip") else null
    }
}
