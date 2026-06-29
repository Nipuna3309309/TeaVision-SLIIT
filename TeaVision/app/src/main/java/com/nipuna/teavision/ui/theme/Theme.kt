package com.nipuna.teavision.ui.theme

import android.app.Activity
import android.os.Build
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.dynamicDarkColorScheme
import androidx.compose.material3.dynamicLightColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.SideEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.core.view.WindowCompat

private val DarkColorScheme = darkColorScheme(
    primary = TeaGreen80,
    secondary = TeaGreenGrey80,
    tertiary = TeaAccent80,
    background = Color(0xFF0F1410),
    surface = Color(0xFF1A1C1A),
    surfaceVariant = Color(0xFF2A2E2A),
    primaryContainer = Color(0xFF1B5E20),
    secondaryContainer = Color(0xFF2E3D2C),
    tertiaryContainer = Color(0xFF4A3A1E),
    errorContainer = Color(0xFF93000A),
    onPrimary = Color(0xFF003300),
    onSecondary = Color(0xFF1A2E1A),
    onTertiary = Color(0xFF2A1F00),
    onBackground = Color(0xFFE0E8E0),
    onSurface = Color(0xFFE0E8E0),
    onSurfaceVariant = Color(0xFFC0CAC0)
)

private val LightColorScheme = lightColorScheme(
    primary = TeaGreen40,
    secondary = TeaGreenGrey40,
    tertiary = TeaAccent40,
    background = Color(0xFFF5F8F5),
    surface = Color(0xFFFAFDFA),
    surfaceVariant = Color(0xFFE8EDE8),
    primaryContainer = Color(0xFFC8E6C9),
    secondaryContainer = Color(0xFFD5E0D3),
    tertiaryContainer = Color(0xFFE8DCC8),
    errorContainer = Color(0xFFFFDAD6),
    onPrimary = Color.White,
    onSecondary = Color.White,
    onTertiary = Color.White,
    onBackground = Color(0xFF1A1C1A),
    onSurface = Color(0xFF1A1C1A),
    onSurfaceVariant = Color(0xFF4A524A)
)

@Composable
fun TeaVisionTheme(
    darkTheme: Boolean = isSystemInDarkTheme(),
    dynamicColor: Boolean = false,
    content: @Composable () -> Unit
) {
    val colorScheme = when {
        dynamicColor && Build.VERSION.SDK_INT >= Build.VERSION_CODES.S -> {
            val context = LocalContext.current
            if (darkTheme) dynamicDarkColorScheme(context) else dynamicLightColorScheme(context)
        }
        darkTheme -> DarkColorScheme
        else -> LightColorScheme
    }

    // Set status bar color
    val view = LocalView.current
    if (!view.isInEditMode) {
        SideEffect {
            val window = (view.context as Activity).window
            window.statusBarColor = colorScheme.background.toArgb()
            WindowCompat.getInsetsController(window, view).isAppearanceLightStatusBars = !darkTheme
        }
    }

    MaterialTheme(
        colorScheme = colorScheme,
        typography = Typography,
        content = content
    )
}
