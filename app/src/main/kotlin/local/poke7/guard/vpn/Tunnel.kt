package local.poke7.guard.vpn

import android.content.pm.PackageManager
import android.net.VpnService
import android.os.Build
import android.os.ParcelFileDescriptor
import local.poke7.guard.Plan
import java.io.InputStream

private const val IPV4_HOST = 32
private const val IPV6_HOST = 128

internal fun VpnService.Builder.openTunnel(
    plan: Plan,
    name: String,
): InputStream? {
    // With no allowed applications Android would route every app into the VPN.
    require(plan.packages.isNotEmpty())
    setSession(name)
        .setBlocking(true)
        .addAddress("192.0.2.1", IPV4_HOST)
        .addAddress("fd12:abcd:707::1", IPV6_HOST)
        .addDnsServer("192.0.2.2")
        .addRoute("0.0.0.0", 0)
        .addRoute("::", 0)
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) setMetered(false)
    try {
        plan.packages.forEach { addAllowedApplication(it) }
    } catch (_: PackageManager.NameNotFoundException) {
        // If an app disappeared after discovery, do not establish a partial list.
        return null
    }
    return establish()?.let { ParcelFileDescriptor.AutoCloseInputStream(it) }
}
