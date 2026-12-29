# OpenXSI Blender 0.462

Launch OpenXSI and reopen the original .scn through File → Open. The converter repairs sideways static cameras when a matching Softimage camera interest confirms the intended direction. This preserves the imported camera position and applies a quarter-turn around its local Y axis.

Tested with the FBX from the user's AI-300 render_6x conversion. Both cameras projected their interest at the center of the frame. The converted scene reopened with the OpenXSI four-view layout and the camera center ray hit the cover mesh. Exact texture appearance and animated or constrained camera correction were outside this test.
