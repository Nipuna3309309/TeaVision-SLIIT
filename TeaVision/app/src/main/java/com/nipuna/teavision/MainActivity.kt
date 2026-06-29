package com.nipuna.teavision

import android.Manifest
import android.content.ContentValues
import android.content.Context
import android.graphics.Bitmap
import android.os.Build
import android.os.Bundle
import android.os.Environment
import android.provider.MediaStore
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Home
import com.google.accompanist.permissions.*
import com.nipuna.teavision.composables.*
import com.nipuna.teavision.ml.LeafSegmentation
import com.nipuna.teavision.screens.HomeScreen
import com.nipuna.teavision.screens.LogbookScanScreen
import com.nipuna.teavision.screens.TeaAnalysisScreen
import com.nipuna.teavision.ui.theme.TeaVisionTheme
import com.nipuna.teavision.network.ServerUploader
import com.nipuna.teavision.utils.FixedDistanceMeasurement
import com.nipuna.teavision.utils.ImageUtils
import com.nipuna.teavision.utils.MeasurementUtils
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.io.FileOutputStream
import java.text.SimpleDateFormat
import java.util.*

/** Navigation screens */
private enum class AppScreen {
    HOME,
    LEAF_CAMERA,
    LEAF_RESULTS,
    LOGBOOK_SCAN
}

@OptIn(ExperimentalPermissionsApi::class)
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        // Initialize ML segmentation (loads model if available)
        LeafSegmentation.initialize(this)
        setContent { TeaVisionTheme { MainScreen() } }
    }

    override fun onDestroy() {
        super.onDestroy()
        LeafSegmentation.close()
    }
}

