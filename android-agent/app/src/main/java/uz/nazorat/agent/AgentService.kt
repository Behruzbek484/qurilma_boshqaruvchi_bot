package uz.nazorat.agent

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import androidx.core.app.NotificationCompat
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.concurrent.TimeUnit

class AgentService : Service() {

    private val client = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    private var ws: WebSocket? = null
    private var running = false
    private val handler = Handler(Looper.getMainLooper())

    companion object {
        var isRunning = false
        var statusText = "To'xtatilgan"
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        createChannel()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val notif = NotificationCompat.Builder(this, "nazorat_ch")
            .setContentTitle("Nazorat Agent")
            .setContentText("Noutbuk bilan aloqa faol")
            .setSmallIcon(android.R.drawable.ic_menu_manage)
            .setOngoing(true)
            .build()

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            startForeground(1, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            startForeground(1, notif)
        }

        running = true
        isRunning = true
        connect()
        return START_STICKY
    }

    private fun connect() {
        if (!running) return
        val prefs = getSharedPreferences("nazorat", MODE_PRIVATE)
        val rawUrl = prefs.getString("url", "")?.trim().orEmpty()
        val pin = prefs.getString("pin", "")?.trim().orEmpty()
        if (rawUrl.isEmpty() || pin.isEmpty()) {
            statusText = "Server URL yoki PIN kiritilmagan"
            return
        }

        val wsUrl = rawUrl
            .replace("https://", "wss://")
            .replace("http://", "ws://")
            .trimEnd('/') + "/ws/phone?pin=$pin"

        statusText = "Ulanmoqda..."
        val req = Request.Builder().url(wsUrl).build()
        ws = client.newWebSocket(req, object : WebSocketListener() {
            override fun onOpen(webSocket: WebSocket, response: Response) {
                statusText = "Ulangan"
            }

            override fun onMessage(webSocket: WebSocket, text: String) {
                handleCommand(webSocket, text)
            }

            override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
                statusText = "Uzildi ($code)"
                scheduleReconnect()
            }

            override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
                statusText = "Xato: ${t.message ?: "ulanmadi"}"
                scheduleReconnect()
            }
        })
    }

    private fun scheduleReconnect() {
        if (!running) return
        handler.postDelayed({ connect() }, 4000)
    }

    private fun handleCommand(webSocket: WebSocket, raw: String) {
        val json = JSONObject(raw)
        val id = json.optString("id", "")
        val cmd = json.optString("cmd", "")
        val acc = ControlAccessibilityService.instance

        when (cmd) {
            "info" -> {
                val batIntent = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val level = batIntent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
                val reply = JSONObject()
                    .put("id", id)
                    .put("model", "${Build.MANUFACTURER} ${Build.MODEL}")
                    .put("battery", level)
                webSocket.send(reply.toString())
            }
            "screen" -> {
                if (acc == null) {
                    webSocket.send(JSONObject().put("id", id).put("error", "no_acc").toString())
                    return
                }
                acc.captureScreenBase64 { b64 ->
                    val reply = JSONObject().put("id", id)
                    if (b64 != null) reply.put("image", b64)
                    webSocket.send(reply.toString())
                }
            }
            "tap" -> {
                acc?.tapNormalized(json.optDouble("rx", 0.5).toFloat(), json.optDouble("ry", 0.5).toFloat())
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "swipe" -> {
                acc?.swipeCenter(json.optInt("dy", -400))
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "key" -> {
                acc?.pressKey(json.optInt("keycode", 3))
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
        }
    }

    override fun onDestroy() {
        running = false
        isRunning = false
        statusText = "To'xtatilgan"
        ws?.close(1000, "Stopped")
        handler.removeCallbacksAndMessages(null)
        super.onDestroy()
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val ch = NotificationChannel("nazorat_ch", "Nazorat Agent", NotificationManager.IMPORTANCE_LOW)
            getSystemService(NotificationManager::class.java).createNotificationChannel(ch)
        }
    }
}
