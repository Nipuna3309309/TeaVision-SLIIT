package com.nipuna.teavision.screens

import android.content.Context
import android.graphics.Bitmap
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.nipuna.teavision.network.LogbookUploader
import com.nipuna.teavision.ui.theme.*
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun LogbookResultScreen(
    bitmap: Bitmap,
    onBack: () -> Unit,
    onRetake: () -> Unit
) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val prefs = context.getSharedPreferences("teavision_prefs", Context.MODE_PRIVATE)

    var serverIp by remember { mutableStateOf(prefs.getString("server_ip", "") ?: "") }
    var ocrResult by remember { mutableStateOf<LogbookUploader.OcrResult?>(null) }
    var isProcessing by remember { mutableStateOf(false) }
    var showImage by remember { mutableStateOf(true) }
    var selectedTableIndex by remember { mutableIntStateOf(0) }

    Scaffold(
        topBar = {
            TopAppBar(
                title = {
                    Text(
                        "Logbook Scanner",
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
        LazyColumn(
            modifier = Modifier
                .padding(pad)
                .fillMaxSize()
                .padding(horizontal = 16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            contentPadding = PaddingValues(vertical = 12.dp)
        ) {
            // 1. Captured Image Preview (collapsible)
            item {
                Card(
                    shape = RoundedCornerShape(16.dp),
                    colors = CardDefaults.cardColors(containerColor = Color.Black)
                ) {
                    Column {
                        // Toggle header
                        Surface(
                            onClick = { showImage = !showImage },
                            color = Color.Transparent
                        ) {
                            Row(
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(12.dp),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        Icons.Default.Image,
                                        contentDescription = null,
                                        tint = Color.White.copy(alpha = 0.8f),
                                        modifier = Modifier.size(18.dp)
                                    )
                                    Text(
                                        "Captured Image",
                                        color = Color.White.copy(alpha = 0.8f),
                                        fontSize = 14.sp,
                                        fontWeight = FontWeight.Medium
                                    )
                                }
                                Icon(
                                    if (showImage) Icons.Default.ExpandLess else Icons.Default.ExpandMore,
                                    contentDescription = null,
                                    tint = Color.White.copy(alpha = 0.5f),
                                    modifier = Modifier.size(20.dp)
                                )
                            }
                        }

                        if (showImage) {
                            val aspectRatio = bitmap.width.toFloat() / bitmap.height.toFloat()
                            Image(
                                bitmap = bitmap.asImageBitmap(),
                                contentDescription = "Logbook scan",
                                contentScale = ContentScale.Fit,
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .heightIn(min = 120.dp, max = 300.dp)
                                    .aspectRatio(aspectRatio, matchHeightConstraintsFirst = false)
                                    .clip(RoundedCornerShape(bottomStart = 16.dp, bottomEnd = 16.dp))
                            )
                        }
                    }
                }
            }

            // 2. Server IP + Process
            item {
                Card(
                    shape = RoundedCornerShape(12.dp),
                    colors = CardDefaults.cardColors(
                        containerColor = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
                    )
                ) {
                    Column(
                        modifier = Modifier.padding(14.dp),
                        verticalArrangement = Arrangement.spacedBy(10.dp)
                    ) {
                        Row(
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                        ) {
                            Icon(
                                Icons.Default.Cloud,
                                contentDescription = null,
                                tint = MaterialTheme.colorScheme.primary,
                                modifier = Modifier.size(20.dp)
                            )
                            Text(
                                "Extract Table Data",
                                fontWeight = FontWeight.SemiBold,
                                fontSize = 15.sp
                            )
                        }

                        Text(
                            "Send to server for perspective correction, grid detection, and OCR extraction",
                            fontSize = 12.sp,
                            color = MaterialTheme.colorScheme.onSurfaceVariant
                        )

                        OutlinedTextField(
                            value = serverIp,
                            onValueChange = {
                                serverIp = it
                                prefs.edit().putString("server_ip", it).apply()
                            },
                            placeholder = { Text("Server IP (e.g. 192.168.1.100)", fontSize = 14.sp) },
                            singleLine = true,
                            modifier = Modifier.fillMaxWidth(),
                            shape = RoundedCornerShape(10.dp),
                            textStyle = LocalTextStyle.current.copy(fontSize = 14.sp),
                            leadingIcon = {
                                Icon(
                                    Icons.Default.Wifi,
                                    contentDescription = null,
                                    modifier = Modifier.size(18.dp)
                                )
                            }
                        )

                        Button(
                            enabled = serverIp.isNotBlank() && !isProcessing,
                            onClick = {
                                isProcessing = true
                                ocrResult = null
                                scope.launch {
                                    val result = LogbookUploader.extractLogbook(serverIp, bitmap)
                                    isProcessing = false
                                    ocrResult = result
                                    selectedTableIndex = 0
                                }
                            },
                            modifier = Modifier
                                .fillMaxWidth()
                                .height(50.dp),
                            shape = RoundedCornerShape(12.dp),
                            colors = ButtonDefaults.buttonColors(
                                containerColor = TeaAccent40
                            )
                        ) {
                            if (isProcessing) {
                                CircularProgressIndicator(
                                    color = Color.White,
                                    strokeWidth = 2.dp,
                                    modifier = Modifier.size(20.dp)
                                )
                                Spacer(Modifier.width(10.dp))
                                Text("Processing OCR...", fontWeight = FontWeight.SemiBold)
                            } else {
                                Icon(Icons.Default.DocumentScanner, null, Modifier.size(20.dp))
                                Spacer(Modifier.width(10.dp))
                                Text("Extract Table Data", fontWeight = FontWeight.SemiBold)
                            }
                        }
                    }
                }
            }

            // 3. OCR Results
            ocrResult?.let { result ->
                if (!result.success) {
                    // Error state
                    item {
                        Card(
                            shape = RoundedCornerShape(12.dp),
                            colors = CardDefaults.cardColors(
                                containerColor = StatusBad.copy(alpha = 0.1f)
                            )
                        ) {
                            Row(
                                modifier = Modifier.padding(16.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(12.dp)
                            ) {
                                Icon(
                                    Icons.Default.Error,
                                    contentDescription = null,
                                    tint = StatusBad,
                                    modifier = Modifier.size(24.dp)
                                )
                                Column {
                                    Text(
                                        "OCR Failed",
                                        fontWeight = FontWeight.SemiBold,
                                        color = StatusBad
                                    )
                                    Text(
                                        result.errorMessage ?: "Unknown error",
                                        fontSize = 13.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                            }
                        }
                    }
                } else {
                    // Success summary
                    item {
                        Card(
                            shape = RoundedCornerShape(12.dp),
                            colors = CardDefaults.cardColors(
                                containerColor = StatusGood.copy(alpha = 0.1f)
                            )
                        ) {
                            Column(modifier = Modifier.padding(14.dp)) {
                                Row(
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        Icons.Default.CheckCircle,
                                        contentDescription = null,
                                        tint = StatusGood,
                                        modifier = Modifier.size(24.dp)
                                    )
                                    Column {
                                        Text(
                                            "OCR Extraction Complete",
                                            fontWeight = FontWeight.SemiBold,
                                            fontSize = 15.sp,
                                            color = StatusGood
                                        )
                                        Text(
                                            "${result.totalTables} table(s) found  |  Layout: ${result.layout}  |  ${result.imageSize}",
                                            fontSize = 12.sp,
                                            color = MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                }
                            }
                        }
                    }

                    // Table selector tabs (if multiple tables)
                    if (result.tables.size > 1) {
                        item {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.spacedBy(8.dp)
                            ) {
                                result.tables.forEachIndexed { index, table ->
                                    FilterChip(
                                        selected = selectedTableIndex == index,
                                        onClick = { selectedTableIndex = index },
                                        label = {
                                            Text(
                                                table.name,
                                                fontSize = 13.sp,
                                                fontWeight = if (selectedTableIndex == index) FontWeight.Bold else FontWeight.Normal
                                            )
                                        },
                                        leadingIcon = if (selectedTableIndex == index) {
                                            {
                                                Icon(
                                                    Icons.Default.TableChart,
                                                    contentDescription = null,
                                                    modifier = Modifier.size(16.dp)
                                                )
                                            }
                                        } else null
                                    )
                                }
                            }
                        }
                    }

                    // Table data display
                    if (result.tables.isNotEmpty() && selectedTableIndex < result.tables.size) {
                        val table = result.tables[selectedTableIndex]

                        // Table info header
                        item {
                            Row(
                                modifier = Modifier.fillMaxWidth(),
                                horizontalArrangement = Arrangement.SpaceBetween,
                                verticalAlignment = Alignment.CenterVertically
                            ) {
                                Text(
                                    table.name,
                                    fontWeight = FontWeight.Bold,
                                    fontSize = 16.sp
                                )
                                Text(
                                    "${table.dataRows} rows  |  Grid: ${table.gridSize}",
                                    fontSize = 12.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }

                        // Scrollable table
                        item {
                            TableView(table = table)
                        }
                    }
                }
            }

            // 4. Action buttons
            item {
                Spacer(Modifier.height(4.dp))

                OutlinedButton(
                    onClick = onRetake,
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(48.dp),
                    shape = RoundedCornerShape(14.dp)
                ) {
                    Icon(Icons.Default.CameraAlt, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Scan Another Page")
                }

                Spacer(Modifier.height(16.dp))
            }
        }
    }
}

// Column definitions matching the Python backend's COL_NAMES
private val LOGBOOK_COLUMNS = listOf(
    "No", "Month", "Yield_Mo", "Todate", "Annual",
    "Mixture", "N", "P", "K", "Mg/MOP",
    "Zinc", "Urea", "C'cal", "M'ual", "Weeding",
    "Rainfall", "Remarks"
)

// Short labels for compact display
private val COLUMN_SHORT_LABELS = mapOf(
    "No" to "No",
    "Month" to "Month",
    "Yield_Mo" to "Yield",
    "Todate" to "ToDate",
    "Annual" to "Annual",
    "Mixture" to "Mix",
    "N" to "N",
    "P" to "P",
    "K" to "K",
    "Mg/MOP" to "Mg",
    "Zinc" to "Zn",
    "Urea" to "Ur",
    "C'cal" to "Cc",
    "M'ual" to "Mu",
    "Weeding" to "Weed",
    "Rainfall" to "Rain",
    "Remarks" to "Rmk"
)

@Composable
private fun TableView(table: LogbookUploader.OcrTableData) {
    // Find which columns actually have data
    val activeColumns = LOGBOOK_COLUMNS.filter { col ->
        table.rows.any { row -> row.cells.containsKey(col) }
    }

    if (activeColumns.isEmpty() || table.rows.isEmpty()) {
        Text(
            "No data extracted",
            color = MaterialTheme.colorScheme.onSurfaceVariant,
            modifier = Modifier.padding(16.dp)
        )
        return
    }

    Card(
        shape = RoundedCornerShape(12.dp),
        colors = CardDefaults.cardColors(
            containerColor = MaterialTheme.colorScheme.surface
        ),
        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
    ) {
        val scrollState = rememberScrollState()

        Column(
            modifier = Modifier.horizontalScroll(scrollState)
        ) {
            // Header row
            Row(
                modifier = Modifier
                    .background(
                        Brush.horizontalGradient(
                            listOf(
                                TeaGreen40.copy(alpha = 0.15f),
                                TeaAccent40.copy(alpha = 0.1f)
                            )
                        )
                    )
                    .padding(vertical = 2.dp)
            ) {
                activeColumns.forEach { col ->
                    val width = getColumnWidth(col)
                    Box(
                        modifier = Modifier
                            .width(width.dp)
                            .padding(horizontal = 4.dp, vertical = 8.dp),
                        contentAlignment = Alignment.Center
                    ) {
                        Text(
                            text = COLUMN_SHORT_LABELS[col] ?: col,
                            fontSize = 11.sp,
                            fontWeight = FontWeight.Bold,
                            color = MaterialTheme.colorScheme.onSurface,
                            textAlign = TextAlign.Center,
                            maxLines = 1,
                            overflow = TextOverflow.Ellipsis
                        )
                    }
                }
            }

            HorizontalDivider(
                thickness = 1.5.dp,
                color = MaterialTheme.colorScheme.primary.copy(alpha = 0.3f)
            )

            // Data rows
            table.rows.forEachIndexed { index, row ->
                val isEven = index % 2 == 0
                Row(
                    modifier = Modifier
                        .background(
                            if (isEven) Color.Transparent
                            else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.2f)
                        )
                        .padding(vertical = 1.dp)
                ) {
                    activeColumns.forEach { col ->
                        val width = getColumnWidth(col)
                        val value = row.cells[col] ?: ""
                        val confidence = row.confidences[col]

                        val cellColor = when {
                            confidence != null && confidence < 0.4f -> StatusBad.copy(alpha = 0.08f)
                            confidence != null && confidence < 0.55f -> WarningAmber.copy(alpha = 0.08f)
                            else -> Color.Transparent
                        }

                        Box(
                            modifier = Modifier
                                .width(width.dp)
                                .background(cellColor)
                                .padding(horizontal = 4.dp, vertical = 6.dp),
                            contentAlignment = if (col == "Month" || col == "Mixture" || col == "Remarks")
                                Alignment.CenterStart else Alignment.Center
                        ) {
                            Text(
                                text = value,
                                fontSize = 12.sp,
                                color = MaterialTheme.colorScheme.onSurface,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                                fontWeight = if (col == "Month") FontWeight.SemiBold else FontWeight.Normal
                            )
                        }
                    }
                }

                if (index < table.rows.lastIndex) {
                    HorizontalDivider(
                        thickness = 0.5.dp,
                        color = MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)
                    )
                }
            }
        }
    }
}

private fun getColumnWidth(column: String): Int {
    return when (column) {
        "No" -> 40
        "Month" -> 60
        "Yield_Mo", "Todate", "Annual" -> 65
        "Mixture" -> 70
        "Remarks" -> 80
        "Weeding", "Rainfall" -> 60
        else -> 45  // N, P, K, Mg/MOP, Zinc, Urea, C'cal, M'ual
    }
}
