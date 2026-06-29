package com.nipuna.teavision.screens

import android.app.Activity
import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.os.Build
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.CloudDone
import androidx.compose.material.icons.filled.DocumentScanner
import androidx.compose.material.icons.filled.ErrorOutline
import androidx.compose.material.icons.filled.PhotoCamera
import androidx.compose.material.icons.filled.Warning
import androidx.compose.material.icons.filled.Wifi
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.material3.TopAppBarDefaults
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import com.google.mlkit.vision.documentscanner.GmsDocumentScannerOptions
import com.google.mlkit.vision.documentscanner.GmsDocumentScanning
import com.google.mlkit.vision.documentscanner.GmsDocumentScanningResult
import com.nipuna.teavision.network.ServerUploader
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import org.json.JSONObject

private enum class QaStatus { IDLE, CHECKING, PASS, FAIL }
private enum class UploadStatus { IDLE, UPLOADING, SUCCESS, FAIL }

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LogbookScanScreen(
    onBack: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val prefs = context.getSharedPreferences("teavision_prefs", Context.MODE_PRIVATE)

    var scannedUri by remember { mutableStateOf<Uri?>(null) }
    var scannedBitmap by remember { mutableStateOf<Bitmap?>(null) }

    var qaStatus by remember { mutableStateOf(QaStatus.IDLE) }
    var qaMessage by remember { mutableStateOf("") }

    var division by remember { mutableStateOf("") }
    var fieldId by remember { mutableStateOf("") }
    var startDate by remember { mutableStateOf("") }
    var endDate by remember { mutableStateOf("") }
    var serverIp by remember { mutableStateOf(prefs.getString("server_ip", "") ?: "") }

    var uploadStatus by remember { mutableStateOf(UploadStatus.IDLE) }
    var uploadMessage by remember { mutableStateOf("") }

    val scannerLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartIntentSenderForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val scanResult = GmsDocumentScanningResult.fromActivityResultIntent(result.data)
            val uri = scanResult?.pages?.firstOrNull()?.imageUri
            if (uri != null) {
                scannedUri = uri
                qaStatus = QaStatus.CHECKING
                qaMessage = ""
                uploadStatus = UploadStatus.IDLE
                uploadMessage = ""

                scope.launch(Dispatchers.IO) {
                    val bitmap = loadScaledBitmap(context, uri, sampleSize = 2)
                    val qaResult = if (bitmap != null) runQaChecks(bitmap) else "Failed to load image"

                    withContext(Dispatchers.Main) {
                        scannedBitmap = bitmap
                        if (qaResult == "PASS") {
                            qaStatus = QaStatus.PASS
                            qaMessage = ""
                        } else {
                            qaStatus = QaStatus.FAIL
                            qaMessage = qaResult
                        }
                    }
                }
            }
        }
    }

    fun launchScanner() {
        val options = GmsDocumentScannerOptions.Builder()
            .setGalleryImportAllowed(true)
            .setPageLimit(1)
            .setResultFormats(GmsDocumentScannerOptions.RESULT_FORMAT_JPEG)
            .setScannerMode(GmsDocumentScannerOptions.SCANNER_MODE_FULL)
            .build()

        GmsDocumentScanning.getClient(options)
            .getStartScanIntent(context as ComponentActivity)
            .addOnSuccessListener { intentSender ->
                scannerLauncher.launch(IntentSenderRequest.Builder(intentSender).build())
            }
    }

    Column(
        modifier = Modifier
            .fillMaxSize()
            .background(MaterialTheme.colorScheme.background)
    ) {
        TopAppBar(
            title = { Text("Logbook Scanner") },
            navigationIcon = {
                IconButton(onClick = onBack) {
                    Icon(Icons.Default.ArrowBack, contentDescription = "Back")
                }
            },
            colors = TopAppBarDefaults.topAppBarColors(
                containerColor = MaterialTheme.colorScheme.primary,
                titleContentColor = Color.White,
                navigationIconContentColor = Color.White
            )
        )

        Column(
            modifier = Modifier
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Button(
                onClick = { launchScanner() },
                modifier = Modifier
                    .fillMaxWidth()
                    .height(60.dp),
                shape = RoundedCornerShape(12.dp),
                enabled = qaStatus != QaStatus.CHECKING && uploadStatus != UploadStatus.UPLOADING
            ) {
                Icon(Icons.Default.PhotoCamera, contentDescription = null)
                Spacer(Modifier.width(8.dp))
                Text(
                    if (scannedBitmap == null) "Scan Logbook Page" else "Re-scan Page",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )
            }

            scannedBitmap?.let { bmp ->
                Card(
                    modifier = Modifier.fillMaxWidth(),
                    shape = RoundedCornerShape(12.dp),
                    elevation = CardDefaults.cardElevation(4.dp)
                ) {
                    Image(
                        bitmap = bmp.asImageBitmap(),
                        contentDescription = "Scanned logbook page",
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(260.dp),
                        contentScale = ContentScale.Fit
                    )
                }
            }

            when (qaStatus) {
                QaStatus.CHECKING -> {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.surfaceVariant
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            CircularProgressIndicator(
                                modifier = Modifier.size(20.dp),
                                strokeWidth = 2.dp
                            )
                            Spacer(Modifier.width(12.dp))
                            Text("Checking image quality...")
                        }
                    }
                }

                QaStatus.PASS -> {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = Color(0xFF388E3C))
                    ) {
                        Row(
                            modifier = Modifier.padding(16.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                Icons.Default.CheckCircle,
                                contentDescription = null,
                                tint = Color.White
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                "Quality Check Passed",
                                color = Color.White,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                }

                QaStatus.FAIL -> {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = Color(0xFFD32F2F))
                    ) {
                        Column(modifier = Modifier.padding(16.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically) {
                                Icon(
                                    Icons.Default.Warning,
                                    contentDescription = null,
                                    tint = Color.White
                                )
                                Spacer(Modifier.width(8.dp))
                                Text(
                                    "Quality Check Failed",
                                    color = Color.White,
                                    fontWeight = FontWeight.Bold
                                )
                            }
                            Spacer(Modifier.height(4.dp))
                            Text(qaMessage, color = Color.White.copy(alpha = 0.9f))
                            Spacer(Modifier.height(8.dp))
                            OutlinedButton(
                                onClick = { launchScanner() },
                                colors = ButtonDefaults.outlinedButtonColors(
                                    contentColor = Color.White
                                ),
                                border = BorderStroke(1.dp, Color.White)
                            ) {
                                Text("Retry Scan")
                            }
                        }
                    }
                }

                QaStatus.IDLE -> Unit
            }

            if (qaStatus == QaStatus.PASS && scannedBitmap != null) {
                HorizontalDivider()

                Text(
                    "Upload Details",
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold
                )

                Text(
                    "The scanned page will be sent to the webapp over Wi-Fi for OCR processing.",
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )

                OutlinedTextField(
                    value = division,
                    onValueChange = { division = it },
                    label = { Text("Division") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )

                OutlinedTextField(
                    value = fieldId,
                    onValueChange = { fieldId = it },
                    label = { Text("Field ID (e.g. F-102)") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true
                )

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    OutlinedTextField(
                        value = startDate,
                        onValueChange = { startDate = it },
                        label = { Text("Start (MM/YYYY)") },
                        modifier = Modifier.weight(1f),
                        singleLine = true
                    )
                    OutlinedTextField(
                        value = endDate,
                        onValueChange = { endDate = it },
                        label = { Text("End (MM/YYYY)") },
                        modifier = Modifier.weight(1f),
                        singleLine = true
                    )
                }

                OutlinedTextField(
                    value = serverIp,
                    onValueChange = {
                        serverIp = it
                        prefs.edit().putString("server_ip", it).apply()
                    },
                    label = { Text("Website IP") },
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    leadingIcon = {
                        Icon(
                            Icons.Default.Wifi,
                            contentDescription = null,
                            modifier = Modifier.size(18.dp)
                        )
                    }
                )

                if (uploadStatus == UploadStatus.SUCCESS) {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(containerColor = Color(0xFF388E3C))
                    ) {
                        Row(
                            modifier = Modifier.padding(12.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                Icons.Default.CloudDone,
                                contentDescription = null,
                                tint = Color.White
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                uploadMessage,
                                color = Color.White,
                                fontWeight = FontWeight.Bold
                            )
                        }
                    }
                } else if (uploadStatus == UploadStatus.FAIL) {
                    Card(
                        modifier = Modifier.fillMaxWidth(),
                        colors = CardDefaults.cardColors(
                            containerColor = MaterialTheme.colorScheme.errorContainer
                        )
                    ) {
                        Row(
                            modifier = Modifier.padding(12.dp),
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            Icon(
                                Icons.Default.ErrorOutline,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.onErrorContainer
                            )
                            Spacer(Modifier.width(8.dp))
                            Text(
                                uploadMessage,
                                color = MaterialTheme.colorScheme.onErrorContainer
                            )
                        }
                    }
                }

                Button(
                    onClick = {
                        if (division.isBlank() || fieldId.isBlank() || startDate.isBlank() || endDate.isBlank()) {
                            uploadStatus = UploadStatus.FAIL
                            uploadMessage = "Please fill in all fields before uploading."
                            return@Button
                        }

                        uploadStatus = UploadStatus.UPLOADING
                        uploadMessage = ""

                        scope.launch(Dispatchers.IO) {
                            val uploadBitmap = scannedUri?.let { loadScaledBitmap(context, it, sampleSize = 1) }
                                ?: scannedBitmap

                            if (uploadBitmap == null) {
                                withContext(Dispatchers.Main) {
                                    uploadStatus = UploadStatus.FAIL
                                    uploadMessage = "Failed to load the scanned page for upload."
                                }
                                return@launch
                            }

                            val result = ServerUploader.upload(
                                serverIp = serverIp,
                                bitmap = uploadBitmap,
                                metadataJson = buildLogbookUploadMetadata(
                                    bitmap = uploadBitmap,
                                    division = division,
                                    fieldId = fieldId,
                                    startDate = startDate,
                                    endDate = endDate
                                ),
                                filename = "logbook_${System.currentTimeMillis()}.jpg"
                            )

                            withContext(Dispatchers.Main) {
                                uploadStatus = if (result.success) {
                                    UploadStatus.SUCCESS
                                } else {
                                    UploadStatus.FAIL
                                }
                                uploadMessage = if (result.success) {
                                    "Uploaded to website. Continue OCR in the webapp."
                                } else {
                                    result.message
                                }
                            }
                        }
                    },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(56.dp),
                    shape = RoundedCornerShape(12.dp),
                    enabled = serverIp.isNotBlank() && uploadStatus != UploadStatus.UPLOADING
                ) {
                    if (uploadStatus == UploadStatus.UPLOADING) {
                        CircularProgressIndicator(
                            modifier = Modifier.size(20.dp),
                            color = Color.White,
                            strokeWidth = 2.dp
                        )
                        Spacer(Modifier.width(8.dp))
                        Text("Uploading...")
                    } else {
                        Icon(Icons.Default.DocumentScanner, contentDescription = null)
                        Spacer(Modifier.width(8.dp))
                        Text("Upload to Website", fontWeight = FontWeight.Bold)
                    }
                }
            }

            Spacer(Modifier.height(16.dp))
        }
    }
}

