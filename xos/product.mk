# Inherit only in a test product that retains a working fallback HOME.
PRODUCT_PACKAGES += FoxlauncherClassic FoxlauncherRecentsOverlay
PRODUCT_PACKAGE_OVERLAYS += $(call my-dir)/overlay
PRODUCT_COPY_FILES += $(call my-dir)/overlay-config.xml:$(TARGET_COPY_OUT_SYSTEM_EXT)/overlay/config/config.xml
