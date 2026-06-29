package com.nipuna.teavision.network

import android.graphics.Bitmap
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.ByteArrayOutputStream
import java.util.concurrent.TimeUnit

object LogbookCloudUploader {

    /**
     * Uploads a scanned logbook image with metadata to the cloud server.
     * Endpoint: POST http://<serverIp>:5000/upload-logbook
     * Returns Pair(success, message).
     */
    fun upload(
        serverIp: String,
        bitmap: Bitmap,
        division: String,
        fieldId: String,
        startDate: String,
        endDate: String
    ): Pair<Boolean, String> {
        return try {
            val client = OkHttpClient.Builder()
                .connectTimeout(30, TimeUnit.SECONDS)
                .writeTimeout(60, TimeUnit.SECONDS)
                .readTimeout(30, TimeUnit.SECONDS)
                .build()

            val baos = ByteArrayOutputStream()
            bitmap.compress(Bitmap.CompressFormat.JPEG, 90, baos)
            val imageBytes = baos.toByteArray()

            val requestBody = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart(
                    "image", "logbook.jpg",
                    imageBytes.toRequestBody("image/jpeg".toMediaTypeOrNull())
                )
                .addFormDataPart("division", division)
                .addFormDataPart("field_id", fieldId)
                .addFormDataPart("start_date", startDate)
                .addFormDataPart("end_date", endDate)
                .build()

            val request = Request.Builder()
                .url("http://$serverIp:5000/upload-logbook")
                .post(requestBody)
                .build()

            client.newCall(request).execute().use { response ->
                if (response.isSuccessful) {
                    Pair(true, "Successfully synced to cloud!")
                } else {
                    Pair(false, "Upload failed: HTTP ${response.code}")
                }
            }
        } catch (e: Exception) {
            Pair(false, "Error: ${e.message}")
        }
    }
}
