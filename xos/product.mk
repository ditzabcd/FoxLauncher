# Inherit only in a test product that retains a working fallback HOME.
PRODUCT_PACKAGES += FoxlauncherClassic
PRODUCT_PACKAGE_OVERLAYS += $(call my-dir)/overlay
