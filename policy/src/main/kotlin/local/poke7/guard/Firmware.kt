package local.poke7.guard

private const val ANDROID_11 = 30

internal fun profileFor(
    device: Device,
    installed: Map<String, InstalledApp>,
): Profile? {
    val match =
        profiles.singleOrNull { profile ->
            profile.markers.all { installed[it]?.system == true }
        } ?: return null
    val isPoke7 = device == Device("ONYX", "Poke7", ANDROID_11) && match.markers == legacy.markers
    return if (isPoke7) legacy else match
}
