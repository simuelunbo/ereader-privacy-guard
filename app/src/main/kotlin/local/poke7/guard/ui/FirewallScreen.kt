package local.poke7.guard.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.BasicText
import androidx.compose.foundation.verticalScroll
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.pluralStringResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import local.poke7.guard.R

private val body = TextStyle(color = Color.Black, fontSize = 18.sp, lineHeight = 26.sp)
private val section = body.copy(fontSize = 20.sp, lineHeight = 28.sp, fontWeight = FontWeight.Bold)
private val title = section.copy(fontSize = 32.sp, lineHeight = 40.sp)

@Composable
internal fun FirewallScreen(
    state: ScreenState?,
    start: () -> Unit,
    settings: () -> Unit,
) {
    Column(
        modifier =
            Modifier
                .fillMaxSize()
                .background(Color.White)
                .verticalScroll(rememberScrollState())
                .padding(20.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        BasicText(stringResource(R.string.app_name), style = section)
        if (state == null) {
            BasicText(stringResource(R.string.checking), style = body)
            return@Column
        }
        BasicText(stringResource(state.title), modifier = Modifier.semantics { heading() }, style = title)
        if (state.profile == null) {
            BasicText(stringResource(R.string.no_match_hint), style = body)
            Action(R.string.settings, onClick = settings)
            return@Column
        }
        BlockingScope(state)
        if (state.startFailed) BasicText(stringResource(R.string.failed), style = body)
        if (state.canStart) Action(R.string.start, primary = true, onClick = start)
        Action(R.string.settings, onClick = settings)
        Heading(R.string.automatic)
        BasicText(stringResource(R.string.hint), style = body)
        if (state.isBlocking) BasicText(stringResource(R.string.stop), style = body)
        TargetApps(state.apps, state.readDroppedPackets)
    }
}

@Composable
private fun BlockingScope(state: ScreenState) {
    val count = state.apps.size
    BasicText(pluralStringResource(R.plurals.selected, count, state.profile.orEmpty(), count), style = section)
    BasicText(stringResource(R.string.explain), style = body)
    if (state.includesSharedUid) BasicText(stringResource(R.string.shared), style = body)
}

@Composable
private fun TargetApps(
    apps: List<TargetApp>,
    readDroppedPackets: (() -> Long)?,
) {
    var showPackages by rememberSaveable { mutableStateOf(false) }
    Heading(R.string.apps)
    Action(if (showPackages) R.string.hide_packages else R.string.show_packages) {
        showPackages = !showPackages
    }
    if (showPackages && readDroppedPackets != null) {
        // Sample on demand so incoming packets never trigger screen updates.
        val count = remember(readDroppedPackets) { readDroppedPackets() }
        BasicText(stringResource(R.string.packets, count), style = body)
    }
    for (app in apps) {
        BasicText(app.name, style = body)
        if (showPackages && app.name != app.packageName) {
            BasicText(app.packageName, style = body)
        }
    }
}

@Composable
private fun Heading(label: Int) {
    BasicText(
        stringResource(label),
        modifier = Modifier.padding(top = 8.dp).semantics { heading() },
        style = section,
    )
}

@Composable
private fun Action(
    label: Int,
    primary: Boolean = false,
    onClick: () -> Unit,
) {
    BasicText(
        stringResource(label),
        modifier =
            Modifier
                .fillMaxWidth()
                .heightIn(min = 52.dp)
                .background(if (primary) Color.Black else Color.White)
                .border(2.dp, Color.Black)
                .clickable(role = Role.Button, onClick = onClick)
                .padding(12.dp),
        style = section.copy(color = if (primary) Color.White else Color.Black, textAlign = TextAlign.Center),
    )
}