private fun buildLogbookUploadMetadata(
    bitmap: Bitmap,
    division: String,
    fieldId: String,
    startDate: String,
    endDate: String
): String {
    val root = JSONObject()
    root.put("capture_type", "logbook")
    root.put("processing_hint", "ocr_webapp")
    root.put("timestamp", System.currentTimeMillis())
    root.put(
        "document",
        JSONObject()
            .put("division", division)
            .put("field_id", fieldId)
            .put("start_date", startDate)
            .put("end_date", endDate)
    )
    root.put(
        "device",
        JSONObject()
            .put("model", Build.MODEL)
            .put("manufacturer", Build.MANUFACTURER)
            .put("android_version", Build.VERSION.RELEASE)
            .put("sdk_level", Build.VERSION.SDK_INT)
    )
    root.put(
        "image",
        JSONObject()
            .put("width", bitmap.width)
            .put("height", bitmap.height)
            .put("resolution_mp", bitmap.width * bitmap.height / 1_000_000.0)
    )
    return root.toString()
}

private fun loadScaledBitmap(context: Context, uri: Uri, sampleSize: Int): Bitmap? {
    return try {
        val options = BitmapFactory.Options().apply { inSampleSize = sampleSize }
        context.contentResolver.openInputStream(uri)?.use { stream ->
            BitmapFactory.decodeStream(stream, null, options)
        }
    } catch (e: Exception) {
        null
    }
}

