# Inherit only in a test product that retains a working fallback HOME.
PRODUCT_PACKAGES += FoxlauncherDebug
PRODUCT_PACKAGE_OVERLAYS += $(call my-dir)/overlay
