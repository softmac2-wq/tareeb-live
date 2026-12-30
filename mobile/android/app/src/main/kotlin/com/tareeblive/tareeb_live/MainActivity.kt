package com.tareeblive.tareeb_live

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.provider.Settings
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val channelName = "com.tareeblive.tareeb_live/overlay"

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, channelName)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "hasOverlayPermission" -> {
                        val granted = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                            Settings.canDrawOverlays(this)
                        } else {
                            true
                        }
                        result.success(granted)
                    }
                    "requestOverlayPermission" -> {
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M && !Settings.canDrawOverlays(this)) {
                            val intent = Intent(
                                Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                                Uri.parse("package:$packageName")
                            )
                            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                            startActivity(intent)
                        }
                        result.success(true)
                    }
                    "showOverlay" -> {
                        val granted = Build.VERSION.SDK_INT < Build.VERSION_CODES.M || Settings.canDrawOverlays(this)
                        if (!granted) {
                            result.success(false)
                            return@setMethodCallHandler
                        }
                        val intent = Intent(this, FloatingOverlayService::class.java).apply {
                            action = FloatingOverlayService.ACTION_SHOW
                            putExtra(FloatingOverlayService.EXTRA_ARABIC, call.argument<String>("arabic") ?: "")
                            putExtra(FloatingOverlayService.EXTRA_ORIGINAL, call.argument<String>("original") ?: "")
                        }
                        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                            startForegroundService(intent)
                        } else {
                            startService(intent)
                        }
                        result.success(true)
                    }
                    "updateOverlayText" -> {
                        if (FloatingOverlayService.isRunning) {
                            val intent = Intent(this, FloatingOverlayService::class.java).apply {
                                action = FloatingOverlayService.ACTION_UPDATE
                                putExtra(FloatingOverlayService.EXTRA_ARABIC, call.argument<String>("arabic") ?: "")
                                putExtra(FloatingOverlayService.EXTRA_ORIGINAL, call.argument<String>("original") ?: "")
                            }
                            startService(intent)
                            result.success(true)
                        } else {
                            result.success(false)
                        }
                    }
                    "hideOverlay" -> {
                        val intent = Intent(this, FloatingOverlayService::class.java).apply {
                            action = FloatingOverlayService.ACTION_HIDE
                        }
                        stopService(intent)
                        result.success(true)
                    }
                    "isOverlayRunning" -> {
                        result.success(FloatingOverlayService.isRunning)
                    }
                    else -> result.notImplemented()
                }
            }
    }
}
