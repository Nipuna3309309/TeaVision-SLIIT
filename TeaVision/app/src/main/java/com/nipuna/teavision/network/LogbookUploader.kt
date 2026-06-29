package com.nipuna.teavision.network

import android.graphics.Bitmap
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.ByteArrayOutputStream
import java.util.concurrent.TimeUnit

object LogbookUploader {

    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .writeTimeout(60, TimeUnit.SECONDS)
        .readTimeout(120, TimeUnit.SECONDS)  // OCR can take time
        .build()

    data class OcrTableRow(
        val cells: Map<String, String>,
        val confidences: Map<String, Float> = emptyMap()
    )

    data class OcrTableData(
        val name: String,
        val rows: List<OcrTableRow>,
        val gridSize: String,
        val dataRows: Int,
        val headerSkip: Int
    )

    data class OcrResult(
        val success: Boolean,
        val tables: List<OcrTableData> = emptyList(),
        val layout: String = "",
        val imageSize: String = "",
        val totalTables: Int = 0,
        val errorMessage: String? = null
    )

    /**
     * Upload logbook image to /ocr/extract endpoint and parse the structured response.
     */
    suspend fun extractLogbook(
        serverIp: String,
        bitmap: Bitmap,
        filename: String = "logbook_scan.jpg"
    ): OcrResult = withContext(Dispatchers.IO) {
        try {
            val url = "http://${serverIp.trim()}:8000/ocr/extract"

            val imageBytes = ByteArrayOutputStream().use { baos ->
                bitmap.compress(Bitmap.CompressFormat.JPEG, 95, baos)
                baos.toByteArray()
            }

            val body = MultipartBody.Builder()
                .setType(MultipartBody.FORM)
                .addFormDataPart(
                    "file",
                    filename,
                    imageBytes.toRequestBody("image/jpeg".toMediaType())
                )
                .build()

            val request = Request.Builder()
                .url(url)
                .post(body)
                .build()

            val response = client.newCall(request).execute()
            val responseStr = response.body?.string() ?: ""

            if (!response.isSuccessful) {
                return@withContext OcrResult(
                    success = false,
                    errorMessage = "Server error: ${response.code}"
                )
            }

            // Parse the JSON response
            val json = JSONObject(responseStr)

            if (json.has("error")) {
                return@withContext OcrResult(
                    success = false,
                    errorMessage = json.getString("error")
                )
            }

            val layout = json.optString("layout", "unknown")
            val imageSize = json.optString("image_size", "")
            val totalTables = json.optInt("total_tables", 0)

            val tablesJson = json.optJSONObject("tables")
            val tables = mutableListOf<OcrTableData>()

            if (tablesJson != null) {
                val keys = tablesJson.keys()
                while (keys.hasNext()) {
                    val tableName = keys.next()
                    val tableObj = tablesJson.getJSONObject(tableName)

                    val rowsArray = tableObj.optJSONArray("rows")
                    val rows = mutableListOf<OcrTableRow>()

                    if (rowsArray != null) {
                        for (i in 0 until rowsArray.length()) {
                            val rowObj = rowsArray.getJSONObject(i)
                            val cells = mutableMapOf<String, String>()
                            val confidences = mutableMapOf<String, Float>()

                            val rowKeys = rowObj.keys()
                            while (rowKeys.hasNext()) {
                                val key = rowKeys.next()
                                if (key.endsWith("_conf")) {
                                    val colName = key.removeSuffix("_conf")
                                    confidences[colName] = rowObj.getDouble(key).toFloat()
                                } else {
                                    cells[key] = rowObj.getString(key)
                                }
                            }

                            rows.add(OcrTableRow(cells = cells, confidences = confidences))
                        }
                    }

                    tables.add(
                        OcrTableData(
                            name = tableName,
                            rows = rows,
                            gridSize = tableObj.optString("grid_size", ""),
                            dataRows = tableObj.optInt("data_rows", 0),
                            headerSkip = tableObj.optInt("header_skip", 0)
                        )
                    )
                }
            }

            OcrResult(
                success = true,
                tables = tables,
                layout = layout,
                imageSize = imageSize,
                totalTables = totalTables
            )

        } catch (e: java.net.ConnectException) {
            OcrResult(false, errorMessage = "Cannot reach server. Check IP and that backend is running.")
        } catch (e: java.net.SocketTimeoutException) {
            OcrResult(false, errorMessage = "OCR timed out. The image may be too large or server is busy.")
        } catch (e: Exception) {
            OcrResult(false, errorMessage = "Upload failed: ${e.message}")
        }
    }
}