@OptIn(ExperimentalPermissionsApi::class)
@Composable
fun MainScreen() {
    val context = LocalContext.current
    val permission = rememberPermissionState(Manifest.permission.CAMERA)
    val scope = rememberCoroutineScope()

    // Navigation
    var currentScreen by remember { mutableStateOf(AppScreen.HOME) }

    // === Leaf Analysis state ===
    var activeBitmap by remember { mutableStateOf<Bitmap?>(null) }
    var activeMeta by remember { mutableStateOf<CaptureMetadata?>(null) }
    var activeQuality by remember { mutableStateOf<ImageUtils.QualityReport?>(null) }
    var activeMeasurement by remember { mutableStateOf<LeafMeasurementData?>(null) }
    var activeSegmentationMask by remember { mutableStateOf<Bitmap?>(null) }
    var captureAutoEnhanced by remember { mutableStateOf(false) }
    var isProcessing by remember { mutableStateOf(false) }

    // Batch/Session management
    var currentBatchId by remember { mutableStateOf(generateBatchId()) }
    var batchImageCount by remember { mutableIntStateOf(0) }

    if (permission.status.isGranted) {
        when (currentScreen) {
            // ─── HOME SCREEN ───
            AppScreen.HOME -> {
                HomeScreen(
                    onLeafAnalysis = { currentScreen = AppScreen.LEAF_CAMERA },
                    onLogbookScanner = { currentScreen = AppScreen.LOGBOOK_SCAN }
                )
            }

            // ─── LEAF ANALYSIS FLOW ───
            AppScreen.LEAF_CAMERA -> {
                Box(modifier = Modifier.fillMaxSize()) {
                    CameraView(
                        onImageCaptured = { rawBmp, _, meta ->
                            isProcessing = true
                            scope.launch(Dispatchers.Default) {
                                val (originalBmp, originalQuality) = ImageUtils.checkQuality(rawBmp)
                                var acceptedBitmap = originalBmp
                                var acceptedQuality = originalQuality
                                var usedAutoEnhancement = false

                                if (!originalQuality.isPassed) {
                                    val enhancedAttempt = ImageUtils.enhanceAndUpscaleForQuality(originalBmp)
                                    if (enhancedAttempt.quality.isPassed) {
                                        acceptedBitmap = enhancedAttempt.bitmap
                                        acceptedQuality = enhancedAttempt.quality
                                        usedAutoEnhancement = true
                                    } else {
                                        withContext(Dispatchers.Main) {
                                            isProcessing = false
                                            val reasons = enhancedAttempt.quality.failureReasons.joinToString("\n")
                                            Toast.makeText(
                                                context,
                                                "REJECTED (after enhancement):\n$reasons",
                                                Toast.LENGTH_LONG
                                            ).show()
                                        }
                                        return@launch
                                    }
                                }

                                var measurement: LeafMeasurementData? = null
                                var segMask: Bitmap? = null

                                try {
                                    val calibration = MeasurementUtils.calibrateFromQRCode(acceptedBitmap)
                                    val segResult = LeafSegmentation.segmentLeaf(
                                        acceptedBitmap,
                                        calibration.qrBoundingBox
                                    )
                                    segMask = segResult.mask

                                    if (calibration.success && segResult.leafBounds != null) {
                                        val measResult = MeasurementUtils.measureRegion(
                                            segResult.leafBounds,
                                            calibration.pixelsPerCm
                                        )
                                        val colorStats = LeafSegmentation.analyzeLeafColor(acceptedBitmap, segResult.mask)

                                        measurement = LeafMeasurementData(
                                            calibrated = true,
                                            pixelsPerCm = calibration.pixelsPerCm,
                                            qrSizeCm = calibration.qrSizeCm,
                                            leafWidthCm = measResult.widthCm,
                                            leafHeightCm = measResult.heightCm,
                                            leafAreaCm2 = measResult.areaCm2,
                                            leafAreaPixels = segResult.leafAreaPixels,
                                            leafPercentage = segResult.leafPercentage,
                                            colorGreenness = colorStats?.greenness,
                                            colorUniformity = colorStats?.uniformity,
                                            segmentationConfidence = segResult.confidence,
                                            usedMLSegmentation = segResult.usedML,
                                            measurementMessage = calibration.message
                                        )
                                    } else {
                                        measurement = LeafMeasurementData(
                                            calibrated = false,
                                            leafAreaPixels = segResult.leafAreaPixels,
                                            leafPercentage = segResult.leafPercentage,
                                            segmentationConfidence = segResult.confidence,
                                            usedMLSegmentation = segResult.usedML,
                                            measurementMessage = calibration.message
                                        )
                                    }
                                } catch (e: Exception) {
                                    measurement = LeafMeasurementData(
                                        calibrated = false,
                                        measurementMessage = "Measurement error: ${e.message}"
                                    )
                                }

                                withContext(Dispatchers.Main) {
                                    isProcessing = false
                                    activeBitmap = acceptedBitmap
                                    activeMeta = meta
                                    activeQuality = acceptedQuality
                                    activeMeasurement = measurement
                                    activeSegmentationMask = segMask
                                    captureAutoEnhanced = usedAutoEnhancement
                                    currentScreen = AppScreen.LEAF_RESULTS

                                    if (usedAutoEnhancement) {
                                        Toast.makeText(
                                            context,
                                            "Auto-enhanced and upscaled for better quality",
                                            Toast.LENGTH_SHORT
                                        ).show()
                                    }
                                }
                            }
                        },
                        onError = {
                            isProcessing = false
                            Toast.makeText(context, "Error: ${it.message}", Toast.LENGTH_SHORT).show()
                        }
                    )

                    // Home button overlay (top-left)
                    Surface(
                        shape = CircleShape,
                        color = Color.White.copy(alpha = 0.15f),
                        onClick = { currentScreen = AppScreen.HOME },
                        modifier = Modifier
                            .align(Alignment.TopEnd)
                            .statusBarsPadding()
                            .padding(top = 12.dp, end = 70.dp)
                    ) {
                        Icon(
                            Icons.Default.Home,
                            contentDescription = "Home",
                            tint = Color.White,
                            modifier = Modifier.padding(10.dp).size(22.dp)
                        )
                    }

                    // Processing overlay
                    if (isProcessing) {
                        Box(
                            modifier = Modifier
                                .fillMaxSize()
                                .background(Color.Black.copy(alpha = 0.6f)),
                            contentAlignment = Alignment.Center
                        ) {
                            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                                CircularProgressIndicator(
                                    color = Color.White,
                                    strokeWidth = 3.dp
                                )
                                Spacer(Modifier.height(12.dp))
                                Text(
                                    "Analyzing...",
                                    color = Color.White.copy(alpha = 0.8f),
                                    style = MaterialTheme.typography.bodyMedium
                                )
                            }
                        }
                    }
                }
            }

            AppScreen.LEAF_RESULTS -> {
                if (activeBitmap != null && activeQuality != null) {
                    TeaAnalysisScreen(
                        bitmap = activeBitmap!!,
                        quality = activeQuality!!,
                        meta = activeMeta,
                        measurement = activeMeasurement,
                        segmentationMask = activeSegmentationMask,
                        batchId = currentBatchId,
                        batchImageIndex = batchImageCount,
                        onBack = {
                            activeBitmap = null
                            activeMeasurement = null
                            activeSegmentationMask = null
                            captureAutoEnhanced = false
                            currentScreen = AppScreen.LEAF_CAMERA
                        },
                        onSave = { bmp, enhancementApplied, enhancementStrength ->
                            val effectiveEnhancementApplied = enhancementApplied || captureAutoEnhanced
                            val effectiveEnhancementStrength = when {
                                enhancementApplied -> enhancementStrength
                                captureAutoEnhanced -> 0.55f
                                else -> 0f
                            }
                            saveData(
                                context,
                                bmp,
                                activeMeta,
                                activeQuality!!,
                                activeMeasurement,
                                currentBatchId,
                                batchImageCount,
                                scope,
                                effectiveEnhancementApplied,
                                effectiveEnhancementStrength
                            )
                            batchImageCount++
                        },
                        onUpload = { bmp, serverIp, onResult ->
                            scope.launch {
                                val metadataJson = buildUploadMetadata(
                                    activeMeta, activeQuality!!, activeMeasurement,
                                    currentBatchId, batchImageCount, bmp,
                                    captureAutoEnhanced
                                )
                                val result = ServerUploader.upload(
                                    serverIp = serverIp,
                                    bitmap = bmp,
                                    metadataJson = metadataJson
                                )
                                withContext(Dispatchers.Main) {
                                    onResult(result.success, result.message)
                                }
                            }
                        },
                        onNewBatch = {
                            currentBatchId = generateBatchId()
                            batchImageCount = 0
                        }
                    )
                }
            }

            // ─── LOGBOOK SCANNER FLOW ───
            AppScreen.LOGBOOK_SCAN -> {
                LogbookScanScreen(
                    onBack = {
                        currentScreen = AppScreen.HOME
                    }
                )
            }
        }
    } else {
        Box(
            Modifier
                .fillMaxSize()
                .background(MaterialTheme.colorScheme.background),
            Alignment.Center
        ) {
            Column(
                horizontalAlignment = Alignment.CenterHorizontally,
                verticalArrangement = Arrangement.spacedBy(16.dp)
            ) {
                Text(
                    "TeaVision",
                    style = MaterialTheme.typography.headlineMedium,
                    fontWeight = androidx.compose.ui.text.font.FontWeight.Bold,
                    color = MaterialTheme.colorScheme.primary
                )
                Text(
                    "Camera access is needed for leaf analysis and logbook scanning",
                    style = MaterialTheme.typography.bodyMedium,
                    color = MaterialTheme.colorScheme.onSurfaceVariant
                )
                Spacer(Modifier.height(8.dp))
                Button(
                    onClick = { permission.launchPermissionRequest() },
                    shape = androidx.compose.foundation.shape.RoundedCornerShape(14.dp)
                ) {
                    Text("Allow Camera Access")
                }
            }
        }
    }
}

