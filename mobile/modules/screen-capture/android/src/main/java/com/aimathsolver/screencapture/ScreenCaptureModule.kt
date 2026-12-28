package com.aimathsolver.screencapture

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.media.projection.MediaProjectionManager
import androidx.core.content.ContextCompat
import expo.modules.kotlin.Promise
import expo.modules.kotlin.exception.Exceptions
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition

private const val REQUEST_CODE = 48213

/** Захват начинается только после системного диалога Android и всегда виден в уведомлении. */
class ScreenCaptureModule : Module() {
  private var pending: Promise? = null
  private val context: Context
    get() = appContext.reactContext ?: throw Exceptions.ReactContextLost()

  override fun definition() = ModuleDefinition {
    Name("ScreenCapture")
    Events("onFrame", "onStop", "onBeat")

    OnCreate {
      ScreenCaptureService.onFrame = { uri -> sendEvent("onFrame", mapOf("uri" to uri)) }
      ScreenCaptureService.onStop = { sendEvent("onStop", emptyMap<String, Any>()) }
      ScreenCaptureService.onBeat = { sendEvent("onBeat", emptyMap<String, Any>()) }
    }
    OnDestroy {
      ScreenCaptureService.onFrame = null
      ScreenCaptureService.onStop = null
      ScreenCaptureService.onBeat = null
      appContext.reactContext?.let { stop(it) }
    }

    AsyncFunction("startAsync") { promise: Promise ->
      if (pending != null) {
        promise.reject("ERR_BUSY", "Запрос на захват экрана уже открыт", null)
        return@AsyncFunction
      }
      val activity = appContext.currentActivity ?: throw Exceptions.MissingActivity()
      val manager = context.getSystemService(Context.MEDIA_PROJECTION_SERVICE) as MediaProjectionManager
      pending = promise
      activity.startActivityForResult(manager.createScreenCaptureIntent(), REQUEST_CODE)
    }

    OnActivityResult { _, payload ->
      if (payload.requestCode != REQUEST_CODE) return@OnActivityResult
      val promise = pending ?: return@OnActivityResult
      pending = null
      val data = payload.data
      if (payload.resultCode != Activity.RESULT_OK || data == null) {
        promise.resolve(false)
        return@OnActivityResult
      }
      try {
        val intent = Intent(context, ScreenCaptureService::class.java)
          .putExtra(ScreenCaptureService.EXTRA_CODE, payload.resultCode)
          .putExtra(ScreenCaptureService.EXTRA_DATA, data)
        ContextCompat.startForegroundService(context, intent)
        promise.resolve(true)
      } catch (e: Exception) {
        promise.reject("ERR_START", e.message ?: "Не удалось начать захват", e)
      }
    }

    AsyncFunction("stopAsync") { stop(context) }

    /** Просит отдать ближайший кадр, даже если экран не менялся. */
    Function("captureNow") { ScreenCaptureService.instance?.requestFrame() }

    /** Меняет текст уведомления: так пользователь видит результат поверх другого приложения. */
    Function("setNotification") { title: String, body: String ->
      ScreenCaptureService.instance?.updateNotification(title, body)
    }

    /** Всплывающее уведомление с короткими ответами. Пустой текст убирает его. */
    Function("setAnswer") { title: String, body: String ->
      ScreenCaptureService.instance?.showAnswer(title, body)
    }
  }

  private fun stop(context: Context) {
    context.stopService(Intent(context, ScreenCaptureService::class.java))
  }
}
