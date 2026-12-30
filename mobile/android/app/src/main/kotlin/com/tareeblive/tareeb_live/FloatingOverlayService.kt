package com.tareeblive.tareeb_live

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.Build
import android.os.IBinder
import android.util.TypedValue
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.LinearLayout
import android.widget.TextView

class FloatingOverlayService : Service() {

    companion object {
        const val ACTION_SHOW = "com.tareeblive.ACTION_SHOW"
        const val ACTION_UPDATE = "com.tareeblive.ACTION_UPDATE"
        const val ACTION_HIDE = "com.tareeblive.ACTION_HIDE"
        const val EXTRA_ARABIC = "arabic_text"
        const val EXTRA_ORIGINAL = "original_text"
        private const val CHANNEL_ID = "tareeb_overlay_channel"
        private const val NOTIFICATION_ID = 4102

        @Volatile
        var isRunning: Boolean = false
    }

    private var windowManager: WindowManager? = null
    private var overlayRoot: LinearLayout? = null
    private var arabicView: TextView? = null
    private var originalView: TextView? = null
    private var layoutParams: WindowManager.LayoutParams? = null

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        createNotificationChannel()
        val notification = buildNotification()
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.UPSIDE_DOWN_CAKE) {
            startForeground(
                NOTIFICATION_ID,
                notification,
                ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
            )
        } else {
            startForeground(NOTIFICATION_ID, notification)
        }
        setupOverlayView()
        isRunning = true
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_HIDE -> {
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_UPDATE, ACTION_SHOW -> {
                val ar = intent.getStringExtra(EXTRA_ARABIC)
                val orig = intent.getStringExtra(EXTRA_ORIGINAL)
                if (!ar.isNullOrBlank()) {
                    arabicView?.text = ar
                }
                if (orig != null) {
                    originalView?.text = orig
                    originalView?.visibility = if (orig.isBlank()) View.GONE else View.VISIBLE
                }
            }
        }
        return START_STICKY
    }

    override fun onDestroy() {
        isRunning = false
        try {
            if (overlayRoot != null) {
                windowManager?.removeView(overlayRoot)
            }
        } catch (_: Exception) {
        }
        overlayRoot = null
        super.onDestroy()
    }

    private fun setupOverlayView() {
        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager
        val overlayType = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_PHONE
        }

        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            overlayType,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.BOTTOM or Gravity.CENTER_HORIZONTAL
            y = 140
        }
        layoutParams = params

        val container = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(36, 22, 36, 22)
            layoutDirection = View.LAYOUT_DIRECTION_RTL
            background = GradientDrawable().apply {
                setColor(Color.parseColor("#DD0B1020"))
                cornerRadius = 32f
                setStroke(2, Color.parseColor("#38BDF8"))
            }
        }

        val arTv = TextView(this).apply {
            text = "تعريب لايف نشط — الترجمة الفورية تظهر هنا"
            setTextColor(Color.WHITE)
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 18f)
            gravity = Gravity.CENTER
            textDirection = View.TEXT_DIRECTION_RTL
        }

        val origTv = TextView(this).apply {
            text = "Ta'reeb Live Floating Overlay"
            setTextColor(Color.parseColor("#94A3B8"))
            setTextSize(TypedValue.COMPLEX_UNIT_SP, 12f)
            gravity = Gravity.CENTER
            setPadding(0, 6, 0, 0)
        }

        container.addView(arTv)
        container.addView(origTv)

        var initialY = 0
        var initialTouchY = 0f
        container.setOnTouchListener { _, event ->
            when (event.action) {
                MotionEvent.ACTION_DOWN -> {
                    initialY = params.y
                    initialTouchY = event.rawY
                    true
                }
                MotionEvent.ACTION_MOVE -> {
                    params.y = initialY - (event.rawY - initialTouchY).toInt()
                    windowManager?.updateViewLayout(container, params)
                    true
                }
                else -> false
            }
        }

        overlayRoot = container
        arabicView = arTv
        originalView = origTv

        try {
            windowManager?.addView(container, params)
        } catch (_: Exception) {
            stopSelf()
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "تعريب لايف — الشريط العائم",
                NotificationManager.IMPORTANCE_LOW
            )
            val nm = getSystemService(NotificationManager::class.java)
            nm?.createNotificationChannel(channel)
        }
    }

    private fun buildNotification(): Notification {
        val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            Notification.Builder(this, CHANNEL_ID)
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(this)
        }
        return builder
            .setContentTitle("تعريب لايف نشط")
            .setContentText("الشريط العائم جاهز لتعريب الفيديوهات والألعاب والشاشة")
            .setSmallIcon(android.R.drawable.ic_menu_compass)
            .build()
    }
}
