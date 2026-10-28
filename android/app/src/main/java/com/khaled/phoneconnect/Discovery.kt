package com.khaled.phoneconnect

import java.net.DatagramPacket
import java.net.DatagramSocket
import java.net.Inet4Address
import java.net.InetAddress
import java.net.NetworkInterface
import java.net.SocketTimeoutException
import java.util.concurrent.CopyOnWriteArrayList

object Discovery {
    const val BEACON_PORT = 19010
    const val LISTEN_PORT = 19011

    @Volatile
    var running = true

    val discoveredPcs = CopyOnWriteArrayList<Pair<String, String>>() // ip to name

    fun localIps(): List<String> {
        val list = ArrayList<String>()
        try {
            val enums = NetworkInterface.getNetworkInterfaces() ?: return listOf("127.0.0.1")
            for (ni in enums) {
                if (!ni.isUp || ni.isLoopback) continue
                val addrs = ni.inetAddresses
                while (addrs.hasMoreElements()) {
                    val a = addrs.nextElement()
                    if (a is Inet4Address && !a.isLoopbackAddress) list.add(a.hostAddress ?: continue)
                }
            }
        } catch (e: Exception) {
        }
        if (list.isEmpty()) list.add("127.0.0.1")
        return list
    }

    fun broadcastTargets(): List<String> {
        val targets = ArrayList<String>()
        for (ip in localIps()) {
            val p = ip.split(".")
            if (p.size == 4) targets.add("${p[0]}.${p[1]}.${p[2]}.255")
        }
        targets.add("255.255.255.255")
        return targets
    }

    fun sendBroadcast(payload: String) {
        try {
            val sock = DatagramSocket()
            sock.broadcast = true
            val data = payload.toByteArray()
            for (t in broadcastTargets()) {
                try {
                    sock.send(DatagramPacket(data, data.size, InetAddress.getByName(t), BEACON_PORT))
                } catch (e: Exception) {
                }
            }
            sock.close()
        } catch (e: Exception) {
        }
    }

    fun startBeacon(phoneName: String) {
        Thread {
            while (running) {
                sendBroadcast("KPC2 PHONE $phoneName")
                try {
                    Thread.sleep(2000)
                } catch (e: Exception) {
                }
            }
        }.start()
    }

    fun startListener(onPc: (String, String) -> Unit) {
        Thread {
            try {
                val sock = DatagramSocket(LISTEN_PORT)
                sock.soTimeout = 1000
                val buf = ByteArray(4096)
                while (running) {
                    try {
                        val p = DatagramPacket(buf, buf.size)
                        sock.receive(p)
                        val text = String(p.data, 0, p.length)
                        val parts = text.split(' ')
                        if (parts.size < 3 || parts[0] != "KPC2" || parts[1] != "PC") continue
                        val ip = p.address.hostAddress ?: continue
                        val name = parts.subList(2, parts.size).joinToString(" ")
                        if (discoveredPcs.none { it.first == ip }) {
                            discoveredPcs.add(Pair(ip, name))
                            onPc(ip, name)
                        }
                    } catch (e: SocketTimeoutException) {
                    } catch (e: Exception) {
                        break
                    }
                }
            } catch (e: Exception) {
            }
        }.start()
    }
}