private fun runQaChecks(bitmap: Bitmap): String {
    if (detectFolds(bitmap)) {
        return "Fold detected! Please flatten the paper and align edges carefully."
    }

    var sum = 0L
    var sqSum = 0L
    var totalPixels = 0
    val step = 2

    for (y in 0 until bitmap.height step step) {
        for (x in 0 until bitmap.width step step) {
            val pixel = bitmap.getPixel(x, y)
            val gray = ((pixel shr 16 and 0xff) + (pixel shr 8 and 0xff) + (pixel and 0xff)) / 3
            sum += gray
            sqSum += gray.toLong() * gray
            totalPixels++
        }
    }

    val mean = sum.toDouble() / totalPixels
    val variance = (sqSum.toDouble() / totalPixels) - (mean * mean)
    if (variance < 250.0) {
        return "Image is blurry. Please hold the phone steady and retake."
    }

    return "PASS"
}

private fun detectFolds(bitmap: Bitmap): Boolean {
    val width = bitmap.width
    val height = bitmap.height
    val step = 4
    val cornerSize = width / 10

    val corners = listOf(
        0 to 0,
        width - cornerSize to 0,
        0 to height - cornerSize,
        width - cornerSize to height - cornerSize
    )

    for ((startX, startY) in corners) {
        var darkPixels = 0
        for (x in startX until startX + cornerSize step step) {
            for (y in startY until startY + cornerSize step step) {
                if ((bitmap.getPixel(x, y) shr 16 and 0xff) < 30) {
                    darkPixels++
                }
            }
        }

        val total = (cornerSize / step) * (cornerSize / step)
        if (total > 0 && darkPixels.toFloat() / total > 0.4f) {
            return true
        }
    }

    var creaseCount = 0
    for (y in height / 5 until height - height / 5 step 10) {
        var rowSum = 0
        for (x in 0 until width step step) {
            rowSum += (bitmap.getPixel(x, y) shr 16 and 0xff)
        }
        if (rowSum / (width / step) < 90) {
            creaseCount++
        }
    }

    return creaseCount > 5
}
