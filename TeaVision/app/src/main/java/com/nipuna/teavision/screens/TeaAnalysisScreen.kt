package com.nipuna.teavision.screens

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalConfiguration
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nipuna.teavision.composables.CaptureMetadata
import com.nipuna.teavision.composables.LeafMeasurementData
import com.nipuna.teavision.ui.theme.*
import com.nipuna.teavision.utils.ImageUtils
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TeaAnalysisScreen(
    bitmap: Bitmap,
    quality: ImageUtils.QualityReport,
    meta: CaptureMetadata?,
    measurement: LeafMeasurementData?,
    segmentationMask: Bitmap?,
    batchId: String,
    batchImageIndex: Int,
    onBack: () -> Unit,
    onSave: (Bitmap, Boolean, Float) -> Unit,
    onUpload: (Bitmap, String, (Boolean, String) -> Unit) -> Unit,
    onNewBatch: () -> Unit
) {
    val context = LocalContext.current
    val prefs = context.getSharedPreferences("teavision_prefs", Context.MODE_PRIVATE)
    var serverIp by remember { mutableStateOf(prefs.getString("server_ip", "") ?: "") }
    var uploadStatus by remember { mutableStateOf<String?>(null) }
    var isUploading by remember { mutableStateOf(false) }
    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        "Analysis",
                        fontWeight = FontWeight.Bold,
                        fontSize = 20.sp
                    )
                },
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(Icons.Default.ArrowBack, "Back")
                    }
                },
                colors = TopAppBarDefaults.topAppBarColors(
                    containerColor = MaterialTheme.colorScheme.background
                )
            )
        }
    ) { pad ->
        Column(
            modifier = Modifier
                .padding(pad)
                .fillMaxSize()
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            // 1. Image Preview - uses real aspect ratio for proper display
            var showMask by remember { mutableStateOf(false) }
            var enhancePhoto by remember { mutableStateOf(false) }
            var enhancementStrength by remember { mutableFloatStateOf(0.45f) }
            var enhancedPhoto by remember(bitmap) { mutableStateOf<Bitmap?>(null) }
            var isEnhancing by remember { mutableStateOf(false) }

            LaunchedEffect(bitmap, enhancePhoto, enhancementStrength) {
                if (!enhancePhoto) {
                    enhancedPhoto = null
                    isEnhancing = false
                    return@LaunchedEffect
                }

                isEnhancing = true
                val source = bitmap
                val strength = enhancementStrength
                enhancedPhoto = withContext(Dispatchers.Default) {
                    ImageUtils.enhanceImage(source, strength)
                }
                isEnhancing = false
            }

            val photoBitmap = if (enhancePhoto) (enhancedPhoto ?: bitmap) else bitmap
            val displayBitmap = if (showMask && segmentationMask != null) segmentationMask else photoBitmap
            val imageAspectRatio = displayBitmap.width.toFloat() / displayBitmap.height.toFloat()
            // Cap the image height to 60% of screen height for good scroll UX
            val screenHeight = LocalConfiguration.current.screenHeightDp.dp
            val maxImageHeight = screenHeight * 0.55f

            Card(
                shape = RoundedCornerShape(16.dp),
                colors = CardDefaults.cardColors(
                    containerColor = Color.Black
                )
            ) {
                Box {
                    Image(
                        bitmap = displayBitmap.asImageBitmap(),
                        contentDescription = "Captured Leaf",
                        contentScale = ContentScale.Fit,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 200.dp, max = maxImageHeight)
                            .aspectRatio(imageAspectRatio, matchHeightConstraintsFirst = false)
                            .clip(RoundedCornerShape(16.dp))
                    )

                    // Batch badge
                    Surface(
                        shape = RoundedCornerShape(bottomEnd = 16.dp),
                        color = MaterialTheme.colorScheme.primary.copy(alpha = 0.85f),
                        modifier = Modifier.align(Alignment.TopStart)
                    ) {
                        Text(
                            text = "#${batchImageIndex + 1}",
                            color = Color.White,
                            fontWeight = FontWeight.Bold,
                            fontSize = 14.sp,
                            modifier = Modifier.padding(horizontal = 14.dp, vertical = 6.dp)
                        )
                    }

                    // Image dimensions info
                    Surface(
                        shape = RoundedCornerShape(topStart = 16.dp),
                        color = Color.Black.copy(alpha = 0.5f),
                            modifier = Modifier.align(Alignment.BottomEnd)
                    ) {
                        Text(
                            text = "${photoBitmap.width} x ${photoBitmap.height}",
                            color = Color.White.copy(alpha = 0.8f),
                            fontSize = 11.sp,
                            modifier = Modifier.padding(horizontal = 10.dp, vertical = 4.dp)
                        )
                    }

                    // Mask toggle
                    if (segmentationMask != null) {
                        Surface(
                            shape = RoundedCornerShape(bottomStart = 16.dp),
                            color = Color.Black.copy(alpha = 0.5f),
                            onClick = { showMask = !showMask },
                            modifier = Modifier.align(Alignment.TopEnd)
                        ) {
                            Row(
                                modifier = Modifier.padding(horizontal = 12.dp, vertical = 6.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                Icon(
                                    if (showMask) Icons.Default.Image else Icons.Default.Layers,
                                    contentDescription = null,
                                    tint = Color.White,
                                    modifier = Modifier.size(16.dp)
                                )
                                Text(
                                    if (showMask) "Photo" else "Mask",
                                    color = Color.White,
                                    fontSize = 12.sp
                                )
                            }
                        }
                    }
                }
            }

            // 2. Enhancement controls
            Card(
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
                )
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically
                    ) {
                        Column {
                            Text(
                                "Enhance Photo",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 15.sp
                            )
                            Text(
                                "Improves tone and sharpness without upscaling.",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                        Switch(
                            checked = enhancePhoto,
                            onCheckedChange = { enhancePhoto = it }
                        )
                    }

                    if (enhancePhoto) {
                        Text(
                            "Strength: ${(enhancementStrength * 100).toInt()}%",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )
                        Slider(
                            value = enhancementStrength,
                            onValueChange = { enhancementStrength = it },
                            valueRange = 0.15f..0.95f
                        )

                        if (isEnhancing) {
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                CircularProgressIndicator(
                                    strokeWidth = 2.dp,
                                    modifier = Modifier.size(14.dp)
                                )
                                Text(
                                    "Applying enhancement...",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }
            }

            // 3. Quality status - compact
            val qualityColor = if (quality.isPassed) StatusGood else StatusBad
            Card(
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(
                    containerColor = qualityColor.copy(alpha = 0.1f)
                )
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(14.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    Row(
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Icon(
                            if (quality.isPassed) Icons.Default.CheckCircle else Icons.Default.Warning,
                            contentDescription = null,
                            tint = qualityColor,
                            modifier = Modifier.size(24.dp)
                        )
                        Column {
                            Text(
                                if (quality.isPassed) "Quality Passed" else "Quality Issues",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 15.sp
                            )
                            Text(
                                "${String.format("%.1f", quality.resolutionMP)}MP  |  Sharpness: ${String.format("%.0f", quality.blurScore)}",
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }

                // Quality details
                Column(
                    modifier = Modifier.padding(start = 14.dp, end = 14.dp, bottom = 14.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp)
                ) {
                    QualityRow("Brightness", "${String.format("%.0f", quality.brightness)}",
                        isOk = quality.brightness in 40f..220f)
                    QualityRow("Glare", "${String.format("%.1f", quality.glarePercentage * 100)}%",
                        isOk = !quality.hasGlare)
                    QualityRow("Background", if (quality.hasClutteredBackground) "Cluttered" else "Clean",
                        isOk = !quality.hasClutteredBackground)

                    meta?.let {
                        val pct = (it.whiteBackgroundPercent * 100).toInt()
                        QualityRow("Lighting", "${pct}%",
                            isOk = it.whiteBackgroundPercent >= 0.40f)
                    }

                    if (!quality.isPassed && quality.failureReasons.isNotEmpty()) {
                        Spacer(Modifier.height(4.dp))
                        quality.failureReasons.forEach { reason ->
                            Text(
                                reason,
                                color = StatusBad,
                                fontSize = 12.sp
                            )
                        }
                    }
                }
            }

            // 4. Measurements
            measurement?.let { m ->
                Card(
                    shape = RoundedCornerShape(12.dp),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f)
                    )
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        Text(
                            "Measurements",
                            fontWeight = FontWeight.SemiBold,
                            fontSize = 15.sp
                        )

                        if (m.calibrated) {
                            // Measurement grid
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceEvenly
                            ) {
                                MeasurementValue("Width", "${String.format("%.1f", m.leafWidthCm ?: 0f)} cm")
                                MeasurementValue("Height", "${String.format("%.1f", m.leafHeightCm ?: 0f)} cm")
                                MeasurementValue("Area", "${String.format("%.1f", m.leafAreaCm2 ?: 0f)} cm²")
                            }

                            HorizontalDivider(
                                modifier = Modifier.padding(vertical = 4.dp),
                                color = MaterialTheme.colorScheme.outlineVariant
                            )

                            // Extra stats in a compact row
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceEvenly
                            ) {
                                m.leafPercentage?.let {
                                    MeasurementValue("Coverage", "${String.format("%.1f", it)}%")
                                }
                                m.colorGreenness?.let {
                                    MeasurementValue("Green", "${String.format("%.0f", it * 100)}%")
                                }
                                MeasurementValue(
                                    "Method",
                                    if (m.usedMLSegmentation) "ML" else "Color"
                                )
                            }
                        } else {
                            Text(
                                m.measurementMessage ?: "Place a QR reference card (TEAVISION:<size_cm>) next to the leaf for measurements.",
                                style = MaterialTheme.typography.bodySmall,
                                color = MaterialTheme.colorScheme.onSurfaceVariant
                            )
                        }
                    }
                }
            }

            // 5. Batch info - compact
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(
                        MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.3f),
                        RoundedCornerShape(12.dp)
                    )
                    .padding(12.dp),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically
            ) {
                Column {
                    Text(
                        batchId,
                        fontSize = 11.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )
                }
                TextButton(onClick = onNewBatch) {
                    Icon(Icons.Default.Add, null, Modifier.size(16.dp))
                    Spacer(Modifier.width(4.dp))
                    Text("New Batch", fontSize = 13.sp)
                }
            }

            // 6. Send to Website
            Card(
                shape = RoundedCornerShape(12.dp),
                colors = CardDefaults.cardColors(
                    containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
                )
            ) {
                Column(
                    modifier = Modifier.padding(14.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Text(
                        "Send to Website",
                        fontWeight = FontWeight.SemiBold,
                        fontSize = 15.sp
                    )
                    Text(
                        "Enter your laptop's IP (same WiFi network)",
                        fontSize = 12.sp,
                        color = MaterialTheme.colorScheme.onSurfaceVariant
                    )

                    OutlinedTextField(
                        value = serverIp,
                        onValueChange = {
                            serverIp = it
                            prefs.edit().putString("server_ip", it).apply()
                        },
                        placeholder = { Text("e.g. 192.168.1.100", fontSize = 14.sp) },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(10.dp),
                        textStyle = LocalTextStyle.current.copy(fontSize = 14.sp)
                    )

                    val uploadBitmap = if (enhancePhoto) (enhancedPhoto ?: bitmap) else bitmap
                    Button(
                        enabled = serverIp.isNotBlank() && !isUploading,
                        onClick = {
                            isUploading = true
                            uploadStatus = null
                            onUpload(uploadBitmap, serverIp) { success, msg ->
                                isUploading = false
                                uploadStatus = if (success) "Sent to website!" else msg
                            }
                        },
                        modifier = Modifier
                            .fillMaxWidth()
                            .height(48.dp),
                        shape = RoundedCornerShape(12.dp),
                        colors = ButtonDefaults.buttonColors(
                            containerColor = Color(0xFF1976D2)
                        )
                    ) {
                        if (isUploading) {
                            CircularProgressIndicator(
                                color = Color.White,
                                strokeWidth = 2.dp,
                                modifier = Modifier.size(18.dp)
                            )
                            Spacer(Modifier.width(8.dp))
                            Text("Sending...", fontWeight = FontWeight.SemiBold)
                        } else {
                            Icon(Icons.Default.Send, null, Modifier.size(18.dp))
                            Spacer(Modifier.width(8.dp))
                            Text("Send to Website", fontWeight = FontWeight.SemiBold)
                        }
                    }

                    uploadStatus?.let { status ->
                        val isSuccess = status.startsWith("Sent") || status.startsWith("Success")
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(6.dp)
                        ) {
                            Icon(
                                if (isSuccess) Icons.Default.CheckCircle else Icons.Default.Error,
                                contentDescription = null,
                                tint = if (isSuccess) StatusGood else StatusBad,
                                modifier = Modifier.size(16.dp)
                            )
                            Text(
                                status,
                                fontSize = 12.sp,
                                color = if (isSuccess) StatusGood else StatusBad
                            )
                        }
                    }
                }
            }

            // 7. Actions
            Spacer(Modifier.height(4.dp))

            if (quality.isPassed) {
                val saveBitmap = if (enhancePhoto) (enhancedPhoto ?: bitmap) else bitmap
                Button(
                    enabled = !isEnhancing,
                    onClick = { onSave(saveBitmap, enhancePhoto, enhancementStrength) },
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(52.dp),
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.primary
                    )
                ) {
                    Icon(Icons.Default.Save, null, Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Save to Dataset", fontWeight = FontWeight.SemiBold)
                }

                OutlinedButton(
                    onClick = onBack,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(48.dp),
                    shape = RoundedCornerShape(14.dp)
                ) {
                    Icon(Icons.Default.Refresh, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Retake")
                }
            } else {
                Button(
                    onClick = onBack,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(52.dp),
                    shape = RoundedCornerShape(14.dp),
                    colors = ButtonDefaults.buttonColors(
                        containerColor = MaterialTheme.colorScheme.error
                    )
                ) {
                    Icon(Icons.Default.Refresh, null, Modifier.size(20.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Retake Photo", fontWeight = FontWeight.SemiBold)
                }
            }

            Spacer(Modifier.height(16.dp))
        }
    }
}

@Composable
private fun QualityRow(label: String, value: String, isOk: Boolean) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween
    ) {
        Text(
            label,
            fontSize = 13.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            value,
            fontSize = 13.sp,
            fontWeight = FontWeight.Medium,
            color = if (isOk) StatusGood else StatusBad
        )
    }
}

@Composable
private fun MeasurementValue(label: String, value: String) {
    Column(
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            label,
            fontSize = 11.sp,
            color = MaterialTheme.colorScheme.onSurfaceVariant
        )
        Text(
            value,
            fontSize = 16.sp,
            fontWeight = FontWeight.Bold,
            color = MaterialTheme.colorScheme.onSurface
        )
    }
}
