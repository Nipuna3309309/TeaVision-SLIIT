package com.nipuna.teavision.composables

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.ImageFormat
import android.graphics.Matrix
import android.hardware.Sensor
import android.hardware.SensorEvent
import android.hardware.SensorEventListener
import android.hardware.SensorManager
import android.hardware.camera2.CameraCharacteristics
import android.hardware.camera2.CameraManager
import android.net.Uri
import android.util.Size
import android.view.ViewGroup
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageCapture
import androidx.camera.core.ImageCaptureException
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.core.resolutionselector.AspectRatioStrategy
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material.icons.filled.CameraAlt
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.LightMode
import androidx.compose.material.icons.filled.PhoneAndroid
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material.icons.filled.Straighten
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalLifecycleOwner
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import com.nipuna.teavision.ui.theme.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.nio.ByteBuffer
import java.util.concurrent.Executors
import kotlin.math.abs
import kotlin.math.sqrt

private const val WHITE_LUMA_THRESHOLD = 180
private const val MIN_WHITE_RATIO = 0.40f
private const val INNER_ROI_FRACTION = 0.60f

data class MpOption(val label: String, val size: Size) {
    val mp: Float = (size.width * size.height) / 1_000_000f
}

fun getAvailableResolutions(context: Context): List<MpOption> {
    val cameraManager = context.getSystemService(Context.CAMERA_SERVICE) as CameraManager
    val resolutions = mutableListOf<MpOption>()

    try {
        val cameraId = cameraManager.cameraIdList.firstOrNull { id ->
            val characteristics = cameraManager.getCameraCharacteristics(id)
            characteristics.get(CameraCharacteristics.LENS_FACING) == CameraCharacteristics.LENS_FACING_BACK
        } ?: return getDefaultResolutions()

        val characteristics = cameraManager.getCameraCharacteristics(cameraId)
        val streamConfigMap = characteristics.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP)
            ?: return getDefaultResolutions()

        val outputSizes = streamConfigMap.getOutputSizes(ImageFormat.JPEG)
            ?.sortedByDescending { it.width * it.height }
            ?: return getDefaultResolutions()

        val targetMps = listOf(999f, 12f, 8f, 5f, 2f)

        for (targetMp in targetMps) {
            val bestMatch = if (targetMp > 100f) {
                outputSizes.firstOrNull()
            } else {
                outputSizes.minByOrNull {
                    val mp = (it.width * it.height) / 1_000_000f
                    abs(mp - targetMp)
                }
            }

            bestMatch?.let { size ->
                val mp = (size.width * size.height) / 1_000_000f
                val label = when {
                    mp >= 10 -> "${mp.toInt()}MP"
                    mp >= 1 -> "${String.format("%.1f", mp)}MP"
                    else -> "${(mp * 1000).toInt()}K"
                }
                if (resolutions.none { it.size == size }) {
                    resolutions.add(MpOption(label, size))
                }
            }
        }
    } catch (e: Exception) {
        return getDefaultResolutions()
    }

    return resolutions.ifEmpty { getDefaultResolutions() }
}

private fun getDefaultResolutions(): List<MpOption> {
    return listOf(
        MpOption("12MP", Size(4032, 3024)),
        MpOption("8MP", Size(3264, 2448)),
        MpOption("5MP", Size(2592, 1944)),
        MpOption("2MP", Size(1920, 1080))
    )
}

data class CaptureMetadata(
    val tiltAngle: Float,
    val isStable: Boolean,
    val whiteBackgroundPercent: Float,
    val timestamp: Long = System.currentTimeMillis()
)

data class LeafMeasurementData(
    val calibrated: Boolean = false,
    val pixelsPerCm: Float? = null,
    val qrSizeCm: Float? = null,
    val leafWidthCm: Float? = null,
    val leafHeightCm: Float? = null,
    val leafAreaCm2: Float? = null,
    val leafAreaPixels: Int? = null,
    val leafPercentage: Float? = null,
    val colorGreenness: Float? = null,
    val colorUniformity: Float? = null,
    val segmentationConfidence: Float? = null,
    val usedMLSegmentation: Boolean = false,
    val measurementMessage: String? = null
)

