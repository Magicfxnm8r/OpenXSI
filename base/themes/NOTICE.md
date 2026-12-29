# Included Softimage XSI theme

Softimage XSI 5.2.0 theme by RobWu, GPL-3.0-or-later. The original theme XML and manifest are retained in this folder without modification. The license text is included alongside them.

Theme page: https://extensions.blender.org/themes/theme-xsi/
Source: https://projects.blender.org/extensions/theme_xsi
Original archive SHA256: d4fdbf81e382e45059c3c7dab5ec73d16a03f3988dac21992c3f4fdd6b309363

OpenXSI loads this XML only in its isolated launcher process and refreshes the custom toolbar font afterward. It does not save the theme into normal Blender preferences. Blender 5.2 ignores the theme's obsolete ThemeDopeSheet.interpolation_line property; the rest of the theme imports successfully. The source manifest's maximum-version metadata is 5.2.0; the launcher loads the XML directly rather than installing the extension package.
