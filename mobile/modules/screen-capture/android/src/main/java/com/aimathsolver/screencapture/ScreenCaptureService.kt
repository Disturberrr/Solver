package com.aimathsolver.screencapture

import android.app.Activity
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Bitmap
import android.graphics.PixelFormat
import android.hardware.display.DisplayManager
import android.hardware.display.VirtualDisplay
import android.media.ImageReader
import android.media.projection.MediaProjection
import android.media.projection.MediaProjectionManager
import android.net.Uri
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.os.IBinder
import android.os.SystemClock
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import java.io.File
import java.io.FileOutputStream
import java.io.IOException
import kotlin.math.abs
import kotlin.math.max

/**
 * Видимый сервис захвата. Раз в секунду берёт кадр и отдаёт его, только если картинка изменилась и перестала двигаться.
 * Окна с FLAG_SECURE (банки, пароли, защищённые экзамены) система отдаёт чёрными — это поведение не обходится.
 */
class ScreenCaptureService : Service() {
  private lateinit var thread: HandlerThread
  private lateinit var handler: Handler
  private var projection: MediaProjection? = null
  private var display: VirtualDisplay? = null
  private var reader: ImageReader? = null
  private var lastPrint: IntArray? = null
  private var lastBitmap: Bitmap? = null
  private var previousPrint: IntArray? = null
  private var unsettled = 0
  private var ticks = 0
  @Volatile private var quietUntil = 0L
  @Volatile private var force = false

  private val tick = object : Runnable {
    override fun run() {
      grab()
      // таймеры JS в фоне стоят, поэтому время для сброса зависшего запроса отсчитывает сервис
      if (++ticks % TICKS_PER_BEAT == 0) onBeat?.invoke()
      handler.postDelayed(this, INTERVAL_MS)
    }
  }

  private val projectionCallback = object : MediaProjection.Callback() {
    override fun onStop() = stopSelf()
  }

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onCreate() {
    super.onCreate()
    thread = HandlerThread("screen-capture").apply { start() }
    handler = Handler(thread.looper)
    instance = this
  }

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    if (intent?.action == ACTION_STOP) {
      stopSelf()
      return START_NOT_STICKY
    }
    // Android 14+: сначала foreground-сервис нужного типа, затем getMediaProjection
    val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PROJECTION else 0
    ServiceCompat.startForeground(this, NOTIFICATION_ID, notification("Демонстрация экрана включена", "Ищем учебные задания"), type)