@Composable
fun CameraView(
    onImageCaptured: (Bitmap, Uri, CaptureMetadata) -> Unit,
    onError: (Exception) -> Unit
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    val coroutineScope = rememberCoroutineScope()

    // Sensors
    var isLevel by remember { mutableStateOf(false) }
    var isStable by remember { mutableStateOf(false) }
    var currentTilt by remember { mutableStateOf(0f) }

    // Background light detection (still runs for info, but user can override)
    var whiteBackgroundPercent by remember { mutableFloatStateOf(0f) }
    val isBackgroundAutoValid = whiteBackgroundPercent >= MIN_WHITE_RATIO

    // Manual light override - user can tick "light is OK"
    var lightManualOverride by remember { mutableStateOf(false) }
    val isLightOk = isBackgroundAutoValid || lightManualOverride

    // MP selection
    val mpOptions = remember { getAvailableResolutions(context) }
    var selectedMp by remember { mutableStateOf(mpOptions.firstOrNull() ?: MpOption("Default", Size(1920, 1080))) }
    var showMpMenu by remember { mutableStateOf(false) }

    // Camera state
    var imageCapture by remember { mutableStateOf<ImageCapture?>(null) }
    var isProcessing by remember { mutableStateOf(false) }

    // Distance - auto-detect with manual override
    val isCalibrated = remember { com.nipuna.teavision.utils.FixedDistanceMeasurement.isCalibrated(context) }
    var calibrationState by remember { mutableStateOf(isCalibrated) }
    var wasAutoDetected by remember { mutableStateOf(false) }
    var distanceManualOverride by remember { mutableStateOf(false) }
    val isDistanceOk = calibrationState || distanceManualOverride
    var showCalibrationDialog by remember { mutableStateOf(false) }

    // Auto-calibrate distance from camera intrinsics on first launch
    LaunchedEffect(Unit) {
        if (!calibrationState) {
            try {
                val autoDistance = com.nipuna.teavision.utils.FixedDistanceMeasurement.autoDetectDefaultDistance(context)
                if (autoDistance > 0f) {
                    com.nipuna.teavision.utils.FixedDistanceMeasurement.saveDistance(context, autoDistance)
                    calibrationState = true
                    wasAutoDetected = true
                }
            } catch (_: Exception) { }
        }
    }

    // Sensor logic
    DisposableEffect(Unit) {
        val sensorManager = context.getSystemService(Context.SENSOR_SERVICE) as SensorManager
        val accelerometer = sensorManager.getDefaultSensor(Sensor.TYPE_ACCELEROMETER)

        var lastX = 0f; var lastY = 0f; var lastZ = 0f

        val listener = object : SensorEventListener {
            override fun onSensorChanged(event: SensorEvent?) {
                event?.let {
                    val x = it.values[0]; val y = it.values[1]; val z = it.values[2]
                    val g = sqrt(x * x + y * y + z * z)
                    val tilt = Math.toDegrees(Math.acos((z / g).toDouble())).toFloat()
                    currentTilt = tilt
                    isLevel = tilt < 15
                    val delta = abs(x - lastX) + abs(y - lastY) + abs(z - lastZ)
                    isStable = delta < 0.5f
                    lastX = x; lastY = y; lastZ = z
                }
            }
            override fun onAccuracyChanged(s: Sensor?, a: Int) {}
        }
        sensorManager.registerListener(listener, accelerometer, SensorManager.SENSOR_DELAY_UI)
        onDispose { sensorManager.unregisterListener(listener) }
    }

    val isReady = isLevel && isStable && isLightOk && !isProcessing

    Box(modifier = Modifier.fillMaxSize().background(Color.Black)) {
        // 1. Camera Preview
        key(selectedMp) {
            AndroidView(
                factory = { ctx ->
                    val previewView = PreviewView(ctx).apply {
                        layoutParams = ViewGroup.LayoutParams(
                            ViewGroup.LayoutParams.MATCH_PARENT,
                            ViewGroup.LayoutParams.MATCH_PARENT
                        )
                        scaleType = PreviewView.ScaleType.FILL_CENTER
                    }

                    val cameraProviderFuture = ProcessCameraProvider.getInstance(ctx)
                    cameraProviderFuture.addListener({
                        val cameraProvider = cameraProviderFuture.get()

                        val preview = Preview.Builder().build().also {
                            it.setSurfaceProvider(previewView.surfaceProvider)
                        }

                        val resolutionSelector = ResolutionSelector.Builder()
                            .setResolutionStrategy(
                                ResolutionStrategy(
                                    selectedMp.size,
                                    ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER
                                )
                            )
                            .setAspectRatioStrategy(AspectRatioStrategy.RATIO_4_3_FALLBACK_AUTO_STRATEGY)
                            .build()

                        val imgCapture = ImageCapture.Builder()
                            .setResolutionSelector(resolutionSelector)
                            .setCaptureMode(ImageCapture.CAPTURE_MODE_MAXIMIZE_QUALITY)
                            .build()
                        imageCapture = imgCapture

                        val analysisExecutor = Executors.newSingleThreadExecutor()
                        val analysisResolutionSelector = ResolutionSelector.Builder()
                            .setResolutionStrategy(
                                ResolutionStrategy(
                                    Size(1280, 960),
                                    ResolutionStrategy.FALLBACK_RULE_CLOSEST_LOWER
                                )
                            )
                            .build()

                        val imageAnalysis = ImageAnalysis.Builder()
                            .setResolutionSelector(analysisResolutionSelector)
                            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                            .build()
                            .also { analysis ->
                                analysis.setAnalyzer(analysisExecutor) { imageProxy ->
                                    val ratio = calculateWhiteRatio(imageProxy)
                                    coroutineScope.launch(Dispatchers.Main) {
                                        whiteBackgroundPercent = ratio
                                    }
                                    imageProxy.close()
                                }
                            }

                        val cameraSelector = CameraSelector.DEFAULT_BACK_CAMERA

                        try {
                            cameraProvider.unbindAll()
                            cameraProvider.bindToLifecycle(
                                lifecycleOwner,
                                cameraSelector,
                                preview,
                                imgCapture,
                                imageAnalysis
                            )
                        } catch (e: Exception) {
                            onError(e)
                        }
                    }, ContextCompat.getMainExecutor(ctx))

                    previewView
                },
                modifier = Modifier.fillMaxSize()
            )
        }

        // 2. Top gradient for readability
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(120.dp)
                .align(Alignment.TopCenter)
                .background(
                    Brush.verticalGradient(
                        colors = listOf(Color.Black.copy(alpha = 0.6f), Color.Transparent)
                    )
                )
        )

        // 3. Bottom gradient
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .height(180.dp)
                .align(Alignment.BottomCenter)
                .background(
                    Brush.verticalGradient(
                        colors = listOf(Color.Transparent, Color.Black.copy(alpha = 0.7f))
                    )
                )
        )

        // 4. Top bar - MP selector + Settings
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .align(Alignment.TopCenter)
                .padding(horizontal = 16.dp, vertical = 12.dp)
                .statusBarsPadding(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically
        ) {
            // Resolution chip
            Surface(
                shape = RoundedCornerShape(20.dp),
                color = Color.White.copy(alpha = 0.15f),
                onClick = { showMpMenu = true }
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Text(
                        text = selectedMp.label,
                        color = Color.White,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                    Spacer(Modifier.width(2.dp))
                    Icon(
                        Icons.Default.ArrowDropDown,
                        contentDescription = "Select resolution",
                        tint = Color.White.copy(alpha = 0.7f),
                        modifier = Modifier.size(18.dp)
                    )
                }
                DropdownMenu(
                    expanded = showMpMenu,
                    onDismissRequest = { showMpMenu = false }
                ) {
                    mpOptions.forEach { option ->
                        DropdownMenuItem(
                            text = {
                                Text(
                                    "${option.label} (${option.size.width}x${option.size.height})",
                                    style = MaterialTheme.typography.bodyMedium
                                )
                            },
                            onClick = {
                                selectedMp = option
                                showMpMenu = false
                            }
                        )
                    }
                }
            }

            // Distance setup chip
            Surface(
                shape = RoundedCornerShape(20.dp),
                color = if (isDistanceOk) CaptureReady.copy(alpha = 0.2f)
                        else Color.White.copy(alpha = 0.15f),
                onClick = { showCalibrationDialog = true }
            ) {
                Row(
                    modifier = Modifier.padding(horizontal = 14.dp, vertical = 8.dp),
                    verticalAlignment = Alignment.CenterVertically
                ) {
                    Icon(
                        Icons.Default.Straighten,
                        contentDescription = null,
                        tint = if (isDistanceOk) CaptureReady else Color.White,
                        modifier = Modifier.size(16.dp)
                    )
                    Spacer(Modifier.width(6.dp))
                    val distanceVal = com.nipuna.teavision.utils.FixedDistanceMeasurement.getDistance(context).toInt()
                    Text(
                        text = when {
                            calibrationState && wasAutoDetected -> "Auto ${distanceVal}cm"
                            calibrationState -> "${distanceVal}cm"
                            distanceManualOverride -> "OK"
                            else -> "Distance"
                        },
                        color = if (isDistanceOk) CaptureReady else Color.White,
                        fontSize = 14.sp,
                        fontWeight = FontWeight.SemiBold
                    )
                }
            }
        }

        // 5. Status pills (center area) - compact, non-intrusive
        Column(
            modifier = Modifier
                .align(Alignment.CenterStart)
                .padding(start = 12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            // Tilt indicator
            StatusPill(
                label = "${currentTilt.toInt()}°",
                isOk = isLevel,
                icon = Icons.Default.PhoneAndroid
            )

            // Stability indicator
            StatusPill(
                label = if (isStable) "Stable" else "Moving",
                isOk = isStable
            )
        }

        // 6. Light status + manual override (right side)
        Column(
            modifier = Modifier
                .align(Alignment.CenterEnd)
                .padding(end = 12.dp),
            horizontalAlignment = Alignment.End,
            verticalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            val bgPct = (whiteBackgroundPercent * 100).toInt()

            // Light percentage
            StatusPill(
                label = "Light ${bgPct}%",
                isOk = isLightOk,
                icon = Icons.Default.LightMode
            )

            // Manual light override toggle
            if (!isBackgroundAutoValid) {
                Surface(
                    shape = RoundedCornerShape(16.dp),
                    color = if (lightManualOverride) CaptureReady.copy(alpha = 0.3f)
                            else Color.White.copy(alpha = 0.15f),
                    onClick = { lightManualOverride = !lightManualOverride }
                ) {
                    Row(
                        modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                    ) {
                        if (lightManualOverride) {
                            Icon(
                                Icons.Default.Check,
                                contentDescription = null,
                                tint = CaptureReady,
                                modifier = Modifier.size(14.dp)
                            )
                        }
                        Text(
                            text = if (lightManualOverride) "Light OK" else "Light OK?",
                            color = if (lightManualOverride) CaptureReady else Color.White.copy(alpha = 0.8f),
                            fontSize = 12.sp,
                            fontWeight = FontWeight.Medium
                        )
                    }
                }
            }
        }

        // 7. Bottom controls
        Column(
            modifier = Modifier
                .align(Alignment.BottomCenter)
                .padding(bottom = 24.dp)
                .navigationBarsPadding(),
            horizontalAlignment = Alignment.CenterHorizontally
        ) {
            // Status text (only when something is wrong)
            if (!isReady && !isProcessing) {
                val statusText = when {
                    !isLevel -> "Hold phone flat"
                    !isStable -> "Hold still"
                    !isLightOk -> "Check lighting"
                    else -> ""
                }
                if (statusText.isNotEmpty()) {
                    Text(
                        text = statusText,
                        color = Color.White.copy(alpha = 0.8f),
                        fontSize = 13.sp,
                        fontWeight = FontWeight.Medium,
                        modifier = Modifier
                            .padding(bottom = 16.dp)
                            .background(
                                Color.Black.copy(alpha = 0.4f),
                                RoundedCornerShape(20.dp)
                            )
                            .padding(horizontal = 20.dp, vertical = 8.dp)
                    )
                }
            }

            // Capture button
            val buttonColor by animateColorAsState(
                targetValue = if (isReady) CaptureReady else CaptureNotReady,
                animationSpec = tween(300),
                label = "buttonColor"
            )
            val buttonSize by animateDpAsState(
                targetValue = if (isReady) 76.dp else 72.dp,
                animationSpec = tween(300),
                label = "buttonSize"
            )

            Box(
                modifier = Modifier
                    .size(buttonSize + 8.dp)
                    .clip(CircleShape)
                    .border(3.dp, Color.White.copy(alpha = 0.5f), CircleShape)
                    .padding(4.dp)
                    .clip(CircleShape)
                    .background(buttonColor)
                    .clickable(
                        enabled = isReady && imageCapture != null,
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null
                    ) {
                        if (isReady && imageCapture != null) {
                            isProcessing = true
                            val metadata = CaptureMetadata(
                                tiltAngle = currentTilt,
                                isStable = isStable,
                                whiteBackgroundPercent = whiteBackgroundPercent
                            )

                            imageCapture?.takePicture(
                                ContextCompat.getMainExecutor(context),
                                object : ImageCapture.OnImageCapturedCallback() {
                                    override fun onCaptureSuccess(image: ImageProxy) {
                                        coroutineScope.launch(Dispatchers.IO) {
                                            try {
                                                val bitmap = imageProxyToBitmap(image)
                                                image.close()

                                                val file = File.createTempFile("tv_temp", ".jpg", context.cacheDir)
                                                file.outputStream().use {
                                                    bitmap.compress(Bitmap.CompressFormat.JPEG, 95, it)
                                                }

                                                withContext(Dispatchers.Main) {
                                                    isProcessing = false
                                                    onImageCaptured(bitmap, Uri.fromFile(file), metadata)
                                                }
                                            } catch (e: Exception) {
                                                withContext(Dispatchers.Main) {
                                                    isProcessing = false
                                                    onError(e)
                                                }
                                            }
                                        }
                                    }

                                    override fun onError(exception: ImageCaptureException) {
                                        isProcessing = false
                                        onError(exception)
                                    }
                                }
                            )
                        }
                    },
                contentAlignment = Alignment.Center
            ) {
                if (isProcessing) {
                    CircularProgressIndicator(
                        color = Color.White,
                        strokeWidth = 3.dp,
                        modifier = Modifier.size(32.dp)
                    )
                } else {
                    Icon(
                        imageVector = Icons.Filled.CameraAlt,
                        contentDescription = "Capture",
                        tint = Color.White,
                        modifier = Modifier.size(32.dp)
                    )
                }
            }

            // Resolution info below button
            Text(
                text = "${selectedMp.size.width}x${selectedMp.size.height}",
                color = Color.White.copy(alpha = 0.5f),
                fontSize = 11.sp,
                modifier = Modifier.padding(top = 8.dp)
            )
        }

        // Calibration dialog
        if (showCalibrationDialog) {
            CalibrationDialog(
                onDismiss = { showCalibrationDialog = false },
                onSave = { distance ->
                    com.nipuna.teavision.utils.FixedDistanceMeasurement.saveDistance(context, distance)
                    calibrationState = true
                    wasAutoDetected = false
                    showCalibrationDialog = false
                },
                onManualOverride = {
                    distanceManualOverride = true
                    showCalibrationDialog = false
                }
            )
        }
    }
}

