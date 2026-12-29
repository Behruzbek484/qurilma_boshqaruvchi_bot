package uz.nazorat.agent

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.ClipData
import android.content.ClipboardManager
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.media.AudioManager
import android.media.RingtoneManager
import android.net.Uri
import android.os.BatteryManager
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.os.VibrationEffect
import android.os.Vibrator
import android.speech.tts.TextToSpeech
import android.view.KeyEvent
import android.widget.Toast
import androidx.core.app.NotificationCompat
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.util.Locale
import java.util.concurrent.TimeUnit

class AgentService : Service() {

    private val client = OkHttpClient.Builder()
        .pingInterval(20, TimeUnit.SECONDS)
        .build()

    private var ws: WebSocket? = null
    private var running = false
    private val handler = Handler(Looper.getMainLooper())
    private var tts: TextToSpeech? = null

    companion object {
        var isRunning = false
        var statusText = "To'xtatilgan"
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        createChannel()
        tts = TextToSpeech(this) { status ->
            if (status == TextToSpeech.SUCCESS) {
                tts?.language = Locale("uz", "UZ")
            }
        }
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
        val am = getSystemService(AUDIO_SERVICE) as AudioManager

        when (cmd) {
            "info" -> {
                val batIntent = registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
                val level = batIntent?.getIntExtra(BatteryManager.EXTRA_LEVEL, -1) ?: -1
                val status = batIntent?.getIntExtra(BatteryManager.EXTRA_STATUS, -1) ?: -1
                val charging = status == BatteryManager.BATTERY_STATUS_CHARGING || status == BatteryManager.BATTERY_STATUS_FULL
                val vol = am.getStreamVolume(AudioManager.STREAM_MUSIC)
                val maxVol = am.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
                val reply = JSONObject()
                    .put("id", id)
                    .put("model", "${Build.MANUFACTURER} ${Build.MODEL}")
                    .put("android", Build.VERSION.RELEASE)
                    .put("battery", level)
                    .put("charging", charging)
                    .put("volume", "$vol/$maxVol")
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
                val dur = if (json.optBoolean("long", false)) 650L else 50L
                acc?.tapNormalized(json.optDouble("rx", 0.5).toFloat(), json.optDouble("ry", 0.5).toFloat(), dur)
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "swipe" -> {
                val dir = json.optString("dir", "")
                if (dir.isNotEmpty()) {
                    acc?.swipeDirection(dir)
                } else {
                    acc?.swipeDirection(if (json.optInt("dy", -400) < 0) "up" else "down")
                }
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "key" -> {
                acc?.pressKey(json.optInt("keycode", 3))
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "type" -> {
                val ok = acc?.typeText(json.optString("text", "")) ?: false
                webSocket.send(JSONObject().put("id", id).put("ok", ok).toString())
            }
            "volume" -> {
                when (json.optString("dir", "up")) {
                    "up" -> am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_RAISE, AudioManager.FLAG_SHOW_UI)
                    "down" -> am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_LOWER, AudioManager.FLAG_SHOW_UI)
                    "mute" -> am.adjustStreamVolume(AudioManager.STREAM_MUSIC, AudioManager.ADJUST_TOGGLE_MUTE, AudioManager.FLAG_SHOW_UI)
                }
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "media" -> {
                val code = when (json.optString("action", "play_pause")) {
                    "next" -> KeyEvent.KEYCODE_MEDIA_NEXT
                    "prev" -> KeyEvent.KEYCODE_MEDIA_PREVIOUS
                    else -> KeyEvent.KEYCODE_MEDIA_PLAY_PAUSE
                }
                am.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_DOWN, code))
                am.dispatchMediaKeyEvent(KeyEvent(KeyEvent.ACTION_UP, code))
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "vibrate" -> {
                val vib = getSystemService(VIBRATOR_SERVICE) as Vibrator
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    vib.vibrate(VibrationEffect.createOneShot(700, VibrationEffect.DEFAULT_AMPLITUDE))
                } else {
                    @Suppress("DEPRECATION")
                    vib.vibrate(700)
                }
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "alarm" -> {
                try {
                    val uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM)
                        ?: RingtoneManager.getDefaultUri(RingtoneManager.TYPE_RINGTONE)
                    val ring = RingtoneManager.getRingtone(this, uri)
                    ring?.play()
                    handler.postDelayed({ ring?.stop() }, 5000)
                } catch (_: Exception) {}
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "toast" -> {
                val msg = json.optString("text", "")
                handler.post { Toast.makeText(applicationContext, msg, Toast.LENGTH_LONG).show() }
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "say" -> {
                val msg = json.optString("text", "")
                if (msg.isNotEmpty()) {
                    tts?.speak(msg, TextToSpeech.QUEUE_FLUSH, null, "nazorat_tts")
                }
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "open_url" -> {
                val url = json.optString("url", "")
                if (url.isNotEmpty()) {
                    val i = Intent(Intent.ACTION_VIEW, Uri.parse(url)).apply {
                        addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                    }
                    startActivity(i)
                }
                webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
            }
            "get_clip" -> {
                handler.post {
                    val cm = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
                    val txt = cm.primaryClip?.getItemAt(0)?.text?.toString().orEmpty()
                    webSocket.send(JSONObject().put("id", id).put("text", txt).toString())
                }
            }
            "set_clip" -> {
                val txt = json.optString("text", "")
                handler.post {
                    val cm = getSystemService(CLIPBOARD_SERVICE) as ClipboardManager
                    cm.setPrimaryClip(ClipData.newPlainText("bot", txt))
                    webSocket.send(JSONObject().put("id", id).put("ok", true).toString())
                }
            }
        }
    }

    override fun onDestroy() {
        running = false
        isRunning = false
        statusText = "To'xtatilgan"
        ws?.close(1000, "Stopped")
        tts?.shutdown()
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
