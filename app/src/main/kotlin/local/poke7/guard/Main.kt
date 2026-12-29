package local.poke7.guard

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.VpnService
import android.os.Bundle
import android.provider.Settings
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import local.poke7.guard.inventory.currentPlan
import local.poke7.guard.inventory.displayName
import local.poke7.guard.ui.FirewallModel
import local.poke7.guard.ui.FirewallScreen

/** Hosts the firewall screen and handles Android permission results. */
class Main : ComponentActivity() {
    private val permission =
        registerForActivityResult(ActivityResultContracts.StartActivityForResult()) {
            if (it.resultCode == RESULT_OK) connect() else showMessage(R.string.denied)
        }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val packages = applicationContext.packageManager
        setContent {
            val model = viewModel { FirewallModel(firewallStatus, packages::currentPlan, packages::displayName) }
            val screen by model.screen.collectAsStateWithLifecycle()
            FirewallScreen(screen, ::start, ::openSettings)
        }
    }

    private fun start() {
        try {
            val request = VpnService.prepare(this)
            if (request == null) connect() else permission.launch(request)
        } catch (_: ActivityNotFoundException) {
            showMessage(R.string.failed)
        } catch (_: SecurityException) {
            showMessage(R.string.failed)
        }
    }

    private fun openSettings() {
        if (!open(Settings.ACTION_VPN_SETTINGS) && !open(Settings.ACTION_SETTINGS)) {
            showMessage(R.string.settings_unavailable)
        }
    }

    private fun open(action: String): Boolean =
        try {
            startActivity(Intent(action))
            true
        } catch (_: ActivityNotFoundException) {
            false
        } catch (_: SecurityException) {
            false
        }

    private fun connect() {
        try {
            startForegroundService(Intent(this, Guard::class.java))
        } catch (_: IllegalStateException) {
            showMessage(R.string.failed)
        } catch (_: SecurityException) {
            showMessage(R.string.failed)
        }
    }

    private fun showMessage(message: Int) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show()
    }
}
