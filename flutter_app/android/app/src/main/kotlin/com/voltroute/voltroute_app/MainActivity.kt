package com.voltroute.voltroute_app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    companion object {
        private const val CHANNEL_NAME = "voltroute/local_notifications"
        private const val NOTIF_CHANNEL_ID = "voltroute_live_charging"
        private const val ONGOING_NOTIF_ID = 4101
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL_NAME)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "showOngoing" -> {
                        val title = call.argument<String>("title") ?: "VoltRoute Charging Live"
                        val body = call.argument<String>("body") ?: "Live billing in progress"
                        postNotification(title = title, body = body, ongoing = true)
                        result.success(true)
                    }
                    "showNotice" -> {
                        val title = call.argument<String>("title") ?: "VoltRoute Charging Update"
                        val body = call.argument<String>("body") ?: ""
                        postNotification(title = title, body = body, ongoing = false)
                        result.success(true)
                    }
                    "cancelOngoing" -> {
                        cancelOngoingNotification()
                        result.success(true)
                    }
                    else -> result.notImplemented()
                }
            }
    }

    private fun postNotification(title: String, body: String, ongoing: Boolean) {
        try {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                val ch = NotificationChannel(
                    NOTIF_CHANNEL_ID,
                    "Live Charging Status",
                    NotificationManager.IMPORTANCE_LOW
                )
                nm.createNotificationChannel(ch)
            }
            val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                Notification.Builder(this, NOTIF_CHANNEL_ID)
            } else {
                @Suppress("DEPRECATION")
                Notification.Builder(this)
            }
            builder.setSmallIcon(applicationInfo.icon)
                .setContentTitle(title)
                .setContentText(body)
                .setOngoing(ongoing)
                .setOnlyAlertOnce(true)
                .setAutoCancel(!ongoing)
            nm.notify(ONGOING_NOTIF_ID, builder.build())
        } catch (_: SecurityException) {
            // Ignored when notification permission is not yet granted on Android 13+.
        } catch (_: Exception) {
        }
    }

    private fun cancelOngoingNotification() {
        try {
            val nm = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            nm.cancel(ONGOING_NOTIF_ID)
        } catch (_: Exception) {
        }
    }
}
