package local.poke7.guard.ui

internal data class ScreenState(
    val title: Int,
    val startFailed: Boolean,
    val profile: String?,
    val apps: List<TargetApp>,
    val includesSharedUid: Boolean,
    val readDroppedPackets: (() -> Long)?,
) {
    val isBlocking: Boolean get() = readDroppedPackets != null
    val canStart: Boolean get() = apps.isNotEmpty() && !isBlocking
}
