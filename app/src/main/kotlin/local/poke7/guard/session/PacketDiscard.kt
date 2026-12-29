package local.poke7.guard.session

import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.isActive
import java.io.InputStream
import java.util.concurrent.atomic.AtomicLong

private const val BUFFER_BYTES = 65536

internal suspend fun InputStream.discardPackets(counter: AtomicLong) {
    val context = currentCoroutineContext()
    val packet = ByteArray(BUFFER_BYTES)
    try {
        while (context.isActive && read(packet) != -1) counter.incrementAndGet()
    } finally {
        packet.fill(0)
    }
}
