package com.nipuna.teavision.utils

import android.graphics.Bitmap
import kotlin.math.sqrt
import kotlin.math.abs

object ImageUtils {

    // --- RESEARCH SETTINGS ---
    private const val MIN_RESOLUTION_MP = 2.0       // Minimum acceptable resolution
    private const val TARGET_ENHANCED_RESOLUTION_MP = 4.0
    private const val BLUR_THRESHOLD = 40.0         // Blur score threshold
    private const val MIN_BRIGHTNESS = 40.0         // Too dark threshold (0-255)
    private const val MAX_BRIGHTNESS = 220.0        // Too bright threshold (0-255)
    private const val GLARE_THRESHOLD = 0.05        // Max 5% of pixels can be blown out
    private const val CLUTTER_THRESHOLD = 0.35      // Background texture variance threshold
    private const val MAX_UPSCALE_FACTOR = 2.0f
    private const val MAX_UPSCALED_SIDE = 4096

    data class QualityReport(
        val isPassed: Boolean,
        val blurScore: Double,
        val resolutionMP: Double,
        val brightness: Double,
        val hasGlare: Boolean,
        val glarePercentage: Double,
        val hasClutteredBackground: Boolean,
        val failureReasons: List<String> = emptyList()
    )

    data class EnhancementResult(
        val bitmap: Bitmap,
        val quality: QualityReport,
        val scaleFactor: Float,
        val wasUpscaled: Boolean
    )

    /**
     * RESEARCH-GRADE CHECK:
     * 1. Enforces minimum resolution (NO upscaling - warns user to retake)
     * 2. Checks for blur
     * 3. Checks exposure (too dark / too bright)
     * 4. Checks for glare/blown highlights
     * 5. Checks background clutter
     *
     * Returns original bitmap UNTOUCHED + QualityReport
     */
    fun checkQuality(bitmap: Bitmap): Pair<Bitmap, QualityReport> {
        val failures = mutableListOf<String>()

        // 1. Resolution Check - NO upscaling, just reject
        val resolutionMP = getResolutionMP(bitmap)
        if (resolutionMP < MIN_RESOLUTION_MP) {
            failures.add("Low Resolution: ${String.format("%.1f", resolutionMP)} MP (min ${MIN_RESOLUTION_MP} MP required)")
        }

        // 2. Blur Check
        val blurScore = calculateBlurScore(bitmap)
        if (blurScore < BLUR_THRESHOLD) {
            failures.add("Too Blurry (Score: ${String.format("%.0f", blurScore)}, need $BLUR_THRESHOLD+)")
        }

        // 3. Exposure Check (brightness)
        val brightness = calculateAverageBrightness(bitmap)
        if (brightness < MIN_BRIGHTNESS) {
            failures.add("Too Dark (Brightness: ${String.format("%.0f", brightness)})")
        } else if (brightness > MAX_BRIGHTNESS) {
            failures.add("Too Bright (Brightness: ${String.format("%.0f", brightness)})")
        }

        // 4. Glare/Highlight Detection
        val glarePercentage = calculateGlarePercentage(bitmap)
        val hasGlare = glarePercentage > GLARE_THRESHOLD
        if (hasGlare) {
            failures.add("Glare Detected (${String.format("%.1f", glarePercentage * 100)}% blown highlights)")
        }

        // 5. Background Clutter Detection
        val hasClutter = detectBackgroundClutter(bitmap)
        if (hasClutter) {
            failures.add("Cluttered Background (use plain cloth)")
        }

        val isPassed = failures.isEmpty()

        return Pair(
            bitmap, // Return ORIGINAL bitmap untouched
            QualityReport(
                isPassed = isPassed,
                blurScore = blurScore,
                resolutionMP = resolutionMP,
                brightness = brightness,
                hasGlare = hasGlare,
                glarePercentage = glarePercentage,
                hasClutteredBackground = hasClutter,
                failureReasons = failures
            )
        )
    }

    /**
     * Standard Laplacian Variance for Blur Detection
     */
    private fun calculateBlurScore(bitmap: Bitmap): Double {
        val scaled = Bitmap.createScaledBitmap(bitmap, 400, (bitmap.height * (400.0 / bitmap.width)).toInt(), true)
        val width = scaled.width
        val height = scaled.height
        val pixels = IntArray(width * height)
        scaled.getPixels(pixels, 0, width, 0, 0, width, height)

        var sum = 0L
        var count = 0

        for (y in 1 until height - 1) {
            for (x in 1 until width - 1) {
                val idx = y * width + x
                val valC = getLuminance(pixels[idx])
                val valL = getLuminance(pixels[idx - 1])
                val valR = getLuminance(pixels[idx + 1])
                val valU = getLuminance(pixels[idx - width])
                val valD = getLuminance(pixels[idx + width])

                val lap = (valL + valR + valU + valD) - (4 * valC)
                sum += abs(lap)
                count++
            }
        }
        return sum.toDouble() / count * 10
    }

