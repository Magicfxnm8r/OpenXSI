# OpenXSI for Blender 0.25

The four footer utility icons now select Standard, Paint Tools, Wire Colors, and Explorer/Materials arrangements, with a blue highlight on the active icon. Their roles were checked by clicking all four in the installed Softimage 2015 SP2. OpenXSI uses compact Blender equivalents in the left strip. The Explorer browser lists scene objects and materials, rather than Softimage/Redshift shader libraries. Weight painting uses Blender vertex groups and brush settings. Wire colors and supported display choices operate on Blender objects and viewports. H (Hidden Line Removal) and D (Textured Decal) remain gray/starred because exact equivalents are not implemented.

The isolated theme uses matching gray editor borders so the black separator against the footer disappears. Footer movement and clicks set a normal arrow pointer. The existing four-view layout button is also highlighted when that arrangement is active. Fixed a startup timing conflict between initial viewport creation and the resize monitor.

Verified selector clicks in the live Blender UI, return to the standard menu, arrow pointer and border appearance. Automated checks cover object selection, material assignment, wire colors, display modes and existing timeline/keying behavior. Earlier releases preserved.

