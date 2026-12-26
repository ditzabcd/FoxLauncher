    val scheme = colorScheme.toComposeColorScheme(isDark = darkTheme)
    if (!darkTheme) return scheme
    return remember(scheme, context) {
        fun token(id: Int) = androidx.compose.ui.graphics.Color(context.getColor(id))
        scheme.copy(
            background = token(R.color.fox_background),
            onBackground = token(R.color.fox_text),
            surface = token(R.color.fox_surface),
            onSurface = token(R.color.fox_text),
            surfaceVariant = token(R.color.fox_card),
            onSurfaceVariant = token(R.color.fox_secondary),
            surfaceContainerLowest = token(R.color.fox_background),
            surfaceContainerLow = token(R.color.fox_surface),
            surfaceContainer = token(R.color.fox_card),
            surfaceContainerHigh = token(R.color.fox_elevated),
            surfaceContainerHighest = token(R.color.fox_border),
            outlineVariant = token(R.color.fox_border),
        )
    }
