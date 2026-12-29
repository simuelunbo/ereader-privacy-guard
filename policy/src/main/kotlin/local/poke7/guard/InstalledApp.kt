package local.poke7.guard

/** Properties of an installed package that affect eligibility for blocking. */
public data class InstalledApp(
    val system: Boolean,
    val shared: Boolean,
    val enabled: Boolean = true,
)
