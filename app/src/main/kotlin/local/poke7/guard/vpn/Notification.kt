package local.poke7.guard.vpn

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import local.poke7.guard.Main
import local.poke7.guard.R

private const val NOTIFICATION_ID = 8
private const val CHANNEL_ID = "guard"

internal fun Service.showFirewallNotification() {
    getSystemService(NotificationManager::class.java).createNotificationChannel(
        NotificationChannel(CHANNEL_ID, getString(R.string.channel), NotificationManager.IMPORTANCE_LOW),
    )
    val open = PendingIntent.getActivity(this, 0, Intent(this, Main::class.java), PendingIntent.FLAG_IMMUTABLE)
    startForeground(
        NOTIFICATION_ID,
        Notification
            .Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.shield)
            .setContentTitle(getString(R.string.app_name))
            .setContentText(getString(R.string.notification))
            .setContentIntent(open)
            .setOngoing(true)
            .build(),
    )
}
