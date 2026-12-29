package local.poke7.guard.session

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancel
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import local.poke7.guard.Plan
import java.io.Closeable
import java.io.IOException
import java.io.InputStream
import java.util.concurrent.atomic.AtomicLong

// Android replaces the current VPN when establish succeeds, even across service instances.
private val tunnelCreation = Mutex()

/** One service lifetime. Start, close and status changes run on the main dispatcher. */
internal class FirewallSession(
    private val resolve: () -> Plan?,
    private val connect: (Plan) -> InputStream?,
    private val publish: (FirewallStatus) -> Unit,
    private val stop: () -> Unit,
    private val main: CoroutineDispatcher = Dispatchers.Main.immediate,
    private val io: CoroutineDispatcher = Dispatchers.IO,
) : Closeable {
    private val scope = CoroutineScope(main)
    private var started = false
    private var active: InputStream? = null

    fun start() {
        if (started) return
        started = true
        scope.launch {
            val result = runTunnel()
            ensureActive()
            active = null
            publish(result)
            stop()
        }
    }

    private suspend fun runTunnel(): Inactive =
        try {
            withContext(io) {
                val plan = resolve()?.takeIf { it.packages.isNotEmpty() } ?: return@withContext Inactive.FAILED
                val stream =
                    tunnelCreation.withLock {
                        ensureActive()
                        connect(plan)
                    } ?: return@withContext Inactive.FAILED
                stream.use {
                    val count = AtomicLong()
                    withContext(main) {
                        ensureActive()
                        active = it
                        publish(Blocking(plan, count::get))
                    }
                    it.discardPackets(count)
                }
                Inactive.OFF
            }
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (_: IOException) {
            if (active == null) Inactive.FAILED else Inactive.OFF
        } catch (_: RuntimeException) {
            Inactive.FAILED
        }

    override fun close() {
        scope.cancel()
        // Cancelling a coroutine alone cannot wake a blocking VPN file descriptor.
        val stream = active ?: return
        active = null
        publish(Inactive.OFF)
        try {
            stream.close()
        } catch (_: IOException) {
            // Android may already have revoked the VPN.
        }
    }
}
