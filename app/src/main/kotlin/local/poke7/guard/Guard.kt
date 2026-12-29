package local.poke7.guard

import android.content.Intent
import android.net.VpnService
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import local.poke7.guard.inventory.currentPlan
import local.poke7.guard.session.FirewallSession
import local.poke7.guard.session.FirewallStatus
import local.poke7.guard.session.Inactive
import local.poke7.guard.vpn.openTunnel
import local.poke7.guard.vpn.showFirewallNotification

// Activity and service share a process. Only the service can publish VPN status.
private val current = MutableStateFlow<FirewallStatus>(Inactive.OFF)
internal val firewallStatus = current.asStateFlow()

/** Android entry point for manual starts and Always-on VPN. */
class Guard : VpnService() {
    private val session =
        FirewallSession(
            resolve = { packageManager.currentPlan() },
            connect = { plan -> Builder().openTunnel(plan, getString(R.string.app_name)) },
            publish = { current.value = it },
            stop = { stopSelf() },
        )

    override fun onStartCommand(
        intent: Intent?,
        flags: Int,
        startId: Int,
    ): Int {
        showFirewallNotification()
        session.start()
        return START_STICKY
    }

    override fun onDestroy() {
        session.close()
        super.onDestroy()
    }
}
