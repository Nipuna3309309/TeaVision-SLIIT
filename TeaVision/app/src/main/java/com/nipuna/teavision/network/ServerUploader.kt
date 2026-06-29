package com.nipuna.teavision.network

import android.graphics.Bitmap
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.ByteArrayOutputStream
import java.util.concurrent.TimeUnit

object ServerUploader {

    private val client = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .writeTimeout(30, TimeUnit.SECONDS)
        .readTimeout(15, TimeUnit.SECONDS)
        .build()

    data class UploadResult(
        val success: Boolean,
        val message: String,
        val responseBody: String? = null
    )

    /**
     * Upload image + metadata JSON to the presentation backend.
     * Endpoint: POST http://<serverIp>:8000/api/upload
     */
    suspend fun upload(
        serverIp: String,
        bitmap: Bitmap,
        metadataJson: String,
        filename: String = "teavision_capture.jpg"
    ): UploadResult = withContext(Dispatchers.IO) {
        try {
            val url = "http://${serverIp.trim()}:8000/api/upload"

            // Compress bitmap to JPEG bytes
            val imageBytes = ByteArrayOutputStream().use { baos ->
                bitmap.compress(Bitmap.CompressFormat.JPEG, 92, baos)
                baos.toByteArray()
            }

            val body = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart(
                    "image",
                    filename,
                    imageBytes.toRequestBody("image/jpeg".toMediaType())
                )
                .addFormDataPart("metadata", metadataJson)
                .build()

            val request = Request.Builder()
                .url(url)
                .post(body)
                .build()

            val response = client.newCall(request).execute()
            val responseStr = response.body?.string()

            if (response.isSuccessful) {
                UploadResult(true, "Sent to website!", responseStr)
            } else {
                UploadResult(false, "Server error: ${response.code}", responseStr)
            }
        } catch (e: java.net.ConnectException) {
            UploadResult(false, "Cannot reach server. Check IP and that backend is running.")
        } catch (e: java.net.SocketTimeoutException) {
            UploadResult(false, "Connection timed out. Check WiFi and server IP.")
        } catch (e: Exception) {
            UploadResult(false, "Upload failed: ${e.message}")
        }
    }
}
