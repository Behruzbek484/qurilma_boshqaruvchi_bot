package uz.nazorat.agent

import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import androidx.appcompat.app.AppCompatActivity
import androidx.core.content.ContextCompat

class MainActivity : AppCompatActivity() {

    private lateinit var statusView: TextView
    private lateinit var urlInput: EditText
    private lateinit var pinInput: EditText

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val prefs = getSharedPreferences("nazorat", MODE_PRIVATE)
        val layout = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(48, 48, 48, 48)
        }

        statusView = TextView(this).apply { textSize = 16f }
        urlInput = EditText(this).apply {
            hint = "Server URL (masalan: https://...trycloudflare.com)"
            setText(prefs.getString("url", ""))
        }
        pinInput = EditText(this).apply {
            hint = "Bot PIN kodi"
            setText(prefs.getString("pin", ""))
        }

        val accBtn = Button(this).apply {
            text = "1. Maxsus imkoniyatlar (Accessibility) ruxsati"
            setOnClickListener {
                startActivity(Intent(Settings.ACTION_ACCESSIBILITY_SETTINGS))
            }
        }

        val startBtn = Button(this).apply {
            text = "2. Saqlash va Ulash"
            setOnClickListener {
                prefs.edit()
                    .putString("url", urlInput.text.toString().trim())
                    .putString("pin", pinInput.text.toString().trim())
                    .apply()
                stopService(Intent(this@MainActivity, AgentService::class.java))
                val svc = Intent(this@MainActivity, AgentService::class.java)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                    ContextCompat.startForegroundService(this@MainActivity, svc)
                } else {
                    startService(svc)
                }
                refreshStatus()
            }
        }

        val stopBtn = Button(this).apply {
            text = "To'xtatish"
            setOnClickListener {
                stopService(Intent(this@MainActivity, AgentService::class.java))
                refreshStatus()
            }
        }

        layout.addView(statusView)
        layout.addView(urlInput)
        layout.addView(pinInput)
        layout.addView(accBtn)
        layout.addView(startBtn)
        layout.addView(stopBtn)
        setContentView(layout)
    }

    override fun onResume() {
        super.onResume()
        refreshStatus()
    }

    private fun refreshStatus() {
        val acc = if (ControlAccessibilityService.instance != null) "Yoqilgan" else "Yoqilmagan"
        statusView.text = "Holat: ${AgentService.statusText}\nAccessibility: $acc"
    }
}