    val code = intent?.getIntExtra(EXTRA_CODE, Activity.RESULT_CANCELED) ?: Activity.RESULT_CANCELED
    val data = readData(intent)
    if (code != Activity.RESULT_OK || data == null || projection != null) {
      if (projection == null) stopSelf()
      return START_NOT_STICKY
    }
    val manager = getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
    projection = manager.getMediaProjection(code, data)?.also {
      it.registerCallback(projectionCallback, handler)
      openDisplay(it)
      handler.postDelayed(tick, FIRST_DELAY_MS)
    }
    if (projection == null) stopSelf()
    return START_NOT_STICKY
  }

  @Suppress("DEPRECATION")
  private fun readData(intent: Intent?): Intent? =
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) intent?.getParcelableExtra(EXTRA_DATA, Intent::class.java)
    else intent?.getParcelableExtra(EXTRA_DATA)

  private fun openDisplay(p: MediaProjection) {
    val m = resources.displayMetrics
    val scale = minOf(1f, MAX_SIDE / max(m.widthPixels, m.heightPixels).toFloat())
    val w = (m.widthPixels * scale).toInt()
    val h = (m.heightPixels * scale).toInt()
    val r = ImageReader.newInstance(w, h, PixelFormat.RGBA_8888, 2)
    reader = r
    display = p.createVirtualDisplay("solver", w, h, m.densityDpi, DisplayManager.VIRTUAL_DISPLAY_FLAG_AUTO_MIRROR, r.surface, null, handler)
  }

  fun requestFrame() {
    force = true
    handler.post { grab() }
  }

  private fun grab() {
    // Система присылает кадр только при изменении экрана, поэтому последний держим в памяти
    val fresh = try {
      readBitmap()
    } catch (e: IllegalStateException) {
      null
    }
    if (fresh != null) {
      lastBitmap?.recycle()
      lastBitmap = fresh
    }
    val bitmap = lastBitmap ?: return
    val print = if (fresh == null && previousPrint != null) previousPrint!! else fingerprint(bitmap)
    val moving = fresh != null && previousPrint?.let { differs(it, print) } ?: false
    previousPrint = print
    if (!force) {
      if (lastPrint?.let { !differs(it, print) } == true) {
        unsettled = 0
        return
      }
      // во время прокрутки ждём остановки, но не дольше MAX_UNSETTLED проверок подряд
      if (moving && ++unsettled < MAX_UNSETTLED) return
    }
    force = false
    unsettled = 0
    lastPrint = print
    val file = File(cacheDir, "screen-${System.currentTimeMillis()}.jpg")
    try {
      FileOutputStream(file).use { bitmap.compress(Bitmap.CompressFormat.JPEG, 85, it) }
    } catch (e: IOException) { // например, на телефоне кончилось место
      file.delete()
      return
    }
    onFrame?.invoke(Uri.fromFile(file).toString()) ?: file.delete()
  }

  private fun readBitmap(): Bitmap? {
    val image = reader?.acquireLatestImage() ?: return null
    image.use {
      val plane = it.planes[0]
      val rowPixels = plane.rowStride / plane.pixelStride
      val padded = Bitmap.createBitmap(rowPixels, it.height, Bitmap.Config.ARGB_8888)
      padded.copyPixelsFromBuffer(plane.buffer)
      if (rowPixels == it.width) return padded
      val exact = Bitmap.createBitmap(padded, 0, 0, it.width, it.height)
      padded.recycle()
      return exact
    }
  }

  /** Средняя яркость клеток сетки PRINT×PRINT (каждый второй пиксель строки и столбца). */
  private fun fingerprint(b: Bitmap): IntArray {
    val sum = IntArray(PRINT * PRINT)
    val count = IntArray(PRINT * PRINT)
    val row = IntArray(b.width)
    for (y in 0 until b.height step 2) {
      b.getPixels(row, 0, b.width, 0, y, b.width, 1)
      val base = y * PRINT / b.height * PRINT
      for (x in 0 until b.width step 2) {
        val p = row[x]
        val cell = base + x * PRINT / b.width
        sum[cell] += ((p shr 16 and 255) * 3 + (p shr 8 and 255) * 6 + (p and 255)) / 10
        count[cell]++
      }
    }
    return IntArray(sum.size) { sum[it] / max(count[it], 1) }
  }

  /** Считаем изменившиеся клетки: смена текста на белом фоне почти не меняет среднюю яркость экрана. */
  private fun differs(before: IntArray, now: IntArray): Boolean {
    // верх экрана: часы в строке состояния, а сразу после ответа — ещё и собственное всплывшее уведомление
    val skipRows = if (SystemClock.elapsedRealtime() < quietUntil) POPUP_ROWS else STATUS_ROWS
    return (skipRows * PRINT until now.size).count { abs(now[it] - before[it]) > CELL_DIFF } >= MIN_CELLS
  }

  fun updateNotification(title: String, body: String) {
    val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    manager.notify(NOTIFICATION_ID, notification(title, body))
  }

  /** Отдельный канал с высокой важностью: ответ всплывает сверху экрана, но без звука и вибрации. */
  fun showAnswer(title: String, body: String) {
    val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (title.isEmpty()) {
      manager.cancel(ANSWER_ID)
      return
    }
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      manager.createNotificationChannel(NotificationChannel(ANSWER_CHANNEL, "Ответы на тренировочные задания", NotificationManager.IMPORTANCE_HIGH).apply {
        setSound(null, null)
        enableVibration(false)
      })
    }
    val open = packageManager.getLaunchIntentForPackage(packageName)?.let {
      PendingIntent.getActivity(this, 1, it, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT)
    }
    quietUntil = SystemClock.elapsedRealtime() + POPUP_MS
    manager.notify(ANSWER_ID, NotificationCompat.Builder(this, ANSWER_CHANNEL)
      .setSmallIcon(android.R.drawable.ic_menu_view)
      .setContentTitle(title)
      .setContentText(body.replace('\n', ' '))
      .setStyle(NotificationCompat.BigTextStyle().bigText(body))
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setContentIntent(open)
      .setAutoCancel(false)
      .build())
  }

  private fun notification(title: String, body: String): Notification {
    val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      manager.createNotificationChannel(NotificationChannel(CHANNEL, "Демонстрация экрана", NotificationManager.IMPORTANCE_LOW))
    }
    val immutable = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    val open = packageManager.getLaunchIntentForPackage(packageName)?.let { PendingIntent.getActivity(this, 1, it, immutable) }
    val stop = PendingIntent.getService(this, 2, Intent(this, ScreenCaptureService::class.java).setAction(ACTION_STOP), immutable)
    return NotificationCompat.Builder(this, CHANNEL)
      .setSmallIcon(android.R.drawable.ic_menu_view)
      .setContentTitle(title)
      .setContentText(body)
      .setContentIntent(open)
      .setOngoing(true)
      .setOnlyAlertOnce(true)
      .addAction(0, "Остановить", stop)
      .build()
  }

  override fun onDestroy() {
    instance = null
    (getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager).cancel(ANSWER_ID)
    handler.removeCallbacksAndMessages(null)
    display?.release()
    // в том же потоке, что и захват: кадр, который сейчас читается, успеет закончиться
    handler.post {
      reader?.close()
      reader = null
      lastBitmap?.recycle()
      lastBitmap = null
      cacheDir.listFiles { f -> f.name.startsWith("screen-") }?.forEach { it.delete() }
    }
    projection?.let {
      it.unregisterCallback(projectionCallback)
      it.stop()
    }
    projection = null
    thread.quitSafely()
    onStop?.invoke()
    super.onDestroy()
  }

  companion object {
    const val EXTRA_CODE = "code"
    const val EXTRA_DATA = "data"
    private const val ACTION_STOP = "com.aimathsolver.screencapture.STOP"
    private const val CHANNEL = "screen-capture"
    private const val NOTIFICATION_ID = 4821
    private const val ANSWER_CHANNEL = "screen-answers"
    private const val ANSWER_ID = 4822
    private const val INTERVAL_MS = 1000L
    private const val TICKS_PER_BEAT = 5
    private const val MAX_UNSETTLED = 4
    private const val STATUS_ROWS = 5
    private const val POPUP_ROWS = 24
    private const val POPUP_MS = 8000L
    private const val FIRST_DELAY_MS = 900L
    private const val MAX_SIDE = 2400f
    private const val PRINT = 96
    private const val CELL_DIFF = 4
    private const val MIN_CELLS = 5

    @Volatile var instance: ScreenCaptureService? = null
    @Volatile var onFrame: ((String) -> Unit)? = null
    @Volatile var onStop: (() -> Unit)? = null
    @Volatile var onBeat: (() -> Unit)? = null
  }
}