private fun generateBatchId(): String {
    return "BATCH_${SimpleDateFormat("yyyyMMdd_HHmmss", Locale.US).format(Date())}"
}

fun saveData(
    ctx: Context,
    bitmap: Bitmap,
    meta: CaptureMetadata?,
    quality: ImageUtils.QualityReport,
    measurement: LeafMeasurementData?,
    batchId: String,
    imageIndex: Int,
    scope: kotlinx.coroutines.CoroutineScope,
    enhancementApplied: Boolean = false,
    enhancementStrength: Float = 0f
) {
    scope.launch(Dispatchers.IO) {
        val timestamp = SimpleDateFormat("yyyyMMdd_HHmmss_SSS", Locale.US).format(Date())
        val folder = "TeaVision_DataSet"
        val imageName = "TV_${batchId}_${String.format("%03d", imageIndex)}"

        // Enhanced metadata JSON with measurements
        val json = buildString {
            appendLine("{")
            appendLine("  \"filename\": \"$imageName.jpg\",")
            appendLine("  \"batch_id\": \"$batchId\",")
            appendLine("  \"image_index\": $imageIndex,")
            appendLine("  \"timestamp\": ${meta?.timestamp ?: System.currentTimeMillis()},")
            appendLine("  \"timestamp_iso\": \"${SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSSZ", Locale.US).format(Date(meta?.timestamp ?: System.currentTimeMillis()))}\",")
            appendLine("  \"device\": {")
            appendLine("    \"model\": \"${Build.MODEL}\",")
            appendLine("    \"manufacturer\": \"${Build.MANUFACTURER}\",")
            appendLine("    \"android_version\": \"${Build.VERSION.RELEASE}\",")
            appendLine("    \"sdk_level\": ${Build.VERSION.SDK_INT}")
            appendLine("  },")
            appendLine("  \"image\": {")
            appendLine("    \"width\": ${bitmap.width},")
            appendLine("    \"height\": ${bitmap.height},")
            appendLine("    \"resolution_mp\": ${String.format("%.2f", quality.resolutionMP)}")
            appendLine("  },")
            appendLine("  \"quality\": {")
            appendLine("    \"blur_score\": ${String.format("%.1f", quality.blurScore)},")
            appendLine("    \"brightness\": ${String.format("%.1f", quality.brightness)},")
            appendLine("    \"has_glare\": ${quality.hasGlare},")
            appendLine("    \"glare_percentage\": ${String.format("%.2f", quality.glarePercentage * 100)},")
            appendLine("    \"has_cluttered_background\": ${quality.hasClutteredBackground}")
            appendLine("  },")
            appendLine("  \"capture\": {")
            appendLine("    \"tilt_angle\": ${meta?.tiltAngle ?: 0f},")
            appendLine("    \"is_stable\": ${meta?.isStable ?: false},")
            appendLine("    \"white_background_pct\": ${String.format("%.2f", (meta?.whiteBackgroundPercent ?: 0f) * 100)}")
            appendLine("  },")
            appendLine("  \"post_processing\": {")
            appendLine("    \"enhancement_applied\": $enhancementApplied,")
            appendLine("    \"enhancement_strength\": ${String.format("%.2f", if (enhancementApplied) enhancementStrength else 0f)}")
            appendLine("  },")
            // Add measurement data
            appendLine("  \"measurement\": {")
            appendLine("    \"calibrated\": ${measurement?.calibrated ?: false},")
            if (measurement?.calibrated == true) {
                appendLine("    \"pixels_per_cm\": ${String.format("%.2f", measurement.pixelsPerCm ?: 0f)},")
                appendLine("    \"qr_size_cm\": ${String.format("%.1f", measurement.qrSizeCm ?: 0f)},")
                appendLine("    \"leaf_width_cm\": ${String.format("%.2f", measurement.leafWidthCm ?: 0f)},")
                appendLine("    \"leaf_height_cm\": ${String.format("%.2f", measurement.leafHeightCm ?: 0f)},")
                appendLine("    \"leaf_area_cm2\": ${String.format("%.2f", measurement.leafAreaCm2 ?: 0f)},")
            }
            appendLine("    \"leaf_area_pixels\": ${measurement?.leafAreaPixels ?: 0},")
            appendLine("    \"leaf_percentage\": ${String.format("%.2f", measurement?.leafPercentage ?: 0f)},")
            appendLine("    \"segmentation_confidence\": ${String.format("%.2f", measurement?.segmentationConfidence ?: 0f)},")
            appendLine("    \"used_ml_segmentation\": ${measurement?.usedMLSegmentation ?: false}")
            appendLine("  },")
            // Add color analysis if available
            appendLine("  \"color_analysis\": {")
            appendLine("    \"greenness\": ${String.format("%.2f", measurement?.colorGreenness ?: 0f)},")
            appendLine("    \"uniformity\": ${String.format("%.2f", measurement?.colorUniformity ?: 0f)}")
            appendLine("  }")
            appendLine("}")
        }

        var success = false

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            // Android 10+: Save image to Pictures and JSON to Documents
            val resolver = ctx.contentResolver

            // Save image to Pictures/TeaVision_DataSet/
            val imageValues = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, "$imageName.jpg")
                put(MediaStore.MediaColumns.MIME_TYPE, "image/jpeg")
                put(MediaStore.MediaColumns.RELATIVE_PATH, "Pictures/$folder")
            }
            resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, imageValues)?.let { uri ->
                resolver.openOutputStream(uri)?.use {
                    bitmap.compress(Bitmap.CompressFormat.JPEG, 95, it)
                }
            }

            // Save JSON to Documents/TeaVision_DataSet/
            val jsonValues = ContentValues().apply {
                put(MediaStore.MediaColumns.DISPLAY_NAME, "$imageName.json")
                put(MediaStore.MediaColumns.MIME_TYPE, "application/json")
                put(MediaStore.MediaColumns.RELATIVE_PATH, "Documents/$folder")
            }
            resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, jsonValues)?.let { uri ->
                resolver.openOutputStream(uri)?.use {
                    it.write(json.toByteArray())
                }
                success = true
            }
        } else {
            // Android 9 and below: Direct file access
            val dir = File(Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_PICTURES), folder)
            if (!dir.exists()) dir.mkdirs()

            FileOutputStream(File(dir, "$imageName.jpg")).use {
                bitmap.compress(Bitmap.CompressFormat.JPEG, 95, it)
            }
            FileOutputStream(File(dir, "$imageName.json")).use {
                it.write(json.toByteArray())
            }
            success = true
        }

        withContext(Dispatchers.Main) {
            if (success) {
                Toast.makeText(ctx, "Saved: $imageName\n(Image + JSON)", Toast.LENGTH_SHORT).show()
            } else {
                Toast.makeText(ctx, "Failed to save metadata", Toast.LENGTH_SHORT).show()
            }
        }
    }
}