    /**
     * Calculate average brightness (0-255)
     */
    private fun calculateAverageBrightness(bitmap: Bitmap): Double {
        val scaled = Bitmap.createScaledBitmap(bitmap, 200, (bitmap.height * (200.0 / bitmap.width)).toInt(), true)
        val width = scaled.width
        val height = scaled.height
        val pixels = IntArray(width * height)
        scaled.getPixels(pixels, 0, width, 0, 0, width, height)

        var sum = 0L
        for (pixel in pixels) {
            sum += getLuminance(pixel)
        }
        return sum.toDouble() / pixels.size
    }

    /**
     * Detect blown highlights (glare from flash/reflections)
     * Returns percentage of pixels that are "blown out" (> 250 in any channel)
     */
    private fun calculateGlarePercentage(bitmap: Bitmap): Double {
        val scaled = Bitmap.createScaledBitmap(bitmap, 200, (bitmap.height * (200.0 / bitmap.width)).toInt(), true)
        val width = scaled.width
        val height = scaled.height
        val pixels = IntArray(width * height)
        scaled.getPixels(pixels, 0, width, 0, 0, width, height)

        var blownCount = 0
        for (pixel in pixels) {
            val r = (pixel shr 16) and 0xFF
            val g = (pixel shr 8) and 0xFF
            val b = pixel and 0xFF
            // Consider blown if any channel is near max AND overall is very bright
            if ((r > 250 || g > 250 || b > 250) && (r + g + b) > 700) {
                blownCount++
            }
        }
        return blownCount.toDouble() / pixels.size
    }

    /**
     * Simple background clutter detection
     * Analyzes edge regions for high texture/variance (indicates non-plain background)
     */
    private fun detectBackgroundClutter(bitmap: Bitmap): Boolean {
        val scaled = Bitmap.createScaledBitmap(bitmap, 100, (bitmap.height * (100.0 / bitmap.width)).toInt(), true)
        val width = scaled.width
        val height = scaled.height
        val pixels = IntArray(width * height)
        scaled.getPixels(pixels, 0, width, 0, 0, width, height)

        // Sample edge regions (top 15%, bottom 15%, left 15%, right 15%)
        val edgePixels = mutableListOf<Int>()
        val edgeMargin = 0.15

        for (y in 0 until height) {
            for (x in 0 until width) {
                val isEdge = y < height * edgeMargin ||
                             y > height * (1 - edgeMargin) ||
                             x < width * edgeMargin ||
                             x > width * (1 - edgeMargin)
                if (isEdge) {
                    edgePixels.add(getLuminance(pixels[y * width + x]))
                }
            }
        }

        if (edgePixels.isEmpty()) return false

        // Calculate variance of edge pixels
        val mean = edgePixels.average()
        val variance = edgePixels.map { (it - mean) * (it - mean) }.average()
        val normalizedVariance = sqrt(variance) / 255.0

        return normalizedVariance > CLUTTER_THRESHOLD
    }

    private fun getLuminance(color: Int): Int {
        val r = (color shr 16) and 0xFF
        val g = (color shr 8) and 0xFF
        val b = color and 0xFF
        return (0.299 * r + 0.587 * g + 0.114 * b).toInt()
    }

    fun getResolutionMP(bitmap: Bitmap): Double {
        return (bitmap.width * bitmap.height) / 1_000_000.0
    }

    /**
     * Enhances image clarity without changing resolution.
     * Pipeline: mild auto-tone + controlled sharpen blend.
     *
     * @param strength 0.0 (off) to 1.0 (strong)
     */
    fun enhanceImage(bitmap: Bitmap, strength: Float = 0.45f): Bitmap {
        if (bitmap.width < 3 || bitmap.height < 3) return bitmap

        val s = strength.coerceIn(0f, 1f)
        if (s <= 0f) return bitmap

        val width = bitmap.width
        val height = bitmap.height
        val src = IntArray(width * height)
        bitmap.getPixels(src, 0, width, 0, 0, width, height)

        val adjusted = IntArray(src.size)
        val avgBrightness = calculateAverageBrightness(bitmap).toFloat()
        val brightnessShift = ((130f - avgBrightness) * 0.25f).coerceIn(-18f, 18f)
        val baseContrast = when {
            avgBrightness < 85f -> 1.10f
            avgBrightness > 175f -> 0.95f
            else -> 1.04f
        }
        val contrast = baseContrast + (s * 0.08f)
        val saturationBoost = 1f + (s * 0.08f)

        for (i in src.indices) {
            val pixel = src[i]
            val a = (pixel ushr 24) and 0xFF
            val r = (pixel shr 16) and 0xFF
            val g = (pixel shr 8) and 0xFF
            val b = pixel and 0xFF

            val rAdj = clampToByte(((r - 128f) * contrast) + 128f + brightnessShift)
            val gAdj = clampToByte(((g - 128f) * contrast) + 128f + brightnessShift)
            val bAdj = clampToByte(((b - 128f) * contrast) + 128f + brightnessShift)

            val luma = (0.299f * rAdj) + (0.587f * gAdj) + (0.114f * bAdj)
            val rSat = clampToByte(luma + ((rAdj - luma) * saturationBoost))
            val gSat = clampToByte(luma + ((gAdj - luma) * saturationBoost))
            val bSat = clampToByte(luma + ((bAdj - luma) * saturationBoost))

            adjusted[i] = (a shl 24) or (rSat shl 16) or (gSat shl 8) or bSat
        }

        val output = adjusted.copyOf()
        val sharpenAmount = 0.18f + (s * 0.30f)

        for (y in 1 until height - 1) {
            for (x in 1 until width - 1) {
                val idx = y * width + x

                val c = adjusted[idx]
                val l = adjusted[idx - 1]
                val r = adjusted[idx + 1]
                val u = adjusted[idx - width]
                val d = adjusted[idx + width]

                val cR = (c shr 16) and 0xFF
                val cG = (c shr 8) and 0xFF
                val cB = c and 0xFF

                val sR = clampToByte((5 * cR) - ((l shr 16) and 0xFF) - ((r shr 16) and 0xFF) - ((u shr 16) and 0xFF) - ((d shr 16) and 0xFF))
                val sG = clampToByte((5 * cG) - ((l shr 8) and 0xFF) - ((r shr 8) and 0xFF) - ((u shr 8) and 0xFF) - ((d shr 8) and 0xFF))
                val sB = clampToByte((5 * cB) - (l and 0xFF) - (r and 0xFF) - (u and 0xFF) - (d and 0xFF))

                val oR = blendChannel(cR, sR, sharpenAmount)
                val oG = blendChannel(cG, sG, sharpenAmount)
                val oB = blendChannel(cB, sB, sharpenAmount)

                output[idx] = (0xFF shl 24) or (oR shl 16) or (oG shl 8) or oB
            }
        }

        val result = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
        result.setPixels(output, 0, width, 0, 0, width, height)
        return result
    }

