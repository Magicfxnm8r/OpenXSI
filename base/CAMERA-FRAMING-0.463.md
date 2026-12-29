# OpenXSI Blender 0.463

Launch OpenXSI and reopen the original .scn through File → Open. The importer keeps hidden FBX camera rigs evaluable by translating their global viewport disable flags to view-layer hiding. When the source Scene TOC names a camera for the active render pass, the converter uses that camera.

Tested using the FBX from the affected render_6x conversion. Camera matched the Softimage position after axis conversion. Both cameras projected their interest at the frame center, and the model appeared in the camera viewport after reopening. The comparison used Wireframe. Textured Decal and shader matching remain separate.
