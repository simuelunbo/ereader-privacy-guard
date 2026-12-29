package local.poke7.guard.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flowOn
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import local.poke7.guard.Plan
import local.poke7.guard.R
import local.poke7.guard.session.Blocking
import local.poke7.guard.session.FirewallStatus
import local.poke7.guard.session.Inactive

internal class FirewallModel(
    status: StateFlow<FirewallStatus>,
    private val preview: () -> Plan?,
    private val label: (String) -> String,
    io: CoroutineDispatcher = Dispatchers.IO,
) : ViewModel() {
    val screen: StateFlow<ScreenState?> =
        status
            .map(::toScreen)
            .flowOn(io)
            .stateIn(viewModelScope, SharingStarted.WhileSubscribed(replayExpirationMillis = 0), null)

    private fun toScreen(status: FirewallStatus): ScreenState {
        // A live VPN keeps the list it started with, even if installed packages change.
        val active = status as? Blocking
        val plan = active?.plan ?: preview()
        val title =
            when {
                active != null -> R.string.running
                plan == null -> R.string.no_match
                status == Inactive.FAILED -> R.string.start_failed
                else -> R.string.off
            }
        return ScreenState(
            title = title,
            startFailed = status == Inactive.FAILED,
            profile = plan?.profile,
            apps = plan?.packages.orEmpty().map { TargetApp(label(it), it) },
            includesSharedUid = plan?.includesSharedUid == true,
            readDroppedPackets = active?.readDroppedPackets,
        )
    }
}