    /**
     * One-tap enhancement that also increases pixel dimensions.
     *
     * @param strength 0.0 to 1.0 enhancement amount
     * @param scaleFactor desired upscale factor, clamped to [1.0, MAX_UPSCALE_FACTOR]
     */
    fun enhanceAndUpscale(
        bitmap: Bitmap,
        strength: Float = 0.55f,
        scaleFactor: Float = 1.35f
    ): Bitmap {
        val targetScale = scaleFactor.coerceIn(1f, MAX_UPSCALE_FACTOR)
        val upscaled = scaleBitmap(bitmap, targetScale)
        return enhanceImage(upscaled, strength)
    }

    /**
     * Auto-fix pipeline used before rejecting a capture:
     * 1) Upscale low-MP images toward target MP
     * 2) Apply enhancement
     * 3) Re-run quality checks
     */
    fun enhanceAndUpscaleForQuality(
        bitmap: Bitmap,
        strength: Float = 0.55f,
        targetResolutionMP: Double = TARGET_ENHANCED_RESOLUTION_MP
    ): EnhancementResult {
        val scale = recommendedUpscaleFactor(bitmap, targetResolutionMP)
        val upscaled = scaleBitmap(bitmap, scale)
        val enhanced = enhanceImage(upscaled, strength)
        val (_, quality) = checkQuality(enhanced)
        return EnhancementResult(
            bitmap = enhanced,
            quality = quality,
            scaleFactor = scale,
            wasUpscaled = scale > 1.01f
        )
    }

    private fun recommendedUpscaleFactor(
        bitmap: Bitmap,
        targetResolutionMP: Double
    ): Float {
        val currentMp = getResolutionMP(bitmap)
        if (targetResolutionMP <= 0.0 || currentMp <= 0.0 || currentMp >= targetResolutionMP) {
            return 1f
        }

        val requiredScale = sqrt(targetResolutionMP / currentMp).toFloat()
        return requiredScale.coerceIn(1f, MAX_UPSCALE_FACTOR)
    }

    private fun scaleBitmap(bitmap: Bitmap, scaleFactor: Float): Bitmap {
        if (scaleFactor <= 1.01f) return bitmap

        var newWidth = (bitmap.width * scaleFactor).toInt().coerceAtLeast(1)
        var newHeight = (bitmap.height * scaleFactor).toInt().coerceAtLeast(1)

        val maxSide = maxOf(newWidth, newHeight)
        if (maxSide > MAX_UPSCALED_SIDE) {
            val sideScale = MAX_UPSCALED_SIDE.toFloat() / maxSide.toFloat()
            newWidth = (newWidth * sideScale).toInt().coerceAtLeast(1)
            newHeight = (newHeight * sideScale).toInt().coerceAtLeast(1)
        }

        if (newWidth == bitmap.width && newHeight == bitmap.height) return bitmap
        return Bitmap.createScaledBitmap(bitmap, newWidth, newHeight, true)
    }

    private fun blendChannel(base: Int, detail: Int, amount: Float): Int {
        return clampToByte(base + ((detail - base) * amount))
    }

    private fun clampToByte(value: Float): Int {
        return when {
            value < 0f -> 0
            value > 255f -> 255
            else -> value.toInt()
        }
    }

    private fun clampToByte(value: Int): Int {
        return when {
            value < 0 -> 0
            value > 255 -> 255
            else -> value
        }
    }
}