fun buildUploadMetadata(
    meta: CaptureMetadata?,
    quality: ImageUtils.QualityReport,
    measurement: LeafMeasurementData?,
    batchId: String,
    imageIndex: Int,
    bitmap: Bitmap,
    autoEnhanced: Boolean
): String {
    return buildString {
        appendLine("{")
        appendLine("  \"batch_id\": \"$batchId\",")
        appendLine("  \"image_index\": $imageIndex,")
        appendLine("  \"timestamp\": ${System.currentTimeMillis()},")
        appendLine("  \"device\": {")
        appendLine("    \"model\": \"${Build.MODEL}\",")
        appendLine("    \"manufacturer\": \"${Build.MANUFACTURER}\",")
        appendLine("    \"android_version\": \"${Build.VERSION.RELEASE}\"")
        appendLine("  },")
        appendLine("  \"image\": {")
        appendLine("    \"width\": ${bitmap.width},")
        appendLine("    \"height\": ${bitmap.height},")
        appendLine("    \"resolution_mp\": ${String.format("%.2f", quality.resolutionMP)}")
        appendLine("  },")
        appendLine("  \"quality\": {")
        appendLine("    \"blur_score\": ${String.format("%.1f", quality.blurScore)},")
        appendLine("    \"brightness\": ${String.format("%.1f", quality.brightness)},")
        appendLine("    \"has_glare\": ${quality.hasGlare},")
        appendLine("    \"glare_percentage\": ${String.format("%.2f", quality.glarePercentage * 100)},")
        appendLine("    \"has_cluttered_background\": ${quality.hasClutteredBackground},")
        appendLine("    \"is_passed\": ${quality.isPassed}")
        appendLine("  },")
        appendLine("  \"capture\": {")
        appendLine("    \"tilt_angle\": ${meta?.tiltAngle ?: 0f},")
        appendLine("    \"is_stable\": ${meta?.isStable ?: false},")
        appendLine("    \"white_background_pct\": ${String.format("%.2f", (meta?.whiteBackgroundPercent ?: 0f) * 100)},")
        appendLine("    \"auto_enhanced\": $autoEnhanced")
        appendLine("  },")
        appendLine("  \"measurement\": {")
        appendLine("    \"calibrated\": ${measurement?.calibrated ?: false},")
        if (measurement?.calibrated == true) {
            appendLine("    \"leaf_width_cm\": ${String.format("%.2f", measurement.leafWidthCm ?: 0f)},")
            appendLine("    \"leaf_height_cm\": ${String.format("%.2f", measurement.leafHeightCm ?: 0f)},")
            appendLine("    \"leaf_area_cm2\": ${String.format("%.2f", measurement.leafAreaCm2 ?: 0f)},")
        }
        appendLine("    \"leaf_percentage\": ${String.format("%.2f", measurement?.leafPercentage ?: 0f)},")
        appendLine("    \"used_ml_segmentation\": ${measurement?.usedMLSegmentation ?: false}")
        appendLine("  },")
        appendLine("  \"color_analysis\": {")
        appendLine("    \"greenness\": ${String.format("%.2f", measurement?.colorGreenness ?: 0f)},")
        appendLine("    \"uniformity\": ${String.format("%.2f", measurement?.colorUniformity ?: 0f)}")
        appendLine("  }")
        appendLine("}")
    }
}
