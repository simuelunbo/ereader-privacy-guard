package local.poke7.guard.session

import local.poke7.guard.Plan

internal class Blocking(
    val plan: Plan,
    val readDroppedPackets: () -> Long,
) : FirewallStatus