@Composable
private fun StatusPill(
    label: String,
    isOk: Boolean,
    icon: androidx.compose.ui.graphics.vector.ImageVector? = null
) {
    val pillColor by animateColorAsState(
        targetValue = if (isOk) CaptureReady.copy(alpha = 0.2f)
                      else Color.White.copy(alpha = 0.1f),
        animationSpec = tween(300),
        label = "pillColor"
    )
    val textColor by animateColorAsState(
        targetValue = if (isOk) CaptureReady else Color.White.copy(alpha = 0.7f),
        animationSpec = tween(300),
        label = "textColor"
    )

    Surface(
        shape = RoundedCornerShape(16.dp),
        color = pillColor
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            if (icon != null) {
                Icon(
                    icon,
                    contentDescription = null,
                    tint = textColor,
                    modifier = Modifier.size(14.dp)
                )
            }
            Text(
                text = label,
                color = textColor,
                fontSize = 12.sp,
                fontWeight = FontWeight.Medium
            )
        }
    }
}

private fun calculateWhiteRatio(imageProxy: ImageProxy): Float {
    val plane = imageProxy.planes[0]
    val buffer = plane.buffer
    val rowStride = plane.rowStride
    val pixelStride = plane.pixelStride
    val width = imageProxy.width
    val height = imageProxy.height

    val innerWidth = (width * INNER_ROI_FRACTION).toInt()
    val innerHeight = (height * INNER_ROI_FRACTION).toInt()
    val innerStartX = (width - innerWidth) / 2
    val innerStartY = (height - innerHeight) / 2
    val innerEndX = innerStartX + innerWidth
    val innerEndY = innerStartY + innerHeight

    var white = 0
    var total = 0

    var y = 0
    while (y < height) {
        val rowOffset = y * rowStride
        var x = 0
        while (x < width) {
            val inInnerBox = x in innerStartX until innerEndX && y in innerStartY until innerEndY
            val idx = rowOffset + x * pixelStride
            if (!inInnerBox && idx < buffer.limit()) {
                val luma = buffer.get(idx).toInt() and 0xFF
                if (luma >= WHITE_LUMA_THRESHOLD) {
                    white++
                }
                total++
            }
            x += 2
        }
        y += 2
    }

    if (total == 0) return 0f
    return white.toFloat() / total
}

private fun imageProxyToBitmap(image: ImageProxy): Bitmap {
    val buffer: ByteBuffer = image.planes[0].buffer
    val bytes = ByteArray(buffer.remaining())
    buffer.get(bytes)
    val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)

    val rotationDegrees = image.imageInfo.rotationDegrees
    return if (rotationDegrees != 0) {
        val matrix = Matrix().apply { postRotate(rotationDegrees.toFloat()) }
        Bitmap.createBitmap(bitmap, 0, 0, bitmap.width, bitmap.height, matrix, true)
    } else {
        bitmap
    }
}
