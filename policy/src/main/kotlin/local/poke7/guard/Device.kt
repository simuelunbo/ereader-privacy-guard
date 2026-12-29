package local.poke7.guard

/** Manufacturer, model and Android API level reported by the reader. */
public data class Device(
    val manufacturer: String,
    val model: String,
    val sdk: Int,
)
